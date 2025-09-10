import token
from log import logger

import chainlit as cl
from chainlit import context
from chainlit.chat_context import chat_context

from typing import Optional, Dict
import jwt
import os
import json
from requests.auth import HTTPBasicAuth
from fastapi import Request, Response
from orderstatusanalyzer import OrderStatusAnalyzer
import http.cookies
import time

from service import MyState, tool_call_store, get_graph
# from helper import MCPConfigHelper

import requests
import asyncio

from dotenv import load_dotenv
import os
import redis

from typing import Any
from urllib.parse import urljoin

from shopping_mall import ShoppingMall
from model import Order, Details, Logistics, Track, Receiver
from a2a_chat.ui_adapter import normalize_tool_output, render_ui
from a2a_chat.task_manager import get_task_manager, TaskContext, TASK_PLANNING_TRIGGERS
from a2a_chat.cl_task_manager import get_or_create_task_list, execute_all_tasks

import json
from openai import OpenAI

load_dotenv()

REDIS_HOST = os.environ.get("REDIS_HOST", "120.133.37.233")
REDIS_PORT = os.environ.get("REDIS_PORT", 6379)
REDIS_DB = os.environ.get("REDIS_DB", 0)
PAYMENT_API_BASE_URL = os.environ.get("PAYMENT_API_BASE_URL")

MALL_API_BASE_URL = os.environ.get("MALL_API_BASE_URL")
MALL_ES_BASE_URL = os.environ.get("MALL_ES_BASE_URL")

redis_client = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, db=REDIS_DB, decode_responses=True)



JWT_BLACKLIST = set()
user_memories = {}

@cl.header_auth_callback
async def header_auth_callback(headers: Dict[str, str]) -> Optional[cl.User]:
    visitor =  cl.User(identifier="Visitor", metadata={"wallet_type": "N/A"})
    cookie_string = headers.get("cookie")
    if not cookie_string:
        logger.error("No 'Cookie' header found.")
        return visitor
    try:
        # Parse the cookie string
        C = http.cookies.SimpleCookie()
        C.load(cookie_string)
        auth_token_cookie = C.get("cl_metamask_token") # Get your specific cookie by name

        if not auth_token_cookie:
            logger.error("No 'cl_metamask_token' cookie found.")
            return visitor

        auth_token = auth_token_cookie.value

        auth_secret = os.environ.get("CHAINLIT_AUTH_SECRET")
        if not auth_secret:
            logger.error("CHAINLIT_AUTH_SECRET not set, cannot verify token in header_auth_callback.")
            return visitor

        # Decode and verify the JWT
        payload = jwt.decode(auth_token, auth_secret, algorithms=["HS256"])

        user_identifier = payload.get("sub")
        wallet_type = payload.get("wallet_type")

        if user_identifier and wallet_type == "metamask":
            logger.info(f"Header authenticated user: {user_identifier}")
            return cl.User(identifier=user_identifier, metadata={"wallet_type": wallet_type})
        else:
            logger.error("Invalid token payload or wallet_type mismatch in header_auth_callback.")
            return None
    except jwt.ExpiredSignatureError:
        logger.error("Authentication token expired in header_auth_callback.")
        return None
    except jwt.InvalidTokenError as e:
        logger.error(f"Invalid authentication token in header_auth_callback: {e}")
        return None
    except Exception as e:
        logger.error(f"Unexpected error in header_auth_callback: {e}")
        return None

