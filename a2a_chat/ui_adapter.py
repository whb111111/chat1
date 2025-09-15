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
import json, os
from json import JSONDecodeError
import httpx

from .a2a_client import request_a2a  # Add this import or adjust the path as needed
from .cl_task_manager import execute_all_tasks

from uuid import uuid4
import redis

try:
    import chainlit as cl  # type: ignore
except Exception:  # pragma: no cover
    cl = None  # fallback for non-runtime contexts

MALL_API_BASE_URL = os.environ.get("MALL_API_BASE_URL")

logger = logging.getLogger(__name__)

VALID_UI_HINTS = {"carousel", "mart", "confirm", "payment", "order_list", "agent_list", "text"}

REDIS_HOST = os.environ.get("REDIS_HOST", "120.133.37.233")
REDIS_PORT = os.environ.get("REDIS_PORT", 6379)
REDIS_DB = os.environ.get("REDIS_DB", 0)

redis_client = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, db=REDIS_DB, decode_responses=True)


# Optional legacy tool name -> ui_hint fallback map (will be phased out)
LEGACY_TOOL_UI_MAP = {
    "get_recent_agents": "carousel",  # example placeholder
    "search_agents_by_keyword": "carousel",
    "get_agent_by_id": "mart",
    "get_agent_by_name": "mart",
    "obtain_the_actual_product_name_to_search": "text",
    "summarize_and_format_results": "mart",
    "get_order_list_with_any_conditions": "order_list",
}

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

es_base_url = os.getenv("MALL_ES_BASE_URL")
threshold = 15

async def query_products(keyword: str, field_list: Optional[list[str]] = None):
    url = f"{es_base_url}/products_full_index_v1/_search"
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
                            if field == "priceFee":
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
        base_url = MALL_API_BASE_URL
        result = ShoppingMall.session_aware(wallet_address=wallet_address).list_order()

        order_list = []
        if result['status'] == 'success':
            logger.info(f"Order data: {result['data']}, type: {type(result['data'])}")
            order_results = result['data']
            
            for order_data in order_results:
                for item in order_data["orderItems"]:
                    try:
                        # 为每个订单项重新初始化 track 变量
                        track_obj = None
                        logistics_track = order_data.get("logisticsTrack")
                        
                        if logistics_track and isinstance(logistics_track, str):
                            try:
                                track_data = json.loads(logistics_track.replace("'", "\""))['data']
                                if track_data and isinstance(track_data, list) and len(track_data) > 0:
                                    first_track = track_data[0]
                                    track_obj = Track(
                                        time=first_track.get("time", ""), 
                                        context=first_track.get("context", ""), 
                                        ftime=first_track.get("ftime", ""),
                                        area_code=first_track.get("areaCode", ""), 
                                        area_name=first_track.get("areaName", ""), 
                                        status=first_track.get("status", "")
                                    )
                            except (json.JSONDecodeError, KeyError, IndexError) as e:
                                logger.warning(f"Failed to parse logistics track: {e}")
                                track_obj = None

                        logger.info(f"Order data1: {item.get('spuName', '')}, {item.get('pic', '')}, {item.get('count', 1)}, {item.get('shopCartTime', '')}, {item.get('price', '')}, {order_data.get('status', '')}")
                        status_mapping = {
                         6: "Pending Payment",
                         1: "Pending Payment",
                         2: "Paid",
                         7: "Cancelled",
                         3: "Delivered"
                       }   

                        order_status = order_data.get('status', '')
                        details = Details(
                            name=item.get("spuName", ""), 
                            image_url=item.get("pic", ""),
                            quantity=item.get("count", 1), 
                            order_time=item.get("shopCartTime", ""),
                            amount=item.get("price", ""), 
                            status=status_mapping.get(order_status, "")
                        )
                        
                        
                        # 使用安全的get方法获取物流信息
                        logistics = Logistics(
                            number=order_data.get("deliveryNumber", ""),
                            name=order_data.get("deliveryName", ""),
                            track=track_obj
                        )
                        
                        receiver = Receiver(
                            name=order_data.get("consignee", ""),
                            address=order_data.get("addr", ""),
                            phone=order_data.get("mobile", "")
                        )
                        
                        order = Order(
                            id=str(order_data.get("orderId", "")),
                            details=details,
                            logistics=logistics,
                            receiver=receiver
                        )
                        
                        order_list.append(json.loads(order.model_dump_json()))
                        
                    except Exception as item_error:
                        logger.error(f"Error processing order item: {item_error}")
                        continue
        logger.info(f"Order order_list: {order_list}")
        return "ShoppingOrderList", {"items": order_list}

