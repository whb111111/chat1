"""UI normalization & rendering utilities for unified tool output.

Scheme B: Every upstream tool (MCP tool / orchestrator / local function) should
return a dict shaped like: {"ui_hint": str, "payload": {...}}

During migration, legacy tool outputs WITHOUT this shape are adapted here.
After migration, upstream should directly return the normalized shape and the
inference branches below can be trimmed.
"""
from __future__ import annotations
from typing import Any, Dict, List, Optional
import logging
from shopping_mall import ShoppingMall
from model import Order, Details, Logistics, Track, Receiver
from urllib.parse import urljoin
from a2a_chat.task_manager import TaskContext, get_task_manager
import json, os
from json import JSONDecodeError
import httpx

from uuid import uuid4
import redis

from a2a.client import A2ACardResolver, A2AClient
from a2a.types import (
    SendMessageRequest,
    MessageSendParams,
    TaskState
)

from contextlib import asynccontextmanager
from mcp import ClientSession
from mcp.client.sse import sse_client
from mcp.types import CallToolResult

a2a_mcp_url = os.getenv("A2A_MCP_URL")

@asynccontextmanager
async def init_session():
    async with sse_client(a2a_mcp_url) as (read_stream, write_stream):
        async with ClientSession(read_stream=read_stream, write_stream=write_stream) as session:
            logger.info('SSE ClientSession created, initializing...')
            await session.initialize()
            logger.info('SSE ClientSession initialized successfully.')
            yield session

async def call_mcp_tool(session: ClientSession, tool_name: str, item: any = None) -> CallToolResult:
    """Call the 'find_agent' tool on the connected MCP Server"""
    logger.info(f"Calling tool: {tool_name} with item: {item}")
    arguments = {}
    if item:
        arguments = item
    return await session.call_tool(name=tool_name, arguments=arguments)

try:
    import chainlit as cl  # type: ignore
except Exception:  # pragma: no cover
    cl = None  # fallback for non-runtime contexts

MALL_API_BASE_URL = os.environ.get("MALL_API_BASE_URL")

logger = logging.getLogger(__name__)

VALID_UI_HINTS = {"carousel", "mart", "confirm", "payment", "order_list", "agent_list", "text"}

# Optional legacy tool name -> ui_hint fallback map (will be phased out)
LEGACY_TOOL_UI_MAP = {
    "get_recent_agents": "carousel",  # example placeholder
    "search_agents_by_keyword": "carousel",
    "get_agent_by_id": "mart",
    "get_agent_by_name": "mart",
    "obtain_the_actual_product_name_to_search": "text",
    "shopping_decision_results": "mart",
    "get_order_list": "order_list",
}

A2A_BASE_URL = os.getenv("A2A_BASE_URL")


REDIS_HOST = os.environ.get("REDIS_HOST", "120.133.37.233")
REDIS_PORT = os.environ.get("REDIS_PORT", 6379)
REDIS_DB = os.environ.get("REDIS_DB", 0)

redis_client = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, db=REDIS_DB, decode_responses=True)

def _detect_ui_hint_from_output(output: Any) -> str | None:
    """Heuristic detection when upstream didn't set ui_hint.
    Adjust rules as real payload formats stabilize.
    """
    if not isinstance(output, (dict, list)):
        return None
    if isinstance(output, dict):
        if {"orders", "items"} & set(output.keys()):
            return "order_list"
        if all(k in output for k in ("price", "name")):
            return "mart"
        if "products" in output and isinstance(output["products"], list):
            return "carousel"
        if output.get("summary"):
            return "text"
    if isinstance(output, list):
        # List of products? look for id/name/price fields
        if output and isinstance(output[0], dict) and {"id", "name"} <= set(output[0].keys()):
            return "carousel"
    return None


es_base_url = os.getenv("ES_BASE_URL")
threshold = 0.35

async def query_products(keyword: str, field_list: Optional[list[str]] = None):
    url = f"{es_base_url}/products_index_new/_search"
    params = {"q": keyword}

    try:
        async with httpx.AsyncClient(auth=("elastic", "zen7.0804"), timeout=10.0) as client:
            resp = await client.get(url, params=params)

        if resp.status_code == 200:
            data = resp.json()
            max_score = data["hits"]["max_score"]
            hits = data["hits"]["hits"]
            results = []

            if hits:
                logger.info(f"hits: {hits}")
                for row in hits:
                    score = row["_score"]
                    logger.info(f"Max score: {max_score}, current score: {score}")

                    if max_score - score > threshold:
                        logger.info(f"Skip to collect as the diff is: {max_score - score}")
                        continue

                    record = row["_source"]
                    attributes_raw = record.get("attributes_data")

                    if attributes_raw:
                        try:
                            attributes = json.loads(attributes_raw)
                            record["attributes_data"] = attributes
                        except json.JSONDecodeError:
                            logger.warning(f"Invalid JSON in attributes_data: {attributes_raw}")
                            record["attributes_data"] = []
                    else:
                        record["attributes_data"] = []

                    logger.info(f"field_list: {field_list}")
                    if field_list:
                        item_store = {}
                        for field in field_list:
                            if field == "price":
                                item_store[field] = float(record[field])
                            else:
                                item_store[field] = record[field]
                        logger.info(f"Item store: {item_store}")
                        results.append(item_store)
                    else:
                        results.append(record)

                    logger.info(f"Query results: {results}")
            return results
        else:
            logger.error(f"Failed to request search products API with status code: {resp.status_code}")

    except httpx.RequestError as e:
        logger.error(f"HTTP request error occurred: {e}")

    return []