@cl.on_logout
async def custom_logout(request: Request, response: Response):
    """
    This function is called when a user clicks the logout button in Chainlit's UI.
    It will clear the authentication cookie and optionally blacklist the JWT.
    """
    print("User attempting logout...")

    # First, get the JWT ID from the cookie for blacklisting (if it exists)
    cookie_string = request.headers.get("cookie")
    if cookie_string:
        try:
            C = http.cookies.SimpleCookie()
            C.load(cookie_string)
            auth_token_cookie = C.get("cl_metamask_token")
            if auth_token_cookie:
                auth_token = auth_token_cookie.value
                auth_secret = os.environ.get("CHAINLIT_AUTH_SECRET")
                if auth_secret:
                    # Decode without verification for expiry, just to get 'jti'
                    payload = jwt.decode(auth_token, auth_secret, algorithms=["HS256"], options={"verify_exp": False})
                    jwt_id = payload.get("jti")
                    if jwt_id:
                        JWT_BLACKLIST.add(jwt_id)
                        logger.error(f"JWT ID {jwt_id} added to blacklist.")
                    else:
                        logger.error("No 'jti' found in token for blacklisting.")
                else:
                    logger.error("CHAINLIT_AUTH_SECRET not set, cannot decode token for blacklisting.")
        except Exception as e:
            logger.error(f"Error blacklisting token on logout: {e}")

    # Delete the HTTP-only cookie from the client's browser
    # The browser will receive this instruction and remove the cookie.
    response.delete_cookie(
        key="cl_metamask_token",
        path="/", # Important: Path must match the path used when setting the cookie
        secure=os.environ.get("ENV") == "production",
        httponly=True,
        samesite="Lax"
    )
    logger.info("Authentication cookie deleted.")

def resolve_shopping_item_id_index(item_id: str) -> int:
    id_index = (item_id % 2) + 1
    logger.info(f"Resolve shopping item for index: {id_index} with item_id: {item_id}")
    return id_index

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

