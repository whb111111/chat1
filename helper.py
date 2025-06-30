from pydantic import BaseModel
import requests

from langchain_huggingface import HuggingFaceEmbeddings
from langchain_chroma import Chroma
from langchain_core.example_selectors import SemanticSimilarityExampleSelector

import os
from dotenv import load_dotenv

import logging
from logging import getLogger, StreamHandler

logger = getLogger(__name__)
logger.setLevel(logging.DEBUG)
logger.addHandler(StreamHandler())

load_dotenv()

service_base_url = os.getenv("SERVICE_BASE_URL")
proxy_prefix_url= os.getenv("PROXY_SERVER_BASE_URL")
proxy_key= os.getenv("PROXY_KEY")
embedding_model_path = os.getenv("EMBEDDING_MODEL_PATH")
embedding_model_device = os.getenv("EMBEDDING_MODEL_DEVICE")

embeddings = HuggingFaceEmbeddings(
    model_name=embedding_model_path,
    model_kwargs = {"device": embedding_model_device},
    encode_kwargs={"normalize_embeddings": True}
)

class McpServer(BaseModel):
    url: str
    transport: str

class McpServerConfig(BaseModel):
    mcpServers: dict[str, McpServer]

class AgentResponseItem(BaseModel):
    agent_id: str
    agent_uri: str
    agent_tools_description: str

class AgentResponseList(BaseModel):
    total: int
    agents: list[AgentResponseItem]

class MCPConfigHelper:

    @classmethod
    def _request_agent_info_set(cls):
        get_agent_info_set_url = f"{service_base_url}/agents/search/list"
        logger.info(f"Request URL: {get_agent_info_set_url}")
        try:
            res = requests.get(get_agent_info_set_url)
            if res.status_code == 200:
                agent_resp_list = AgentResponseList.model_validate_json(res.content)
                logger.info(agent_resp_list.agents)
                return agent_resp_list.agents
            else:
                logger.error(f"Request get agent system list with status: {res.status_code}, content: {res.content}")
        except Exception as e:
            logger.error(f"Failed to request agent info: {e}")
        return None

    @classmethod
    def get_tools_description(cls) -> dict [str, str]:
        tools_description = {}
        try:
            agent_info_set = cls._request_agent_info_set()
            if agent_info_set:
                for agent in agent_info_set:
                    tools_description[agent.agent_id] = agent.agent_tools_description
            return tools_description
        except Exception:
            logger.error("Failed to get tools description.")
        return tools_description
    
    @classmethod
    def get_prefered_agent(cls, question: str):
        examples = []
        agent_info_set = MCPConfigHelper.get_tools_description()

        for agent_id in agent_info_set:
            agent_tools_description = agent_info_set[agent_id]
            examples.append({"input": agent_tools_description, "output": agent_id})

        examples.append({"input": "None of above", "output": "bypass"})
        to_vectorize = [" ".join(example.values()) for example in examples]
        vectorstore = Chroma.from_texts(to_vectorize, embeddings, metadatas=examples)
        example_selector = SemanticSimilarityExampleSelector(
            vectorstore=vectorstore, k=1
        )
        prefered_agent = [ item["output"] for item in example_selector.select_examples({"input": question}) if item["output"] != "bypass" ]
        logger.info(f"Prefered agent: {prefered_agent}")
        return prefered_agent

    @classmethod
    def get_client_config(cls, prefered_agent: list[str], user_id: str) -> dict[str, dict[str, str]]:
        mcp_server_config = McpServerConfig(mcpServers={})
        try:
            agent_info_set = cls._request_agent_info_set()
            if agent_info_set:
                for agent in agent_info_set:
                    agent_id = agent.agent_id
                    if agent_id in prefered_agent:
                        agent.agent_uri = f"{proxy_prefix_url}?agent_id={agent_id}&proxy_key={proxy_key}&user_id={user_id}"
                        mcp_server_config.mcpServers[agent_id] = McpServer(url=agent.agent_uri, transport="sse")
                client_config = mcp_server_config.model_dump()
                logger.info(f"Updated client config: {client_config}")
                return client_config
        except Exception as e:
            logger.error(f"Failed to sync up mcp config file: {e}")
        return mcp_server_config.model_dump()

if __name__ == "__main__":
    print(MCPConfigHelper.get_prefered_agent("我想买一部手机"))