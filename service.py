from mcp_use import MCPClient
from mcp_use.adapters import LangChainAdapter

from langchain.agents import AgentExecutor, create_tool_calling_agent
from langchain.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain.memory import ConversationBufferMemory

from dataclasses import dataclass

from langgraph.graph.message import MessagesState
from langgraph.graph import StateGraph, START, END

from pydantic import BaseModel

from few_shot import chain, model

from logging import getLogger, StreamHandler

logger = getLogger(__name__)
logger.addHandler(StreamHandler())

@dataclass
class MyState(MessagesState):
    question: str
    agent_executor: AgentExecutor

class ChatInput(BaseModel):
    input: str

config = {
    "mcpServers": {
        "agent_search": {
            "url": "http://localhost:8000/sse",
            "transport": "sse"
        }
    }
}

memory = ConversationBufferMemory(memory_key="chat_history", return_messages=True, output_key="output")


async def instance_agent_executor():
    client = MCPClient.from_dict(config)
    adapter = LangChainAdapter()
    tools = await adapter.create_tools(client)
    prompt = ChatPromptTemplate.from_messages([
        ("system", "You are a helpful assistant with access to powerful tools."),
        ("human", "{input}"),
        MessagesPlaceholder(variable_name="chat_history"),
        MessagesPlaceholder(variable_name="agent_scratchpad"),
    ])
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
                
async def call_model(state: MyState):
    resp = model.astream([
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
    .add_node("call_fewshot", call_fewshot)
    .add_node("call_mcp", stream_chat)
    .add_edge(START, "call_mcp")
    .add_edge("call_fewshot", END)
    .compile())

# graph.get_graph().draw_mermaid_png(output_file_path="graph.png")

async def main():
    agent_executor = await instance_agent_executor()
    state = MyState(question="我想购买", agent_executor=agent_executor)
    async for chunk, _ in graph.astream(input=state, stream_mode="messages"):
        print(chunk)

if __name__ == "__main__":
    import asyncio
    asyncio.run(main())