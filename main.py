import chainlit as cl

from service import graph, instance_agent_executor, MyState
from langchain.schema.runnable.config import RunnableConfig
from few_shot import example_selector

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

@cl.on_chat_start
async def prepare():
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
    print(action.payload)
    await cl.Message(content=action.payload).send()
    await action.remove()

@cl.action_callback("fetch")
async def on_click_item(action: cl.Action):
    agent = action.payload
    agent_id = agent["id"]
    print(f"Received agent_id: {agent_id}")
    await cl.Message(content=f"Invoke agent: {agent_id} with config: {agent_detail[agent_id]}").send()