def parse_agent_data(data_string: str):
    agents = []
    
    # First, try to parse as JSON array (new format)
    try:
        # Check if it's a JSON array format
        data_string_stripped = data_string.strip()
        if data_string_stripped.startswith('[') and data_string_stripped.endswith(']'):
            json_data = json.loads(data_string_stripped)
            if isinstance(json_data, list):
                for agent in json_data:
                    if isinstance(agent, dict):
                        # Process config field if it exists and is a string
                        if "config" in agent and isinstance(agent["config"], str):
                            try:
                                agent["config"] = json.loads(agent["config"])
                            except json.JSONDecodeError:
                                pass  # Keep as string if decoding fails
                        agents.append(agent)
                return agents
    except json.JSONDecodeError:
        pass  # Fall back to text parsing
    
    # Fall back to original text parsing format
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
                # Clean up key and value by removing quotes and trailing commas
                clean_key = key.strip('"')
                clean_value = value.strip().rstrip(',').strip('"')
                agent_info[clean_key] = clean_value
        
        # Manually parse the "Config" field as it might contain escaped JSON
        if "Config" in agent_info:
            try:
                # Replace escaped quotes to make it a valid JSON string
                config_str = agent_info["Config"].replace('\\"', '"')
                # Load the config string as a JSON object
                agent_info["Config"] = json.loads(config_str)
            except json.JSONDecodeError as e:
                pass # Keep as string if decoding fails
        elif "config" in agent_info:
            try:
                # Handle lowercase config field
                config_str = agent_info["config"].replace('\\"', '"')
                agent_info["config"] = json.loads(config_str)
            except json.JSONDecodeError as e:
                pass # Keep as string if decoding fails
        
        agents.append(agent_info)
        
    return agents


def resolve_shopping_mall_order_list(wallet_address: str) -> tuple[str, list]:
    try:
        base_url = MALL_API_BASE_URL
        result = ShoppingMall.session_aware(wallet_address=wallet_address).list_order()
        order_list = []
        if result["status"] == "success":
            logger.info(f"Order data: {result["data"]["orders"]}, type: {type(result["data"]["orders"])}")
            order_results = result["data"]["orders"]
            for item in order_results:
                track = json.loads(item["logistics_track"].replace("'", "\""))
                details = Details(name=item["title"], image_url=urljoin(base_url, item["cover"]),
                                 quantity=item["count"], order_time=item["order_time"],
                                 amount=item["price"], status=item["status"])
                if track:
                    track = Track(time=track["time"], context=track["context"], ftime=track["ftime"], 
                                 area_code=track["areaCode"], area_name=track["areaName"], status=track["status"])
                logistics = Logistics(number=item["logistics_number"], name=item["logistics_name"], track=track)
                receiver = Receiver(name=item["receiver_name"], address=item["receiver_address"], phone=item["receiver_phone"])
                order = Order(id=item["order_number"], details=details, logistics=logistics, receiver=receiver)
                order_list.append(json.loads(order.model_dump_json()))
        return "ShoppingOrderList", {"items": order_list}
    except Exception as e:
        logger.error(f"Failed to load order list: {e}")
    return None, None

def resolve_shopping_mall_search_results(search_results: str) -> tuple[str, list]:
    if search_results:
        logger.info(f"Shopping mall search result: {search_results}")
        try:
            data = json.loads(search_results)
            if isinstance(data, str):
                data = json.loads(data)
            if isinstance(data, dict):
                id = data["id"]
                item_selection = ShoppingMall.mart_item_adapter(id)
                return "ShoppingMart", item_selection
            elif isinstance(data, list):
                item_show_list = []
                for item in data:
                    item_show_list.append({
                        "id": item["id"],
                        "name": item["title"],
                        "image_url": item["cover"],
                        "price": item["price"],
                    })
                return "ShoppingCarousel", {"items": item_show_list}
        except Exception as e:
            logger.error(f"Failed to load search result content: {e}")
    return None, None


