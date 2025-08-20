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


def normalize_tool_output(tool_name: str, raw_output: Any, *, user_id: Optional[str] = None, question: Optional[str] = None) -> Dict[str, Any]:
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

        # Product name → search results (may become carousel or mart)
        if tool_name in [
            "obtain_the_actual_product_name_to_search",
            "shopping_decision_results",
        ]:
            # Use local resolve function directly
            element_name = None
            props_obj: Dict[str, Any] | None = None
            try:
                element_name, props_obj = resolve_shopping_mall_search_results(raw_output)
            except Exception as e:  # pragma: no cover
                logger.error(f"resolve_shopping_mall_search_results failed: {e}")

            if element_name and props_obj:
                # Map element name to ui_hint
                if element_name == "ShoppingMart":
                    return {"ui_hint": "mart", "payload": props_obj}
                if element_name == "ShoppingCarousel":
                    return {"ui_hint": "carousel", "payload": props_obj}
                else:
                    return {"ui_hint": "text", "payload": {"content": str(raw_output)}}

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

        # --- 2+. Generic normalization pipeline ---
        if isinstance(raw_output, dict) and "ui_hint" in raw_output and "payload" in raw_output:
            ui_hint = raw_output["ui_hint"]
            if ui_hint not in VALID_UI_HINTS:
                ui_hint = "text"
            return {"ui_hint": ui_hint, "payload": raw_output.get("payload", {})}

        # Some tools may directly set ui_hint at top-level plus data
        if isinstance(raw_output, dict) and "ui_hint" in raw_output and "payload" not in raw_output:
            ui_hint = raw_output.get("ui_hint") or "text"
            payload = {k: v for k, v in raw_output.items() if k != "ui_hint"}
            if ui_hint not in VALID_UI_HINTS:
                ui_hint = "text"
            return {"ui_hint": ui_hint, "payload": payload}

        ui_hint = LEGACY_TOOL_UI_MAP.get(tool_name)
        if not ui_hint:
            ui_hint = _detect_ui_hint_from_output(raw_output) or "text"

        # Build payload depending on hint
        payload: Dict[str, Any]
        if ui_hint == "carousel":
            # Expect list of product-like dicts → items
            if isinstance(raw_output, dict) and "items" in raw_output:
                payload = {"items": raw_output.get("items", [])}
            else:
                items = raw_output if isinstance(raw_output, list) else []
                payload = {"items": items}
        elif ui_hint == "order_list":
            if isinstance(raw_output, dict) and "items" in raw_output:
                payload = {"items": raw_output.get("items", [])}
            else:
                payload = {"items": []}
        elif ui_hint == "agent_list":
            if isinstance(raw_output, dict) and "agents" in raw_output:
                payload = {"agents": raw_output.get("agents", [])}
            else:
                payload = {"agents": []}
        elif ui_hint in {"mart", "confirm", "payment"}:
            payload = raw_output if isinstance(raw_output, dict) else {}
        else:  # text
            if isinstance(raw_output, str):
                payload = {"content": raw_output}
            elif isinstance(raw_output, dict) and "content" in raw_output:
                payload = {"content": raw_output["content"]}
            else:
                payload = {"content": str(raw_output)}
        logger.info(f"\nNormalized to ui_hint: {ui_hint}, payload: {payload}")
        return {"ui_hint": ui_hint, "payload": payload}
    except Exception as e:  # pragma: no cover
        logger.error(f"normalize_tool_output failed: {e}")
        return {"ui_hint": "text", "payload": {"content": "(解析工具结果失败)"}}


async def render_ui(normalized: Dict[str, Any]):
    """Render a normalized object through Chainlit.
    This is the ONLY place UI components are emitted.
    """
    if cl is None:
        logger.warning("Chainlit not available; render skipped.")
        return

    ui_hint = normalized.get("ui_hint", "text")
    payload = normalized.get("payload", {})
    logger.info(f"Rendering UI with hint: {ui_hint}, payload: {payload}")

    try:
        if ui_hint == "carousel":
            await cl.Message(content="", elements=[cl.CustomElement(name="ShoppingCarousel", props=payload)]).send()
        elif ui_hint == "mart":
            await cl.Message(content="", elements=[cl.CustomElement(name="ShoppingMart", props=payload)]).send()
        elif ui_hint == "confirm":
            await cl.Message(content="", elements=[cl.CustomElement(name="ShoppingConfirm", props=payload)]).send()
        elif ui_hint == "payment":
            await cl.Message(content="", elements=[cl.CustomElement(name="ShoppingPayment", props=payload)]).send()
        elif ui_hint == "order_list":
            await cl.Message(content="", elements=[cl.CustomElement(name="ShoppingOrderList", props=payload)]).send()
        elif ui_hint == "agent_list":
            await cl.Message(content="", elements=[cl.CustomElement(name="AgentList", props=payload)]).send()
        else:  # text
            content = payload.get("content") or payload.get("summary") or str(payload)
            await cl.Message(content=content).send()
    except Exception as e:  # pragma: no cover
        logger.error(f"render_ui failed for {ui_hint}: {e}")
        await cl.Message(content="展示结果出现异常").send()