def resolve_shopping_mall_search_results(search_results: str) -> tuple[str, list]:
    if search_results:
        logger.info(f"Shopping mall search result: {search_results}")
        try:
            data = json.loads(search_results)
            if isinstance(data, str):
                data = json.loads(data)
            if isinstance(data, dict):
                id = data["spuId"]
                item_selection = ShoppingMall.mart_item_adapter(id)
                return "ShoppingMart", item_selection
            elif isinstance(data, list):
                item_show_list = []
                category_ids = []
                spu_ids = []
                for item in data:
                    spu_id = item["spuId"]
                    item_show_list.append({
                        "id": spu_id,
                        "name": item["spuName"],
                        "model": item.get("model", ""),
                        "image_url": item["mainImgUrl"],
                        "price": item["priceFee"],
                        "shopId": item.get("shopId", ""), 
                        "shopName": item.get("shopName", ""),
                        "sku_id": item.get("skuId", 0),
                        "stock": item.get("stock", 0)
                    })
                    categoryId = item.get("categoryId")
                    if categoryId and categoryId not in category_ids:
                        category_ids.append(categoryId)
                    if spu_id and spu_id not in spu_ids:
                       spu_ids.append(spu_id)   

                user = cl.user_session.get("user")
                user_id = ""
                if user and user.identifier:
                    user_id = user.identifier
                    logger.info(f"chosen_spu_ids_spu_ids: {spu_ids}")
                    redis_client.set("chosen_spu_ids_" + user_id, json.dumps(spu_ids))

                category_props = ShoppingMall.get_category_props(category_ids)
                logger.info(f"category_props {category_props}")

                props = {"items": item_show_list, "props": category_props, "wallet_address": user_id}

                return "ShoppingCarousel", props
        except Exception as e:
            logger.error(f"Failed to load search result content: {e}")
    return None, None


