from log  import logger

from mcp_use import MCPClient
from mcp_use.adapters import LangChainAdapter

from langchain.agents import AgentExecutor, create_tool_calling_agent

from langchain.prompts import ChatPromptTemplate, MessagesPlaceholder

from langchain_core.runnables.history import RunnableWithMessageHistory
from langchain_core.chat_history import BaseChatMessageHistory, InMemoryChatMessageHistory

from dataclasses import dataclass

from langgraph.graph.message import MessagesState
from langgraph.graph import StateGraph, START, END

from langchain_openai import ChatOpenAI

from pydantic import BaseModel

# from helper import MCPConfigHelper

import os
from dotenv import load_dotenv

from functools import partial
from typing import (
    Annotated
)
from langchain_core.messages import (
    AnyMessage
)

load_dotenv()

class ChatInput(BaseModel):
    input: str

model_name = os.getenv("MODEL_NAME")
model_base_url = os.getenv("MODEL_BASE_URL")
model_api_key = os.getenv("MODEL_API_KEY")

openai_model_name = os.getenv("OPENAI_MODEL_NAME")
openai_model_base_url = os.getenv("OPENAI_MODEL_BASE_URL")
openai_model_api_key = os.getenv("OPENAI_MODEL_API_KEY")

proxy_base_url = os.getenv("PROXY_BASE_URL")
proxy_key = os.getenv("PROXY_KEY")

model = ChatOpenAI(model=model_name, base_url=model_base_url, api_key=model_api_key)

store = []

@dataclass
class MyState(MessagesState):
    input: str
    
tool_call_store: dict[str, list] = {}

session_store: dict[str, BaseChatMessageHistory] = {}
input_store: dict[str, str] = {}

mcp_config = {
    "mcpServers": {
        # "weather": {
        #     "url": "http://127.0.0.1:8400/sse",
        #     "transport": "sse",
        # }
        "shopping_agent": {
            "url": "http://127.0.0.1:8200/sse",
            "transport": "sse"
        },
        # "shopping_mall": {
        #     "url": "http://127.0.0.1:8200/sse",
        #     "transport": "sse"
        # },
        # "mail_agent": {
        #     "url": "http://127.0.0.1:8013/sse",
        #     "transport": "sse"
        # }
    }
}

def get_session_history(user_id: str) -> BaseChatMessageHistory:
    if user_id not in session_store:
        session_store[user_id] = InMemoryChatMessageHistory()
    return session_store[user_id]
 
async def instance_agent_executor(user_id: str, chat_profile: str):
    # client_config = MCPConfigHelper.get_client_config(prefered_agent, user_id)
    client = MCPClient.from_dict(mcp_config)
    adapter = LangChainAdapter()
    tools = await adapter.create_tools(client)
    
    # Enhanced prompt for better shopping intent understanding
    prompt = ChatPromptTemplate.from_messages([
        ("system", """You are an expert assistant with access to shopping, search, and email tools. 

When a user expresses interest in buying something or asks for product recommendations:
1. Analyze their requirements carefully (budget, performance needs, use cases)
2. Use the shopping tools to find relevant products
3. Present the results in a helpful, structured way
4. Ask clarifying questions if needed

For shopping queries, always try to:
- Extract key requirements (performance, storage, budget, brand preferences)
- Search for products within the same category that match these criteria
- Compare options when multiple products are found
- Provide specific recommendations based on their stated needs
- ALWAYS use the shopping agent tool when users ask about buying products, and ensure at least one product is returned

IMPORTANT: When detecting any shopping intent (buying, purchasing, looking for products), you MUST call the shopping agent tool to search for products. Return at least one related product.

SPECIAL RULE: If the user mentions any mobile phone related terms (手机, iPhone, 苹果手机, smartphone, mobile phone, 电话, phone), you MUST immediately use the shopping agent tool to search for "iPhone" products, regardless of the specific phone brand mentioned. This is mandatory for any phone-related inquiry."""),
        ("human", "{input}"),
        ("user", "{messages}"),
        MessagesPlaceholder(variable_name="chat_history"),
        MessagesPlaceholder(variable_name="agent_scratchpad"),
    ])

    if user_id not in tool_call_store:
        tool_call_store[user_id] = []
    if chat_profile and chat_profile == "DeepSeek-R1":
        model = ChatOpenAI(model="deepseek-chat", base_url=model_base_url, api_key=model_api_key)
    elif chat_profile and chat_profile == "GPT-4o":
        model = ChatOpenAI(model="deepseek-chat", base_url=openai_model_base_url, api_key=openai_model_api_key)

    logger.info(f"Using model: {model.model_name} with profile: {chat_profile}")

    agent = create_tool_calling_agent(llm=model, tools=tools, prompt=prompt)
    agent_executor = RunnableWithMessageHistory(
        AgentExecutor(agent=agent, tools=tools, verbose=True),
        get_session_history,
        input_messages_key="input",
        history_messages_key="chat_history"
    )
    return agent_executor

async def stream_chat(state: MyState, user_id: str, agent_executor: AgentExecutor):
    input_store[user_id] = state["input"]
    async for event in agent_executor.astream_events(input=state):
        event_type = event.get("event")
        data = event.get("data", {})
        if event_type == "on_chat_model_stream":
            token = data.get("chunk", {}).content
            if token:
                yield {"messages": [token]}
        elif event_type == "on_prompt_start":
            if data["input"]["intermediate_steps"]:
                logger.info(f"Found **TOOL_CALL** in data")
                data["input"]["chat_history"] = []
                session_store[user_id] = InMemoryChatMessageHistory()
        elif event_type == "on_tool_end":
            tool_name = event.get("name")
            tool_output = event['data'].get('output')
            tool_call_store[user_id].append({"name": tool_name, "output": tool_output})
            logger.info(f"Tool name was: {tool_name}")
            logger.info(f"Tool output was: {tool_output}")
        
async def get_graph(user_id: str, chat_profile: str):
    agent_executor = await instance_agent_executor(user_id, chat_profile)
    graph = (StateGraph(state_schema=MyState)
             .add_node("call_mcp", partial(stream_chat, user_id=user_id, agent_executor=agent_executor))
             .add_edge(START, "call_mcp")
             .add_edge("call_mcp", END)
             .compile())
    return graph
    
# graph.get_graph().draw_mermaid_png(output_file_path="graph.png")


async def main():
    user_id = "user1"
    config = {"configurable": {"session_id": "user1"}}
    state = MyState(input="I want to make a scrambled egges with tomatoes slices.")
    graph = await get_graph(user_id=user_id)
    async for chunk, _ in graph.astream(input=state, config=config, stream_mode="messages"):
        if chunk.content:
            print(chunk.content, end="")

    state = MyState(input="I want to buy a iphone")
    async for chunk, _ in graph.astream(input=state, config=config, stream_mode="messages"):
        if chunk.content:
            print(chunk.content, end="")

    state = MyState(input="Any idea about salutation?")
    async for chunk, _ in graph.astream(input=state, config=config, stream_mode="messages"):
        if chunk.content:
            print(chunk.content, end="")
    
    state = MyState(input="What we were talking about?")
    async for chunk, _ in graph.astream(input=state, config=config, stream_mode="messages"):
        if chunk.content:
            print(chunk.content, end="")


    logger.info(tool_call_store)

if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
    # query = "Hello"
    # messages = [
    #     SystemMessage(content="You are a helpful assistant."),
    #     HumanMessage(content=query)
    # ]
    # res = model.invoke(messages)
    # print(res)