def generate_id() -> str:
    return uuid4().hex

async def request_a2a(message: str, store_key: str) -> tuple[TaskState, str]:
    async with httpx.AsyncClient(timeout=20) as httpx_client:
        resolver = A2ACardResolver(
            httpx_client=httpx_client,
            base_url=A2A_BASE_URL
        )
        agent_card = await resolver.get_agent_card()
        logger.info(f"Fetched agent card: {agent_card}")

        client = A2AClient(
            httpx_client=httpx_client,
            agent_card=agent_card,
        )
        logger.info(f"A2AClient initialized.")
        send_message_payload: dict[str, any] = {
            "message": {
                "role": "user",
                "parts": [{"kind": "text", "text": message}],
                "message_id": generate_id() 
            }
        }

        context_id: str | None = None
        task_id: str | None = None
        payload = redis_client.get(store_key)
        if payload:
            try:
                context_info = json.loads(payload)
                context_id = context_info["context_id"]
                task_id = context_info["task_id"]
            except Exception as e:
                logger.error(f"Failed to loads context_info from payload: {e}")

        logger.info(f"Obtain context_id: {context_id}, task_id: {task_id}.")
        if context_id:
            send_message_payload["message"]["context_id"] = context_id
            logger.info(f"Set context_id: {context_id} to the send_message_payload")
        if task_id:
            send_message_payload["message"]["task_id"] = task_id
            logger.info(f"Set task_id: {task_id} to the send_message_payload")

        request = SendMessageRequest(
            id=generate_id(), params=MessageSendParams(**send_message_payload)
        )
        try:
            response = await client.send_message(request)
            result = response.root.result
            if result:
                state = result.status.state
                logger.info(f"**result.status.state: {state}")
                if isinstance(state, TaskState) and state == TaskState.completed:
                    for artifact in result.artifacts:
                        for part in artifact.parts:
                            section = part.root
                            if section.kind == "text":
                                logger.info(f"**task state: {state}, text: {section.text}")
                                return (state, section.text)
                elif isinstance(state, TaskState) and (state == TaskState.input_required or state == TaskState.working):
                    context_id = result.context_id
                    task_id = result.id
                    context_info = {"context_id": context_id, "task_id": task_id}
                    redis_client.set(store_key, json.dumps(context_info))
                    logger.info(f"Set key: {store_key}, context_info: {context_info}")
                    for part in result.status.message.parts:
                        section = part.root
                        if section.kind == "text":
                            logger.info(f"**task state: {state}, text: {section.text}")
                            return (state, section.text)
        except Exception as e:
            logger.error(f"Failed to request a2a server: {e}")
        return TaskState.unknown, ""


