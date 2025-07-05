from mcp_use import MCPClient
from mcp_use.adapters import LangChainAdapter

from langchain.agents import AgentExecutor, create_tool_calling_agent
from langchain.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain.memory import ConversationBufferWindowMemory

from dataclasses import dataclass

from langgraph.graph.message import MessagesState
from langgraph.graph import StateGraph, START, END

from langchain_openai import ChatOpenAI

from pydantic import BaseModel

# from helper import MCPConfigHelper

import os
from dotenv import load_dotenv

from logging import getLogger, StreamHandler

logger = getLogger(__name__)
logger.addHandler(StreamHandler())

@dataclass
class MyState(MessagesState):
    question: str
    agent_executor: AgentExecutor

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

deepseek_model = ChatOpenAI(model=model_name, base_url=model_base_url, api_key=model_api_key)
openai_model = ChatOpenAI(model=openai_model_name, base_url=openai_model_base_url, api_key=openai_model_api_key)

store = []

default_agent_id = ["agent_5a6f7b55af144aef", "agent_53132bb0d39f4fcd", "agent_9c0159df797f4ccf"]

mcp_config = {
    "mcpServers": {
        "shopping_agent": {
            "url": "http://127.0.0.1:8011/sse",
            "transport": "sse"
        },
        "agents_search": {
            "url": "http://127.0.0.1:8012/sse",
            "transport": "sse"
        },
        "mail_agent": {
            "url": "http://127.0.0.1:8013/sse",
            "transport": "sse"
        }
    }
}

async def instance_agent_executor(prefered_agent: list[str], chat_profile: dict, memory: ConversationBufferWindowMemory, user_id: str):
    # client_config = MCPConfigHelper.get_client_config(prefered_agent, user_id)
    client = MCPClient.from_dict(mcp_config)
    adapter = LangChainAdapter()
    tools = await adapter.create_tools(client)
    prompt = ChatPromptTemplate.from_messages([
        ("system", "作为一名专家，请根据提问内容做出合适的应答内容"),
        ("human", "{input}"),
        MessagesPlaceholder(variable_name="history"),
        MessagesPlaceholder(variable_name="agent_scratchpad"),
    ])

    if chat_profile and chat_profile == "deepseek":
        model = deepseek_model
    elif chat_profile and chat_profile == "openai":
        model = openai_model

    print(f"Using model: {model.model_name} with profile: {chat_profile}")

    agent = create_tool_calling_agent(llm=model, tools=tools, prompt=prompt)
    agent_executor = AgentExecutor(agent=agent, memory=memory, tools=tools, verbose=True)
    return agent_executor

async def stream_chat(state: MyState):
    async for event in state["agent_executor"].astream_events({"input": state["question"]}):
        event_type = event.get("event")
        data = event.get("data", {})
        if event_type == "on_chat_model_stream":
            token = data.get("chunk", {}).content
            if token:
                yield {"messages": [token]}
        elif event_type == "on_tool_end":
            tool_name = event.get("name")
            tool_output = event['data'].get('output')
            store.append({"name": tool_name, "output": tool_output})
            print(f"Tool name was: {tool_name}")
            print(f"Tool output was: {tool_output}")
                        
graph = (StateGraph(MyState)
    .add_node("call_mcp", stream_chat)
    .add_edge(START, "call_mcp")
    .add_edge("call_mcp", END)
    .compile())

# graph.get_graph().draw_mermaid_png(output_file_path="graph.png")

async def main():
    question = "我想买一部手机"
    memory = ConversationBufferWindowMemory(return_messages=True, k=2)
    user_id = "user1"
    agent_executor = await instance_agent_executor(question, memory, user_id)
    state = MyState(question=question, agent_executor=agent_executor)
    async for chunk, _ in graph.astream(input=state, stream_mode="messages"):
        if chunk.content:
            print(chunk.content, end="")
    print(store)

if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
