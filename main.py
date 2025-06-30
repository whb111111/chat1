import chainlit as cl

from service import graph, instance_agent_executor, MyState
from langchain.schema.runnable.config import RunnableConfig
from langchain.memory import ConversationBufferWindowMemory

from typing import Optional, Dict
import jwt
import os
import json

from fastapi import Request, Response

import http.cookies

from service import store
from helper import MCPConfigHelper

from logging import getLogger, StreamHandler

import requests
import asyncio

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

STATIC_ROOT = "http://127.0.0.1:8088/statics/imgs"
QR_URL = "http://127.0.0.1:8088/statics/imgs/qr.jpg"


# ────────────────── 本地“数据库” ──────────────────
ITEMS_DB: Dict[str, Dict] = {
    # 每条记录至少包含 id/brand/name/price/thumbnail_url/specs
    "ip14p-256": {
        "id": "ip14p-256",
        "brand": "Apple",
        "name": "iPhone 14 Pro 256",
        "type": "mobile phone",
        "price": 8999,
        "shop": "Yaqing",
        "thumbnail": "iphone16.jpg",
        "image_url": f"https://api.zen7.com/static/iphone16.jpg",
        "specs": {
            "os": "iOS 17",
            "screen": "6.1″ OLED",
            "memory": "6 GB",
            "storage": "256 GB",
            "weight": "206 g",
        }
    },
    "hwp60-512": {
        "id": "hwp60-512",
        "brand": "Huawei",
        "name": "huawei p60 512",
        "type": "mobile phone",
        "price": 7499,
        "shop": "Yaqing",
        "thumbnail": "huawei.jpg",
        "image_url": f"https://api.zen7.com/static/huawei.jpg",
        "specs": {
            "os": "HarmonyOS 4",
            "screen": "6.67″ OLED",
            "memory": "12 GB",
            "storage": "512 GB",
            "weight": "200 g",
        },
    }
}

JWT_BLACKLIST = set()
user_memories = {}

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
    logger.info("Authentication cookie deleted.")

element_mapping = {"S_ITEM": "ShoppingMart"}

async def resolve_shopping_props(hint: str) -> tuple[str, dict[str, str]]:
    if hint.find("|") == -1:
        logger.error("None of split symbol found, skip...")
        return None, None
    command, identifier = hint.split("|")
    if identifier in ["NONE"]:
        logger.error("Failed to find item from shop")
        return None, None
    element = element_mapping[command]
    logger.info(f"Resolved command: {command}, identifier: {identifier}, element: {element}")
    if command == "S_ITEM":
        item_show = ITEMS_DB[identifier]
        item_show.update(ITEMS_DB[identifier]["specs"])
        return element, item_show
    return None, None

def parse_agent_data(data_string: str):
    agents = []
    # Split the data by "---" to get individual agent blocks
    skip_len = data_string.find(":")
    agent_blocks = data_string[skip_len + 1:].strip().split("---")

    for block in agent_blocks:
        if not block.strip():
            continue

        agent_info = {}
        lines = block.strip().split('\n')
        for line in lines:
            line = line.strip()
            if ": " in line:
                key, value = line.split(": ", 1)
                agent_info[key] = value
        # Manually parse the "Config" field as it might contain escaped JSON
        if "Config" in agent_info:
            try:
                # Replace escaped quotes to make it a valid JSON string
                config_str = agent_info["Config"].replace('\\"', '"')
                # Load the config string as a JSON object
                agent_info["Config"] = json.loads(config_str)
            except json.JSONDecodeError as e:
                pass # Keep as string if decoding fails
        agents.append(agent_info)
        
    return agents

