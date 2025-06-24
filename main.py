import chainlit as cl

from service import graph, instance_agent_executor, MyState
from langchain.schema.runnable.config import RunnableConfig
from few_shot import example_selector

from typing import Optional, Dict
import jwt
import os

from fastapi import Request, Response

import http.cookies

from logging import getLogger, StreamHandler

logger = getLogger(__name__)
logger.addHandler(StreamHandler())

agent_list = {"data": [
    { "id": "1001", "name": "agent_0622" },
    { "id": "1002", "name": "agent_0621" },
    { "id": "1003", "name": "agent_0620" }
]}

agent_detail = {
    "1001": {"url": "http://localhost:8088/sse", "description": "Agent 0622"},
    "1002": {"url": "http://localhost:8089/sse", "description": "Agent 0621"},
    "1003": {"url": "http://localhost:8089/sse", "description": "Agent 0620"},
}

JWT_BLACKLIST = set()

@cl.header_auth_callback
async def header_auth_callback(headers: Dict[str, str]) -> Optional[cl.User]:
    visitor =  cl.User(identifier="Visitor", metadata={"wallet_type": "N/A"})
    cookie_string = headers.get("cookie")
    if not cookie_string:
        logger.error("No 'Cookie' header found.")
        return visitor
    try:
        # Parse the cookie string
        C = http.cookies.SimpleCookie()
        C.load(cookie_string)
        auth_token_cookie = C.get("cl_metamask_token") # Get your specific cookie by name

        if not auth_token_cookie:
            logger.error("No 'cl_metamask_token' cookie found.")
            return visitor

        auth_token = auth_token_cookie.value

        auth_secret = os.environ.get("CHAINLIT_AUTH_SECRET")
        if not auth_secret:
            logger.error("CHAINLIT_AUTH_SECRET not set, cannot verify token in header_auth_callback.")
            return visitor

        # Decode and verify the JWT
        payload = jwt.decode(auth_token, auth_secret, algorithms=["HS256"])

        user_identifier = payload.get("sub")
        wallet_type = payload.get("wallet_type")

        if user_identifier and wallet_type == "metamask":
            logger.info(f"Header authenticated user: {user_identifier}")
            return cl.User(identifier=user_identifier, metadata={"wallet_type": wallet_type})
        else:
            logger.error("Invalid token payload or wallet_type mismatch in header_auth_callback.")
            return None
    except jwt.ExpiredSignatureError:
        logger.error("Authentication token expired in header_auth_callback.")
        return None
    except jwt.InvalidTokenError as e:
        logger.error(f"Invalid authentication token in header_auth_callback: {e}")
        return None
    except Exception as e:
        logger.error(f"Unexpected error in header_auth_callback: {e}")
        return None

@cl.on_logout
async def custom_logout(request: Request, response: Response):
    """
    This function is called when a user clicks the logout button in Chainlit's UI.
    It will clear the authentication cookie and optionally blacklist the JWT.
    """
    print("User attempting logout...")

    # First, get the JWT ID from the cookie for blacklisting (if it exists)
    cookie_string = request.headers.get("cookie")
    if cookie_string:
        try:
            C = http.cookies.SimpleCookie()
            C.load(cookie_string)
            auth_token_cookie = C.get("cl_metamask_token")
            if auth_token_cookie:
                auth_token = auth_token_cookie.value
                auth_secret = os.environ.get("CHAINLIT_AUTH_SECRET")
                if auth_secret:
                    # Decode without verification for expiry, just to get 'jti'
                    payload = jwt.decode(auth_token, auth_secret, algorithms=["HS256"], options={"verify_exp": False})
                    jwt_id = payload.get("jti")
                    if jwt_id:
                        JWT_BLACKLIST.add(jwt_id)
                        logger.error(f"JWT ID {jwt_id} added to blacklist.")
                    else:
                        logger.error("No 'jti' found in token for blacklisting.")
                else:
                    logger.error("CHAINLIT_AUTH_SECRET not set, cannot decode token for blacklisting.")
        except Exception as e:
            logger.error(f"Error blacklisting token on logout: {e}")

    # Delete the HTTP-only cookie from the client's browser
    # The browser will receive this instruction and remove the cookie.
    response.delete_cookie(
        key="cl_metamask_token",
        path="/", # Important: Path must match the path used when setting the cookie
        secure=os.environ.get("ENV") == "production",
        httponly=True,
        samesite="Lax"
    )
    print("Authentication cookie deleted.")

@cl.on_chat_start
async def prepare():
    user = cl.user_session.get("user")
    if user:
        if user.identifier == "Visitor":
            await cl.Message(
                content="Please connect your MetaMask wallet to begin. Click the button below.",
                elements=[cl.CustomElement(name="ConnectMetaMask")]
            ).send()    
        else:
            await cl.Message(f"Welcome back, {user.identifier}! Your wallet type is {user.metadata.get('wallet_type')}.").send()
    
    agent_executor = await instance_agent_executor()
    cl.user_session.set("agent_executor", agent_executor)

@cl.on_message
async def start(m: cl.Message):
    res = example_selector.select_examples({"input": m.content})
    output_selector = res[-1]["output"]
    if "创建工具表单" == output_selector:
        el = cl.CustomElement(name="AgentProvision")
        await cl.Message(content="Please provide your agent info:", elements=[el]).send()
    elif "查询工具列表" == output_selector:
        el = cl.CustomElement(name="AgentList", props=agent_list)
        await cl.Message(content="Here is the agent list.", elements=[el]).send()
    else:
        agent_executor = cl.user_session.get("agent_executor")
        state = MyState(question=m.content, agent_executor=agent_executor)
        cb = cl.LangchainCallbackHandler()
        final_answer = cl.Message(content="")
        async for message, _ in graph.astream(state, stream_mode="messages", config=RunnableConfig(callbacks=[cb])):
            if message.content:
                await final_answer.stream_token(token=message.content)
        await final_answer.send()

@cl.action_callback("provide")
async def on_action(action: cl.Action):
    logger.info(action.payload)
    await cl.Message(content=action.payload).send()
    await action.remove()

@cl.action_callback("fetch")
async def on_click_item(action: cl.Action):
    agent = action.payload
    agent_id = agent["id"]
    logger.info(f"Received agent_id: {agent_id}")
    await cl.Message(content=f"Invoke agent: {agent_id} with config: {agent_detail[agent_id]}").send()