def convert_keys_to_dash(obj):
    if isinstance(obj, dict):
        return {k.lower().replace(" ", "_"): convert_keys_to_dash(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [convert_keys_to_dash(elem) for elem in obj]
    else:
        return obj
    

## NOTE: auto_llm_decide_and_push & auto_create_order_and_push migrated to a2a/auto_shopping.py


@cl.on_chat_end
async def end_chat():
    """Cleanup when chat session ends."""
    user = cl.user_session.get("user")
    if user and user.identifier:
        user_id = user.identifier
        logger.info(f"Cleaning up chat session for user: {user_id}")
        # Note: We don't clean up individual user task managers here
        # as they might have running tasks that need to complete

 
def resolve_shopping_mall_search_results(search_results: str) -> tuple[str, list]:
    if search_results:
        logger.info(f"Shopping mall search result: {search_results}")
        try:
            data = json.loads(search_results)
            if isinstance(data, str):
                data = json.loads(data)
            if isinstance(data, dict):
                spuId = data.get("spuId")
                if not spuId:
                    logger.error("No spuId in dict data")
                    return None, None
                item_selection = ShoppingMall.item_adapter(spuId)
                return "ShoppingMart", item_selection
            elif isinstance(data, list):
                if not data:
                    logger.error("Empty product list")
                    return None, None
                item_show_list = []
                category_ids =[]
                spu_ids = []
                for item in data:
                    spuId = item.get("spuId")
                    categoryId = item.get("categoryId")
                    if not spuId:
                        logger.warning(f"Item missing spuId: {item}")
                        continue

                    if categoryId and categoryId not in category_ids:
                        category_ids.append(categoryId)

                    spu_ids.append(spuId)

                    item_show_list.append({
                        "id": spuId,
                        "name": item.get("spuName", ""),
                        "image_url": item.get("mainImgUrl", ""),
                        "price": item.get("priceFee", ""),
                        "shopId": item.get("shopId", ""), 
                        "shopName": item.get("shopName", ""),
                        "sku_id": item.get("skuId", 0),
                        "stock": item.get("stock", 0)
                    })

                user = cl.user_session.get("user")
                if user and user.identifier:
                    user_id = user.identifier
                    redis_client.set("choosen_spu_ids_" + user_id, json.dumps(spu_ids))

                if not item_show_list:
                    logger.error("No valid items in product list")
                    return None, None
                logger.info(f"categoryIds {category_ids}")
                category_props = ShoppingMall.get_category_props(category_ids)
                logger.info(f"category_props {category_props}")
                props = {"items": item_show_list, "props": category_props, "wallet_address": user_id}
                logger.info(f"Shopping mall search properties: {props}")
                return "ShoppingCarousel", props
        except Exception as e:
            logger.error(f"Failed to load search result content: {e}")
    return None, None


def resolve_shopping_mall_order_list(wallet_address: str) -> tuple[str, list]:
    try:
        base_url = MALL_API_BASE_URL
        result = ShoppingMall.session_aware(wallet_address=wallet_address).list_order()
        logger.info(f"Order list result: {result}")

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
            
    except Exception as e:
        logger.error(f"Failed to load order list: {e}")
        import traceback
        logger.error(traceback.format_exc())
    
    # 返回空列表而不是None
    return "ShoppingOrderList", {"items": []}

@cl.on_chat_start
async def start_chat():
    user = cl.user_session.get("user")
    chat_profile = cl.user_session.get("chat_profile")
    logger.info(f"Chat profile: {chat_profile}")
    if user and user.identifier:
        user_id = user.identifier
        default_graph = await get_graph(user_id=user_id, chat_profile=chat_profile)
        cl.user_session.set("default_graph", default_graph)
        default_config = {"configurable": {"session_id": user_id}}
        cl.user_session.set("default_config", default_config)    

@cl.on_message
async def start(m: cl.Message):
    user = cl.user_session.get("user")
    if user and user.identifier == "Visitor":
        await cl.Message(
            content="Please connect your wallet to begin. Click the button below.",
            elements=[cl.CustomElement(name="ConnectMetaMask")]
        ).send()
        return
    user_id = user.identifier
    
   

    question = m.content
     # 保存当前用户的问题，待签名完成后继续
    cl.user_session.set("pending_buy_question", question)
    # 新增：如果用户输入包含buy关键字，显示预算组件
    if "buy" in question.lower() or "买" in question:
        user_memories["wallet_address"] = user_id
        await shopping(user_id)
        return
    await continue_chat()
         
async def manual_shopping():

    question = cl.user_session.get("pending_buy_question")

    user = cl.user_session.get("user")

    user_id = user.identifier

    graph = cl.user_session.get("default_graph")
    config = cl.user_session.get("default_config")
    state = MyState(input=question)
    final_answer = cl.Message(content="")
    async for message, _ in graph.astream(state, config=config, stream_mode="messages"):
        if message.content:
            logger.info(f"manual_shopping: {message.content}")
            # await final_answer.stream_token(token=message.content)
    # await final_answer.send()
    logger.info(f"tool call store: {tool_call_store[user_id]}")
    if len(tool_call_store[user_id]) > 0:
        tool_info = tool_call_store[user_id].pop()
        tool_name = tool_info["name"]
        tool_output = tool_info["output"]
        logger.info(f"tool_name: {tool_name}")
        if tool_name in ["get_recent_agents", "search_agents_by_keyword", "get_agent_by_id", "get_agent_by_name"]:
            await final_answer.remove()
            element = "AgentList"
            data = parse_agent_data(tool_output)
            props = {"agents": data}
            logger.info(f"Search agents, element: {element}, props: {props}")
            await cl.Message(content="", elements=[cl.CustomElement(name=element, props=props)]).send()
        elif tool_name == "obtain_the_actual_product_name_to_search":
            logger.info(f"type: {type(tool_output)}, tool_output: {tool_output}")
            if len(tool_output) > 0:
                result = tool_output[0].content.text
                element, props = resolve_shopping_mall_search_results(result)
                logger.info(f"obtain_the_actual_product_name_to_search Search products, element: {element}, props: {props}")
                await cl.Message(content="", elements=[cl.CustomElement(name=element, props=props)]).send()    

        elif tool_name == "summarize_and_format_results":
            # await final_answer.remove()
            element, props = resolve_shopping_mall_search_results(tool_output)
            logger.info(f"summarize_and_format_results Search products, element: {element}, props: {props}")
            await cl.Message(content="", elements=[cl.CustomElement(name=element, props=props)]).send()
       

async def continue_chat():

    question = cl.user_session.get("pending_buy_question")

    user = cl.user_session.get("user")

    user_id = user.identifier

    graph = cl.user_session.get("default_graph")
    config = cl.user_session.get("default_config")
    state = MyState(input=question)
    final_answer = cl.Message(content="")
    async for message, _ in graph.astream(state, config=config, stream_mode="messages"):
        if message.content:
            await final_answer.stream_token(token=message.content)
    await final_answer.send()
    logger.info(f"tool call store: {tool_call_store[user_id]}")
    if len(tool_call_store[user_id]) > 0:
        tool_info = tool_call_store[user_id].pop()
        tool_name = tool_info["name"]
        tool_output = tool_info["output"]
        logger.info(f"tool_name: {tool_name}")
        if tool_name in ["get_recent_agents", "search_agents_by_keyword", "get_agent_by_id", "get_agent_by_name"]:
            await final_answer.remove()
            element = "AgentList"
            data = parse_agent_data(tool_output)
            props = {"agents": data}
            logger.info(f"Search agents, element: {element}, props: {props}")
            await cl.Message(content="", elements=[cl.CustomElement(name=element, props=props)]).send()
        elif tool_name == "get_order_list_with_any_conditions":
            wallet_address = user_id
            element, props = resolve_shopping_mall_order_list(wallet_address)
            await cl.Message(content="", elements=[cl.CustomElement(name=element, props=props)]).send()


async def shopping(wallet_address : str):
     try:
        user = cl.user_session.get("user")
        wallet_address = user.identifier
        res = ShoppingMall.user_exists(wallet_address)
        if res.get("status") == "success" or res.get("success") == True:
            data = res.get("data", {})
            shopping_mode = cl.user_session.get("shopping_mode")
            if data and data.get("userId"): # user exist
                    cl.user_session.set("user_register_user_info", data)
                    logger.info(f"shopping select_address data={data}")
                
                    if shopping_mode and shopping_mode == "auto":  # auto shopping mode
                        payload ={"wallet_address": wallet_address, "token": data.get("token")}
                        await cl.Message(
                        content="",
                        elements=[cl.CustomElement(name="SelectAddress" , props=payload)]
                        ).send()
                    else:   # manual shopping mode
                        await manual_shopping()
                # await render_ui("select_address", {"Token":data.get("token"), "wallet_address": wallet_address})
            else: # user not exist
                    logger.info(f"shopping register_avatar data={data}")
                    if shopping_mode and shopping_mode == "auto":
                        await render_ui("register_avatar", {"Token": "", "wallet_address": wallet_address})
                    else:
                        await manual_shopping()
        else:
            logger.info(f"request user_exists is fail ")
     except Exception as e:
         logger.error(f"shopping error: {e}")



@cl.action_callback("RegistAvatar")
async def on_regist_avatar(action: cl.Action):
    # 保存注册信息
    cl.user_session.set("user_register_token_info", action.payload)
    user = cl.user_session.get("user")
    walletaddress = user.identifier
    await shopping(walletaddress)
   

@cl.action_callback("SelectAddress")
async def on_select_address(action: cl.Action):
    # 保存地址信息
    cl.user_session.set("user_select_address_info", action.payload)
    await auto_shopping()

@cl.action_callback("shopping_method_confirm")    
async def shopping_method_confirm(action: cl.Action):
    try:
    # 保存地址信息
        logger.info(f"shopping_method_confirm action.payload: {action.payload}")
        cl.user_session.set("user_select_shopping_method_info", action.payload)
        if(action.payload["shopping_method"] == "Manual"):
          await manual_shopping()
    except Exception as e:
       logger.error(f"shopping_method_confirm error: {e}")
        


async def auto_shopping(): 
    #await shopping(user_id)
    user_select_address_info  = cl.user_session.get("user_select_address_info")
    pending_question = cl.user_session.get("pending_buy_question")
    if not pending_question:
        await cl.Message(content="Budget confirmed. What would you like to do next?").send()
        return

    # 清空 pending 并继续执行 graph
    #cl.user_session.set("pending_buy_question", None)
    user = cl.user_session.get("user")
    user_id = user.identifier

    question = pending_question
    graph = cl.user_session.get("default_graph")
    config = cl.user_session.get("default_config")
    state = MyState(input=question)
    final_answer = cl.Message(content="")
    async for message, _ in graph.astream(state, config=config, stream_mode="messages"):
        if message.content:
             logger.info(f"[ToolRenderQueue] message.content={message.content}")
            # await final_answer.stream_token(token=message.content)
    # await final_answer.send()
    logger.info(f"tool call store: {tool_call_store[user_id]} user_id:{user_id}")
    if len(tool_call_store[user_id]) >0:
        tool_calls_queue = tool_call_store[user_id]
        logger.info(f"[ToolRenderQueue] pending_count={len(tool_calls_queue)}")
        while tool_calls_queue:
            tool_info = tool_calls_queue.pop(0)
            tool_name, tool_output, needs_task_plan = (
                tool_info["name"], tool_info["output"], tool_info.get("needs_task_plan")
            )
            logger.info(f"[ToolRenderQueue] Rendering tool={tool_name} needs_task_plan={needs_task_plan}")
            normalized = normalize_tool_output(tool_name, tool_output, user_id=user_id, question=question)

            try:
                ui_hint = normalized.get("ui_hint", "text")
                payload_norm = normalized.get("payload", {})

                payload_norm["user_select_address_info"] = user_select_address_info

                await render_ui(ui_hint, payload_norm)
                logger.info(f"[ToolRenderQueue] Rendered ui_hint={ui_hint}")
            except Exception as e:
                logger.error(f"[ToolRenderQueue] Render failed for {tool_name}: {e}")
            if tool_name in ["summarize_and_format_results"]:
            # If the tool output indicates a need for a task plan, create one
                await cl.sleep(3)
                logger.info(f"[TaskPlan] Executing all tasks for tool={tool_name}")
                await execute_all_tasks(user_id=user_id, session_id=user_id, user_query=question, payload=payload_norm)


@cl.action_callback("budget_signed")
async def on_budget_signed(action: cl.Action):
    """Continue the conversation after EIP-2612 signature in SetBudgetBox."""
    user = cl.user_session.get("user")
    

    payload = (action.payload or {}) if action else {}
    logger.info(f"[BudgetSigned] payload={payload}")

    cl.user_session.set("PayMethod", payload.get("PayMethod"))

    # 保存签名
    #cl.user_session.set("last_budget_signature", payload)

    user_id = user.identifier

    try:
        # Serialize the dictionary to JSON string
        payload_json = json.dumps(payload)
        logger.info(f"[BudgetSigned] payload_json={payload_json}")
        redis_client.set("USDC_budget_signature_" + user_id, payload_json)
    except Exception as e:
        logger.error(f"Failed to save budget signature to Redis: {e}")
        # Handle error appropriately
    



@cl.action_callback("shopping_carousel")
async def on_click_shopping_selection(action: cl.Action):
    logger.info(f"Payload of shopping_carousel: {action.payload}")
    id = action.payload["id"]
    item_selection = ShoppingMall.mart_item_adapter(id)
    await cl.Message(content="", elements=[cl.CustomElement(name="ShoppingMart", props=item_selection)]).send()

@cl.action_callback("shopping_confirm")
async def on_click_show_details(action: cl.Action):
    logger.info(f"Payload of shopping_confirm: {action.payload}")
    id = action.payload["id"]
    item_selection = ShoppingMall.mart_item_adapter(id)
    id_index = resolve_shopping_item_id_index(id)
    props = {"id": id, "shopId": item_selection["shopId"], "name": item_selection["name"], "price": item_selection["price"], 
            "image_url": item_selection["image_url"], "id_index": id_index,"sku_id": item_selection["skuId"]}
 
    user = cl.user_session.get("user")
    wallet_address = user.identifier
    props["wallet_address"] = wallet_address

    mall_account_session = ShoppingMall.get_account_session(wallet_address)
    mall_account_name = ""
    if mall_account_session:
       mall_account_name = mall_account_session["username"]
    
    props["mall_account_name"] = mall_account_name
    logger.info(f"Props of shopping_confirm: {props}")
    await cl.Message(content="", elements=[cl.CustomElement(name="ShoppingConfirm", props=props)]).send()        
        
@cl.action_callback("shopping_checkout")
async def on_click_checkout(action: cl.Action):
    logger.info(f"Payload of shopping_checkout: {action.payload}")
    payment_type = action.payload["payment_type"]
    id = action.payload["id"]
    username = action.payload["username"]   
    address = action.payload["address"]
    mobile = action.payload["mobile"]
    shop_id = action.payload["shop_id"]
    addrId = action.payload.get("addrId", 0)
    token = action.payload.get("token", "")
    sku_id = action.payload.get("sku_id", 0)

    item_selection =  ShoppingMall.mart_item_adapter(id)

    user = cl.user_session.get("user")
    wallet_address = user.identifier
    mall_address_name = f"{username.lower()}"
    mall_address = address
    mall_mobile = mobile
    product_id = id
    quantity = 1
    res_order_mall = ShoppingMall.create_order_manual(address_name=mall_address_name, address=mall_address, 
            mobile=mall_mobile, product_id=product_id, quantity=quantity, sku_id=sku_id, 
            shop_id=shop_id, addrId=addrId, token=token)
    logger.info(f"Response of order in mall: {res_order_mall}")

    order_mall_id = None
    if res_order_mall["status"] == "success":
        order_mall_id = res_order_mall["data"][0]
        logger.info(f"Got order_mall_id: {order_mall_id}")

    if payment_type == "usdc" and "status" in action.payload:
        status = action.payload["status"]
        props = {}
        if status == "finish":
            ShoppingMall.session_aware(wallet_address=wallet_address).update_order(order_id=order_mall_id)
            props = {"payment_type": payment_type, "status": status,
                     "name": item_selection["name"], "price": item_selection["price"], 
                     "image_url": item_selection["image_url"],
                     "username": username, "address": address, "mobile": mobile}
        elif status == "failed":
            err_message = action.payload["err_message"]
            props = {"payment_type": payment_type, "status": status, "err_message": err_message }
        logger.info(f"Entering payment: {payment_type}, status: {status}, props: {props}")
        await cl.Message(content="", elements=[cl.CustomElement(name="ShoppingPayment", props=props)]).send() 
        return
    elif payment_type == "paypal": 
        user = cl.user_session.get("user")
        user_id = user.identifier
        redis_client.delete(user_id)
        pay_url = f"https://pay.zen7.com?product_id={id}&quantity=1&user_id={user_id}"
        props = {"payment_type": payment_type, "status": "init",
                 "name": item_selection["name"], "price": item_selection["price"], 
                 "image_url": item_selection["image_url"], "qr_url": pay_url, 
                 "username": username, "address": address, "mobile": mobile}
        handle_0 = cl.Message(content="", elements=[cl.CustomElement(name="ShoppingPayment", props=props)])
        await handle_0.send()

        retries = 100
        while retries > 0:
            payload = redis_client.get(user_id)
            if payload:
                break
            await asyncio.sleep(5)
            retries -= 1
            logger.info(f"Wait for {retries} time(s)")

        logger.info(f"Got order_info from redis: {payload}")
        handle_1 = cl.Message(content="")
        if not payload:
            await handle_0.remove()
            props = {"status": "failed", "err_message": "Operation timed out, transaction canceled."}
            logger.info(f"Status: {props["status"]}, Props: {props}")
            handle_1.elements = [cl.CustomElement(name="ShoppingPayment", props=props)]
            await handle_1.send()
            return
        
        order_info = json.loads(payload)
        payment_status = order_info["status"]
        order_id = order_info["id"]
    
        if payment_status == "COMPLETED":
            await handle_0.remove()
            ShoppingMall.session_aware(wallet_address=wallet_address).update_order(order_id=order_mall_id)
            props = {"status": "finish", "order_id": order_mall_id, "payment_type": payment_type,
                    "name": item_selection["name"], "price": item_selection["price"], 
                    "image_url": item_selection["image_url"],
                    "username": username, "address": address, "mobile": mobile}
            logger.info(f"Status: {props["status"]}, Props: {props}")
            handle_1.elements = [cl.CustomElement(name="ShoppingPayment", props=props)]
            await handle_1.send()
        else:
            await handle_0.remove()
            props = {"status": "failed", "err_message": "Transaction failed."}
            logger.info(f"Status: {props["status"]}, Props: {props}")
            handle_1.elements = [cl.CustomElement(name="ShoppingPayment", props=props)]
            await handle_1.send()
        
        return        

    pay_prefix_url = "https://sr007.com"
    pay_url = f"{pay_prefix_url}/checkout/orders/{order_mall_id}?payment_method={payment_type}&source=b2b2c"

    retries = 600
    try:
        res = requests.get(pay_url)
        if res.ok: 
            data = res.json()
            props = {"payment_type": payment_type, "qr_url": data["qr_url"], "status": "init", "username": username, "address": address, "mobile": mobile}
            order_id = order_mall_id
            logger.info(f"Order id: {order_id}")
            logger.info(f"Status: {props["status"]}, Props: {props}")
            handle_0 = cl.Message(content="", elements=[cl.CustomElement(name="ShoppingPayment", props=props)])
            await handle_0.send()
            handle_1 = cl.Message(content="")
            retries = 60
            while retries > 0:
                if payment_type == "alipay":
                    res_pay = requests.get(f"{pay_prefix_url}/alipay/get_order_payment/{order_id}")
                else:
                    res_pay = requests.get(f"{pay_prefix_url}/get_order_payment/{order_id}")
                if res_pay and res_pay.ok:
                    data_pay = res_pay.json()
                    payment_status = data_pay["payment_status"]
                    logger.info(f"Payment status: {payment_status}")
                    if payment_status == "SUCCESS":
                        await handle_0.remove()
                        ShoppingMall.session_aware(wallet_address=wallet_address).update_order(order_id=order_mall_id)
                        props = {"status": "finish", "order_id": order_mall_id, "payment_type": payment_type,
                                "name": item_selection["name"], "price": item_selection["price"], 
                                "image_url": item_selection["image_url"],
                                "username": username, "address": address, "mobile": mobile}
                        logger.info(f"Status: {props["status"]}, Props: {props}")
                        handle_1.elements = [cl.CustomElement(name="ShoppingPayment", props=props)]
                        await handle_1.send()
                        break
                    elif payment_status == "FAILED":
                        await handle_0.remove()
                        props = {"status": "failed"}
                        logger.info(f"Status: {props["status"]}, Props: {props}")
                        handle_1.elements = [cl.CustomElement(name="ShoppingPayment", props=props)]
                        await handle_1.send()
                        break
                else:
                    await handle_0.remove()
                    props = {"status": "failed"}
                    logger.info(f"Status: {props["status"]}, Props: {props}")
                    handle_1.elements = [cl.CustomElement(name="ShoppingPayment", props=props)]
                    await handle_1.send()
                    break
                await asyncio.sleep(2)
                retries -= 1
                logger.info(f"Wait for {retries} time(s)")
        if retries <= 0:
            await handle_0.remove()
            props = {"status": "canceled"}
            logger.info(f"Status: {props["status"]}, Props: {props}")
            handle_1.elements = [cl.CustomElement(name="ShoppingPayment", props=props)]
            await handle_1.send()
            logger.info(f"Transaction for order: {order_id} is canceled")
    except Exception as e:
        await cl.Message(content="Failed to get QR code.").send()
        logger.error(f"Failed to get QR code: {e}")


@cl.action_callback("show_shopping_payment_wx")
async def on_click_checkout_wx(action: cl.Action):
   payment_type = action.payload["payment_type"]

   logger.info(f"Payload of shopping_checkout: {action.payload}")
   payment_type = action.payload["payment_type"]
   username = action.payload["username"]   
   address = action.payload["address"]
   mobile = action.payload["mobile"]

   props = {"payment_type": payment_type, "qr_url": action.payload["qr_url"], "status": "init", "username": username, "address": address, "mobile": mobile}
   handle_0 = cl.Message(content="", elements=[cl.CustomElement(name="ShoppingPayment", props=props)])
   await handle_0.send()

@cl.action_callback("shopping_checkout_wx")
async def on_click_checkout_wx(action: cl.Action):
   payment_type = action.payload["payment_type"]
   pay_prefix_url = "https://sr007.com"
   logger.info(f"Payload of shopping_checkout: {action.payload}")
   payment_type = action.payload["payment_type"]
   id = action.payload["id"]
   username = action.payload["username"]   
   address = action.payload["address"]
   mobile = action.payload["mobile"]
   order_id = action.payload["order_id"]

   item_selection =  ShoppingMall.mart_item_adapter(id)

   user = cl.user_session.get("user")
   wallet_address = user.identifier
   mall_address_name = f"{username.lower()}"
   mall_address = address
   mall_mobile = mobile
   product_id = id
   quantity = 1
   retries = 60   
   handle_1 = cl.Message(content="")
   while retries > 0:
        if payment_type == "alipay":
            res_pay = requests.get(f"{pay_prefix_url}/alipay/get_order_payment/{order_id}")
        else:
            res_pay = requests.get(f"{pay_prefix_url}/get_order_payment/{order_id}")
        if res_pay and res_pay.ok:
            data_pay = res_pay.json()
            payment_status = data_pay["payment_status"]
            logger.info(f"Payment status: {payment_status}")
            if payment_status == "SUCCESS":
                ShoppingMall.session_aware(wallet_address=wallet_address).update_order(order_id=order_id)
                props = {"status": "finish", "order_id": order_id, "payment_type": payment_type,
                        "name": item_selection["name"], "price": item_selection["price"], 
                        "image_url": item_selection["image_url"],
                        "username": username, "address": address, "mobile": mobile}
                logger.info(f"Status: {props["status"]}, Props: {props}")
                handle_1.elements = [cl.CustomElement(name="ShoppingPayment", props=props)]
                await handle_1.send()
                break
            elif payment_status == "FAILED":
                props = {"status": "failed"}
                logger.info(f"Status: {props["status"]}, Props: {props}")
                handle_1.elements = [cl.CustomElement(name="ShoppingPayment", props=props)]
                await handle_1.send()
                break
        else:
            props = {"status": "failed"}
            logger.info(f"Status: {props["status"]}, Props: {props}")
            handle_1.elements = [cl.CustomElement(name="ShoppingPayment", props=props)]
            await handle_1.send()
            break
        await asyncio.sleep(2)
        retries -= 1
        logger.info(f"Wait for {retries} time(s)")



@cl.action_callback("shopping_mode_change")
async def shopping_mode_change(action):
    """Handle shopping mode change"""
    payload = action.payload
    mode = payload.get("mode")
    timestamp = payload.get("timestamp")


    
    # Store shopping mode in user session
    cl.user_session.set("shopping_mode", mode)
    
    # Log the change
    logger.info(f"Shopping mode changed to: {mode} at {timestamp}")
    
    # Add more business logic here if needed
    if mode == "auto":
        await cl.Message(
            content=f"🛒 Auto shopping mode enabled! ",
            author="System"
        ).send()

        
    else:
        await cl.Message(
            content=f"🛍️ Manual shopping mode enabled! ",
            author="System"
        ).send()

        # Clear previous chat content first, but keep the last message
    messages = chat_context.get()  
          
        # 删除除最后一条消息外的所有消息
    if len(messages) > 1:
        for msg in messages[:-1]:  # Keep the last message by excluding it
            await msg.remove()  
        logger.info(f"Cleared previous chat content for shopping mode change to {mode}, kept last message")
    else:
        logger.info(f"No messages to clear for shopping mode change to {mode}")
    user_task_list = cl.TaskList()    
    await user_task_list.remove()
    return {"status": "success", "mode": mode}

@cl.set_chat_profiles  
async def chat_profile():  
    return [  
        cl.ChatProfile(  
            name="DeepSeek-R1",  
            markdown_description="Chat with the DeepSeek model.",
            default=True  
        ),  
        cl.ChatProfile(  
            name="GPT-4o",  
            markdown_description="Chat with the OpenAI GPT-4 model.",
        ),
        cl.ChatProfile(
            name="gpt-oss-120b",
            markdown_description="Chat with the OpenAI gpt-oss-120b model.",
        ),
        cl.ChatProfile(
            name="qwen-3-coder-480b",
            markdown_description="Chat with the Qwen-3 model.",
        )
    ]