async def normalize_tool_output(tool_name: str, raw_output: Any, *, user_id: Optional[str] = None, question: Optional[str] = None, **kwargs) -> Dict[str, Any]:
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

        if tool_name == "get_order_list_with_any_conditions":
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
        
        if tool_name == "understand_shopping_relevant_message":
            try:
                shopping_mode = kwargs["shopping_mode"]
                logger.info(f"Current shopping mode is: {shopping_mode}")
                resp_content = json.loads(raw_output)
                logger.info(f"resp_content: {resp_content}")
                message = resp_content["response"]
                store_key = "A2A_" + user_id

                a2a_payload = redis_client.get(store_key)
                if not a2a_payload:
                    confirm_message = f"The current shopping mode is {shopping_mode}"
                    await request_a2a(confirm_message, store_key)
                    import asyncio
                    await asyncio.sleep(2)

                _, result = await request_a2a(message, store_key)
                try:
                    result_data = json.loads(result)
                    for message_category in result_data:
                        if message_category in ["PROVIDE_ADDRESS", "PROVIDE_AMOUNT", "PROVIDE_NAME", "BYPASS"]:
                            content = result_data[message_category]
                            if message_category in ["PROVIDE_ADDRESS", "PROVIDE_AMOUNT", "PROVIDE_NAME"]:
                                await render_ui(ui_hint="text", payload={"content": content})
                                shopping_mall = ShoppingMall.session_aware(wallet_address=user_id)
                                return {"ui_hint": "select_address", "payload": {"Token": shopping_mall.token, "wallet_address": user_id}}
                            elif message_category == "BYPASS":
                                await render_ui(ui_hint="text", payload={"content": content})
                                return
                            
                    redis_client.delete(store_key)
                    logger.info(f"Deleting last stored A2A context session by key: {store_key}")
                    
                    redis_client.set(f"check_status_{user_id}", "finish")
                    logger.info(f"Update payment check status to finish for user_id: {user_id}")
                    
                    content = result_data["message"]
                    logger.info(f"** last confirm message: {content}")
                    await render_ui(ui_hint="text", payload={"content": content})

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

                    if shopping_mode == "manual" and element_name and props_obj:
                        # Map element name to ui_hint
                        if element_name == "ShoppingMart":
                            return {"ui_hint": "mart", "payload": props_obj}
                        if element_name == "ShoppingCarousel":
                            return {"ui_hint": "carousel", "payload": props_obj}
                    elif shopping_mode == "auto":

                        if element_name == "ShoppingMart":
                            await render_ui(ui_hint="mart", payload=props_obj)
                        if element_name == "ShoppingCarousel":
                            await render_ui(ui_hint="carousel", payload=props_obj)
                            
                        shopping_mall = ShoppingMall.session_aware(wallet_address=user_id)
                        session_id = shopping_mall.token
                        user_query = result_data["arguments"]
                        recipient_address_id = arguments["recipient_address_id"]
                        logger.info(f"** Got recipient address id: {recipient_address_id} from arguments")
                        user_address_info = {}
                        res_user_address_list = ShoppingMall.list_user_address_v1(wallet_address=user_id, token=shopping_mall.token)
                        if res_user_address_list["status"] == "success":
                            mall_user_address_list = res_user_address_list["data"]
                            for mall_user_address in mall_user_address_list:
                                if mall_user_address["addrId"] == recipient_address_id:
                                    user_address_info["addrId"] = mall_user_address["addrId"]
                                    user_address_info["address"] = mall_user_address["addr"]
                                    user_address_info["username"] = mall_user_address["consignee"]
                                    user_address_info["mobile"] = mall_user_address["mobile"]
                                    break

                        execution_payload = {
                            "items": filtered_products,
                            "user_select_address_info": user_address_info
                        }
                        await execute_all_tasks(user_id, session_id, user_query, execution_payload)
                        return {"ui_hint": "text", "payload": {"content": "Finished"}}
                except JSONDecodeError as e:
                    logger.error(f"Failed to load JSON from a2a message: {e}")
                    return {"ui_hint": "text", "payload": {"content": f"Failed to load JSON from a2a message: {e}"}}
            except Exception as e:
                logger.error(f"Failed to loads message to collect_info_to_invoke_agent: {e}")
                return {"ui_hint": "text", "payload": {"content": f"Failed to loads message to collect_info_to_invoke_agent: {e}"}}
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
            logger.info(f"Rendering UI with hint: payment, payload: {payload}")
            await cl.Message(content="", elements=[cl.CustomElement(name="ShoppingPayment", props=payload)]).send()
        elif ui_hint == "order_list":
            await cl.Message(content="", elements=[cl.CustomElement(name="ShoppingOrderList", props=payload)]).send()
        elif ui_hint == "agent_list":
            await cl.Message(content="", elements=[cl.CustomElement(name="AgentList", props=payload)]).send()
        elif ui_hint == "select_address":
            await cl.Message(content="", elements=[cl.CustomElement(name="SelectAddress", props=payload)]).send()
        elif ui_hint == "set_budget_box":
            await cl.Message(content="", elements=[cl.CustomElement(name="SetBudgetBox", props=payload)]).send()
        elif ui_hint == "register_avatar":
            await cl.Message(content="", elements=[cl.CustomElement(name="RegistAvatar", props=payload)]).send()
        elif ui_hint == "order_show":
            await cl.Message(content="", elements=[cl.CustomElement(name="OrderShow", props=payload)]).send()
        else:  # text
            content = payload.get("content") or payload.get("summary") or str(payload)
            await cl.Message(content=content).send()
    except Exception as e:  # pragma: no cover
        logger.error(f"render_ui failed for {ui_hint}: {e}")
        await cl.Message(content="展示结果出现异常").send()