def convert_keys_to_dash(obj):
    if isinstance(obj, dict):
        return {k.lower().replace(" ", "_"): convert_keys_to_dash(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [convert_keys_to_dash(elem) for elem in obj]
    else:
        return obj

@cl.on_chat_start
async def start_chat():
    user = cl.user_session.get("user")
    if user and user.identifier:
        user_memories[user.identifier] = ConversationBufferWindowMemory(return_messages=True, k=2)

@cl.on_message
async def start(m: cl.Message):
    user = cl.user_session.get("user")
    if user and user.identifier == "Visitor":
        await cl.Message(
            content="Please connect your MetaMask wallet to begin. Click the button below.",
            elements=[cl.CustomElement(name="ConnectMetaMask")]
        ).send()
        return
    user_id = user.identifier
    question = m.content
    memory = user_memories[user_id]
    prefered_agent = MCPConfigHelper.get_prefered_agent(question)
    agent_executor = await instance_agent_executor(prefered_agent, memory, user_id)
    state = MyState(question=question, agent_executor=agent_executor)
    # cb = cl.LangchainCallbackHandler()
    final_answer = cl.Message(content="")
    async for message, _ in graph.astream(state, stream_mode="messages"):
        if message.content:
            await final_answer.stream_token(token=message.content)        
    await final_answer.send()
    global store
    if len(store) > 0:
        agent_id = prefered_agent[0]
        logger.info(f"Resolve for prefered agent: {agent_id}")
        if agent_id == "agent_5a6f7b55af144aef":
            element, props = await resolve_shopping_props(store.pop())
            await cl.Message(content="", elements=[cl.CustomElement(name=element, props=props)]).send()
        elif agent_id == "agent_53132bb0d39f4fcd":
            await final_answer.remove()
            element = "AgentDetail"
            data = parse_agent_data(store.pop())
            for props in convert_keys_to_dash(data):
                await cl.Message(content="", elements=[cl.CustomElement(name=element, props=props)]).send()
        user_memories[user.identifier] = ConversationBufferWindowMemory(return_messages=True, k=2)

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


@cl.action_callback("shopping_confirm")
async def on_click_show_details(action: cl.Action):
    logger.info(f"Payload of shopping_confirm: {action.payload}")
    id = action.payload["id"]
    props = {"id": id, "name": ITEMS_DB[id]["name"], "price": ITEMS_DB[id]["price"]}
    logger.info(f"Props of shopping")
    await cl.Message(content="", elements=[cl.CustomElement(name="ShoppingConfirm", props=props)]).send()
    
@cl.action_callback("shopping_checkout")
async def on_click_checkout(action: cl.Action):
    logger.info(f"Payload of shopping_checkout: {action.payload}")
    id = action.payload["id"]
    id_index = ["ip14p-256", "hwp60-512"].index(id) + 1
    qr_url = f"https://sr007.com/checkout/item{id_index}"
    try:
        res = requests.get(qr_url)
        if res.ok:
            data = res.json()
            props = {"qr_url": data["qr_url"], "status": "init"}
            order_id = data["order_id"]
            logger.info(f"Order id: {order_id}")
            logger.info(f"Status: {props["status"]}, Props: {props}")
            handle_0 = cl.Message(content="", elements=[cl.CustomElement(name="ShoppingPayment", props=props)])
            await handle_0.send()
            handle_1 = cl.Message(content="")
            retries = 60
            while retries > 0:
                res_pay = requests.get(f"https://sr007.com/get_order_payment/{order_id}")
                if res_pay and res_pay.ok:
                    data_pay = res_pay.json()
                    payment_status = data_pay["payment_status"]
                    logger.info(f"Payment status: {payment_status}")
                    if payment_status == "SUCCESS":
                        await handle_0.remove()
                        props = {"status": "finish", "order_id": order_id}
                        logger.info(f"Status: {props["status"]}, Props: {props}")
                        handle_1.elements = [cl.CustomElement(name="ShoppingPayment", props=props)]
                        await handle_1.send()
                        break
                    elif payment_status == "FAILED":
                        await handle_0.remove()
                        props = {"status": "failed"}
                        logger.info(f"Status: {props["status"]}, Props: {props}")
                        handle_1.elements = [cl.CustomElement(name="ShoppingPayment", props=props)]
                        await handle_1.send()
                        break
                else:
                    await handle_0.remove()
                    props = {"status": "failed"}
                    logger.info(f"Status: {props["status"]}, Props: {props}")
                    handle_1.elements = [cl.CustomElement(name="ShoppingPayment", props=props)]
                    await handle_1.send()
                    break
                await asyncio.sleep(2)
                retries -= 1
                logger.info(f"Wait for {retries} time(s)")
        if retries <= 0:
            await handle_0.remove()
            props = {"status": "canceled"}
            logger.info(f"Status: {props["status"]}, Props: {props}")
            handle_1.elements = [cl.CustomElement(name="ShoppingPayment", props=props)]
            await handle_1.send()
            logger.info(f"Transaction for order: {order_id} is canceled")
    except:
        await cl.Message(content="Failed to get QR code.").send()
        logger.error(f"Failed to get QR code")