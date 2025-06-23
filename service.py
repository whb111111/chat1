from mcp_use import MCPClient
from mcp_use.adapters import LangChainAdapter

from langchain_openai.chat_models import ChatOpenAI
from langchain.agents import AgentExecutor, create_tool_calling_agent
from langchain.prompts import ChatPromptTemplate, MessagesPlaceholder

from dataclasses import dataclass

from langgraph.graph.message import MessagesState
from langgraph.graph import StateGraph, START, END

from pydantic import BaseModel
from typing import Literal

from few_shot import chain


from logging import getLogger, StreamHandler

logger = getLogger(__name__)
logger.addHandler(StreamHandler())


llm = ChatOpenAI(model="Qwen2.5-72B-Instruct", base_url="http://61.49.53.36:8000/v1", api_key="12345", streaming=True)

@dataclass
class MyState(MessagesState):
    question: str
    agent_executor: AgentExecutor

class ChatInput(BaseModel):
    input: str

config = {
    "mcpServers": {
        "agent_search": {
            "url": "http://120.133.37.233:38000/sse?agent_id=111551110000000000000045&proxy_key=a8a34704-d22f-466e-91aa-f9851b16817b&user_id=1111111",
            "transport": "sse"
        }
    }
}

async def instance_agent_executor():
    client = MCPClient.from_dict(config)
    adapter = LangChainAdapter()
    tools = await adapter.create_tools(client)
    prompt = ChatPromptTemplate.from_messages([
        ("system", "You are a helpful assistant with access to powerful tools."),
        ("human", "{input}"),
        MessagesPlaceholder(variable_name="agent_scratchpad"),
    ])
    agent = create_tool_calling_agent(llm=llm, tools=tools, prompt=prompt)
    agent_executor = AgentExecutor(agent=agent, tools=tools, verbose=True)
    return agent_executor

async def stream_chat(state: MyState):
    async for event in state["agent_executor"].astream_events({"input": state["question"]}):
        event_type = event.get("event")
        data = event.get("data", {})
        if event_type == "on_chat_model_stream":
            token = data.get("chunk", {}).content
            if token:
                yield {"messages": [token]}
                
async def call_model(state: MyState):
    resp = llm.astream([
        {"role": "system", "content": f"You're a helpful assistant to answer the question."},
        {"role": "user", "content": f"{state["question"]}"}
    ])
    async for chunk in resp:
        yield {"messages": [chunk]}

async def call_fewshot(state: MyState):
    resp = chain.astream({"input": state["question"]})
    async for chunk in resp:
        yield {"messages": [chunk]}

graph = (StateGraph(MyState)
    # .add_node(stream_chat)
    .add_node("call_fewshot", call_fewshot)
    .add_node("call_mcp", stream_chat)
    .add_edge(START, "call_fewshot")
    .add_edge("call_mcp", END)
    .compile())

# graph.get_graph().draw_mermaid_png(output_file_path="graph.png")