async def normalize_tool_output(tool_name: str, raw_output: Any, *, user_id: Optional[str] = None, question: Optional[str] = None) -> Dict[str, Any]:
    """Convert arbitrary tool output to unified {ui_hint, payload} structure.

    增强: 为特定工具（代理检索/商品检索/决策结果/订单列表）复刻原先在主流程中的 props 组装逻辑，避免在主逻辑里分支。

    Priority:
      1. Special-case original bespoke tool handling (agents / product search / decision / order list)
      2. Already normalized (has ui_hint & payload)
      3. raw_output has explicit ui_hint
      4. Legacy map based on tool_name
      5. Heuristic detection
      6. Fallback to text
    """
    logger.info(f"call tool_name: {tool_name}, raw_output: {raw_output}")
    try:
        # --- 1. Special cases replicate legacy rendering props ---
        # Agent search/listing tools → AgentList component
        if tool_name in [
            "get_recent_agents",
            "search_agents_by_keyword",
            "get_agent_by_id",
            "get_agent_by_name",
        ]:
            agents: List[Dict[str, Any]] = []
            if isinstance(raw_output, str):
                try:
                    agents = parse_agent_data(raw_output)
                except Exception as e:  # pragma: no cover
                    logger.error(f"parse_agent_data failed: {e}")
            elif isinstance(raw_output, list):
                # Assume already list of agent dicts
                agents = [a for a in raw_output if isinstance(a, dict)]
            payload = {"agents": agents}
            return {"ui_hint": "agent_list", "payload": payload}
        
        if tool_name == "get_order_list":
            # Use local resolve function directly
            if user_id:
                try:
                    element_name, props_obj = resolve_shopping_mall_order_list(user_id)
                    if element_name == "ShoppingOrderList" and props_obj:
                        return {"ui_hint": "order_list", "payload": props_obj}
                except Exception as e:  # pragma: no cover
                    logger.error(f"resolve_shopping_mall_order_list failed: {e}")
            # fallback empty list
            return {"ui_hint": "order_list", "payload": {"items": []}}
        
        if tool_name == "collect_info_to_invoke_agent":
            try:
                resp_content = json.loads(raw_output)
                message = resp_content["response"]
                store_key = "A2A_" + user_id
                _, result = await request_a2a(message, store_key)
                try:
                    result_data = json.loads(result)

                    redis_client.delete(store_key)
                    logger.info(f"Deleting last stored A2A context session by key: {store_key}")
                    
                    arguments = json.loads(result_data["arguments"])
                    logger.info(f"** arguments: {arguments}")
                    
                    filtered_products = await query_products(keyword=arguments["product_name"])
                    raw_output = json.dumps(filtered_products)
                    # Use local resolve function directly
                    element_name = None
                    props_obj: Dict[str, Any] | None = None
                    try:
                        element_name, props_obj = resolve_shopping_mall_search_results(raw_output)
                    except Exception as e:  # pragma: no cover
                        logger.error(f"resolve_shopping_mall_search_results failed: {e}")

                    task_context = TaskContext(
                        user_id=user_id,
                        session_id=user_id,
                        user_query={"question": question, "recipient_address": arguments["recipient_address"], "spend_quote": ["spend_quote"]},
                        current_state={"tool_output": filtered_products},
                    )
                    task_manager = get_task_manager(user_id)
                    plan = await task_manager.handle_mcp_tool_result("shopping_decision_results", filtered_products, task_context)
                    if plan:
                        logger.info(f"[TaskPlan] Started plan_id={plan.plan_id} for tool={tool_name}")

                    if element_name and props_obj:
                        # Map element name to ui_hint
                        if element_name == "ShoppingMart":
                            return {"ui_hint": "mart", "payload": props_obj}
                        if element_name == "ShoppingCarousel":
                            return {"ui_hint": "carousel", "payload": props_obj}
                except JSONDecodeError:
                    shopping_mall = ShoppingMall.session_aware(wallet_address=user_id)
                    if result == "PROVIDE_ADDRESS":
                        return {"ui_hint": "select_address", "payload": {"Token": shopping_mall.token, "wallet_address": user_id}}
                    elif result == "PROVIDE_AMOUNT":
                        return {"ui_hint": "set_budget_box", "payload": {}}
                    return {"ui_hint": result, "payload": {"items": {"response": result}}}
            except Exception as e:
                logger.error(f"Failed to loads message to collect_info_to_invoke_agent: {e}")
        
        logger.info(f"No suitable tool results found.: {tool_name}")

    except Exception as e:  # pragma: no cover
        logger.error(f"normalize_tool_output failed: {e}")
        return {"ui_hint": "text", "payload": {"content": "(解析工具结果失败)"}}


async def render_ui(ui_hint: str, payload: Optional[Dict[str, Any]] = None):
    """Render UI elements via Chainlit.

    This is the ONLY place UI components are emitted.
    Parameters:
      ui_hint: hint name (e.g. 'carousel', 'mart', 'text')
      payload: props/payload for the UI element
    """
    if cl is None:
        logger.warning("Chainlit not available; render skipped.")
        return

    ui_hint = ui_hint or "text"
    payload = payload or {}
    logger.info(f"Rendering UI with hint: {ui_hint}, payload: {payload}")

    try:
        if ui_hint == "carousel":
            await cl.Message(content="", elements=[cl.CustomElement(name="ShoppingCarousel", props=payload)]).send()
        elif ui_hint == "mart":
            await cl.Message(content="", elements=[cl.CustomElement(name="ShoppingMart", props=payload)]).send()
        elif ui_hint == "product":
            await cl.Message(content="", elements=[cl.CustomElement(name="ShoppingProduct", props=payload)]).send()
        elif ui_hint == "confirm":
            await cl.Message(content="", elements=[cl.CustomElement(name="ShoppingConfirm", props=payload)]).send()
        elif ui_hint == "payment":
            await cl.Message(content="", elements=[cl.CustomElement(name="ShoppingPayment", props=payload)]).send()
        elif ui_hint == "order_list":
            await cl.Message(content="", elements=[cl.CustomElement(name="ShoppingOrderList", props=payload)]).send()
        elif ui_hint == "agent_list":
            await cl.Message(content="", elements=[cl.CustomElement(name="AgentList", props=payload)]).send()
        elif ui_hint == "select_address":
            await cl.Message(content="", elements=[cl.CustomElement(name="SelectAddress", props=payload)]).send()
        elif ui_hint == "set_budget_box":
            await cl.Message(content="", elements=[cl.CustomElement(name="SetBudgetBox", props=payload)]).send()
        else:  # text
            content = payload.get("content") or payload.get("summary") or str(payload)
            await cl.Message(content=content).send()
    except Exception as e:  # pragma: no cover
        logger.error(f"render_ui failed for {ui_hint}: {e}")
        await cl.Message(content="展示结果出现异常").send()
