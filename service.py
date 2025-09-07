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

# Import task manager
from a2a_chat.task_manager import get_task_manager, TaskContext, TASK_PLANNING_TRIGGERS

load_dotenv()

class ChatInput(BaseModel):
    input: str

model_name = os.getenv("MODEL_NAME")
model_base_url = os.getenv("MODEL_BASE_URL")
model_api_key = os.getenv("MODEL_API_KEY")

openai_model_name = os.getenv("OPENAI_MODEL_NAME")
openai_model_base_url = os.getenv("OPENAI_MODEL_BASE_URL")
openai_model_api_key = os.getenv("OPENAI_MODEL_API_KEY")

cerebras_model_name = os.getenv("CEREBRAS_MODEL_NAME", "llama3.1-8b")
cerebras_base_url = os.getenv("CEREBRAS_BASE_URL", "https://api.cerebras.ai/v1")
cerebras_api_key = os.getenv("CEREBRAS_API_KEY")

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
        "shopping_agent": {
            "url": "http://127.0.0.1:8011/sse",
            "transport": "sse"
        },
        # "agents_search": {
        #     "url": "http://127.0.0.1:8012/sse",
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
        ("system", "You are a helpful assistant with access to powerful tools."
        " Use the tools to assist the user with their shopping needs."
        " When you identify the user's intention to purchase, please use the tool to provide recommended products."
        " After providing product recommendations and when the user makes a final shopping decision, you must call summarize_and_format_results to process the final results."
        " If the user inputs the purchase intention in Chinese, please answer in Chinese."),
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
        model = ChatOpenAI(model="gpt-4o", base_url=openai_model_base_url, api_key=openai_model_api_key)
    elif chat_profile and chat_profile == "gpt-oss-120b":
        # Shortcut to use Cerebras 120B model explicitly via chat_profile
        model = ChatOpenAI(model="gpt-oss-120b", base_url=cerebras_base_url, api_key=cerebras_api_key, max_retries=1)
    else:
        # Fallback to default model configuration
        model = ChatOpenAI(model=model_name, base_url=model_base_url, api_key=model_api_key)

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

            # Defer task planning until AFTER UI rendering so user sees list first
            # needs_task_plan = tool_name in TASK_PLANNING_TRIGGERS
            # if needs_task_plan:
            #     logger.info(f"Deferring task planning for tool {tool_name} until after UI render")

            # Special handling for shopping decision results
            if tool_name == "summarize_and_format_results":
                logger.info(f"Processing shopping decision results: {tool_output}")
                # Add any specific processing logic for shopping decisions here

            # Store tool call (with flag) for UI rendering phase in main.on_message
            tool_call_store[user_id].append({
                "name": tool_name,
                "output": tool_output
               # "needs_task_plan": needs_task_plan
            })
            logger.info(f"Stream Chat Tool result -> name: {tool_name}; output: \n{tool_output}")
        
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
