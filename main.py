from log import logger

import chainlit as cl

from typing import Optional, Dict
import jwt
import os
import json

from fastapi import Request, Response

import http.cookies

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

import json
from openai import OpenAI

load_dotenv()

REDIS_HOST = os.environ.get("REDIS_HOST", "120.133.37.233")
REDIS_PORT = os.environ.get("REDIS_PORT", 6379)
REDIS_DB = os.environ.get("REDIS_DB", 0)

MALL_API_BASE_URL = os.environ.get("MALL_API_BASE_URL")

redis_client = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, db=REDIS_DB, decode_responses=True)

DECISION_MODEL_NAME = os.getenv("DECISION_MODEL_NAME", "gpt-4o-mini")
DECISION_MODEL_BASE_URL = os.getenv("DECISION_MODEL_BASE_URL")
DECISION_MODEL_API_KEY = os.getenv("DECISION_MODEL_API_KEY")
decision_client = None
if DECISION_MODEL_API_KEY:
    try:
        decision_client = OpenAI(api_key=DECISION_MODEL_API_KEY, base_url=DECISION_MODEL_BASE_URL)
    except Exception as e:
        logger.error(f"Failed to init decision model client: {e}")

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
    
def resolve_shopping_mall_search_results(search_results: str) -> tuple[str, list]:
    if search_results:
        logger.info(f"Shopping mall search result: {search_results}")
        try:
            data = json.loads(search_results)
            if isinstance(data, str):
                data = json.loads(data)
            if isinstance(data, dict):
                id = data["id"]
                item_selection = mart_item_adapter(id)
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

async def auto_llm_decide_and_push(user_id: str, user_query: str, products: list[dict[str, Any]]):
    """Run LLM decision asynchronously after list display and push chosen item."""
    try:
        if not products:
            return
        # If model not configured fallback heuristic
        if not decision_client:
            best = sorted(products, key=lambda p: (p.get("price", float("inf")), -p.get("repertory", 0)))[0]
            item_selection = mart_item_adapter(best["id"])
            await cl.Message(content=f"智能推荐结果（无模型，启发式）：{item_selection['name']}", elements=[cl.CustomElement(name="ShoppingMart", props=item_selection)]).send()
            # Auto create order after recommendation
            await auto_create_order_and_push(user_id=user_id, chosen=item_selection)
            return
        system_prompt = (
            "You are a shopping decision assistant. Given user_query and candidates, pick EXACTLY ONE best product or state clarification needed. "
            "Return STRICT JSON with keys: intent,constraints,candidates,analysis,chosen,confidence,need_clarification,clarification_question. "
            "chosen must be a full object from candidates." )
        payload = {"user_query": user_query, "candidates": products}
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": json.dumps(payload, ensure_ascii=False)}
        ]
        resp = decision_client.chat.completions.create(model=DECISION_MODEL_NAME, messages=messages, temperature=0.2)
        raw = resp.choices[0].message.content.strip()
        data = json.loads(raw)
        chosen = data.get("chosen")
        if isinstance(chosen, (int, str)):
            chosen = next((p for p in products if str(p.get("id")) == str(chosen)), None)
        if not chosen and isinstance(chosen, dict):
            # ensure has id
            if "id" not in chosen:
                chosen = None
        if not chosen:
            # fallback heuristic if no chosen and no clarification
            if not data.get("need_clarification"):
                chosen = sorted(products, key=lambda p: (p.get("price", float("inf")), -p.get("repertory", 0)))[0]
        if chosen:
            try:
                item_selection = mart_item_adapter(chosen["id"])
                await cl.Message(content=f"智能推荐结果：{item_selection['name']}", elements=[cl.CustomElement(name="ShoppingMart", props=item_selection)]).send()
                # Auto create order after successful recommendation
                await auto_create_order_and_push(user_id=user_id, chosen=item_selection)
            except Exception as e:
                logger.error(f"Failed to fetch chosen product details: {e}")
        elif data.get("need_clarification"):
            q = data.get("clarification_question") or "请提供更多偏好信息（如预算/颜色）。"
            await cl.Message(content=f"需要澄清：{q}").send()
    except Exception as e:
        logger.error(f"auto_llm_decide_and_push error: {e}")

async def auto_create_order_and_push(user_id: str, chosen: dict[str, Any]):
    """Create an order automatically for the chosen item and push order info to user."""
    try:
        product_id = chosen.get("id")
        if not product_id:
            return
        # Derive a deterministic username/password for auto session bootstrap
        base_wallet = user_id.lower()
        auto_username = f"{base_wallet[:10]}@auto.mall"  # shorten to avoid length issues
        auto_password = os.getenv("AUTO_ORDER_PASSWORD", "1234")
        session = ShoppingMall.session_aware(wallet_address=user_id, username=auto_username, password=auto_password)
        if not session:
            await cl.Message(content="自动下单失败：无法获取商城账户会话。" ).send()
            return
        # Use / create default address via create_order logic
        address_name = "auto_addr"
        address = os.getenv("AUTO_ORDER_ADDRESS", "Auto Generated Address")
        mobile = os.getenv("AUTO_ORDER_MOBILE", "13800000000")
        resp = session.create_order(address_name=address_name, address=address, mobile=mobile, product_id=product_id, quantity=1)
        if resp.get("status") == "success":
            order_number = resp["data"].get("order_number")
            price = chosen.get("price")
            name = chosen.get("name") or chosen.get("title")
            await cl.Message(content=f"已自动为您下单：\n订单号: {order_number}\n商品: {name}\n价格: {price}\n地址: {address}\n手机号: {mobile}\n(请在订单列表中查看并完成支付)").send()
        else:
            msg = resp.get("msg", "未知错误")
            await cl.Message(content=f"自动下单失败：{msg}").send()
    except Exception as e:
        logger.error(f"auto_create_order_and_push error: {e}")
        await cl.Message(content="自动下单过程中出现错误。" ).send()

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
                logger.info(f"Search products, element: {element}, props: {props}")
                await cl.Message(content="", elements=[cl.CustomElement(name=element, props=props)]).send()    

        elif tool_name == "shopping_decision_results":
            # Stage 1: show list; Stage 2: auto invoke LLM decision (no extra user input)
            try:
                data = json.loads(tool_output)
                if isinstance(data, list):
                    element, props = resolve_shopping_mall_search_results(tool_output)
                    if element and props:
                        await cl.Message(content="", elements=[cl.CustomElement(name=element, props=props)]).send()
                    user_query = question  # current input as intent context
                    asyncio.create_task(auto_llm_decide_and_push(user_id=user_id, user_query=user_query, products=data))
                else:
                    element, props = resolve_shopping_mall_search_results(tool_output)
                    if element and props:
                        await cl.Message(content="", elements=[cl.CustomElement(name=element, props=props)]).send()
            except Exception as e:
                logger.error(f"Failed staged decision handling: {e}")
                element, props = resolve_shopping_mall_search_results(tool_output)
                if element and props:
                    await cl.Message(content="", elements=[cl.CustomElement(name=element, props=props)]).send()
            
        elif tool_name == "get_order_list":
            wallet_address = user_id
            element, props = resolve_shopping_mall_order_list(wallet_address)
            await cl.Message(content="", elements=[cl.CustomElement(name=element, props=props)]).send()
            

def mart_item_adapter(id: str) -> dict[str, Any]:
    base_url = MALL_API_BASE_URL
    request_url = f"{base_url}/app/index/thing/detail?id={id}"
    res = requests.get(request_url)
    logger.info(f"requested url: {request_url} with status: {res.status_code}")
    if res.ok:
        content = res.content.decode("utf-8")
        data = json.loads(content)
        item_info = {"id": id}
        payload = data["data"]
        item_info["brand"] = payload["brand"]
        item_info["name"] = payload["title"]
        item_info["description"] = payload["description"]
        item_info["type"] = payload["brand"]
        item_info["price"] = payload["price"]
        item_info["shop"] = "Mall"
        item_info["thumbnail"] = os.path.basename(payload["cover"])
        item_info["image_url"] = urljoin(base_url, payload["cover"])
        item_attr_list = payload["product_attributes"]
        specs = {}
        for item_attr in item_attr_list:
            key = item_attr["code"]
            val = item_attr["value"]
            specs[key] = val
        item_info["specs"] = specs
        logger.info(f"item_info in mart_adapter: {item_info}")
        return item_info
    else:
        raise RuntimeError(f"Failed to request api: {request_url} with status code: {res.status_code}")

@cl.action_callback("shopping_carousel")
async def on_click_shopping_selection(action: cl.Action):
    logger.info(f"Payload of shopping_carousel: {action.payload}")
    id = action.payload["id"]
    item_selection = mart_item_adapter(id)
    await cl.Message(content="", elements=[cl.CustomElement(name="ShoppingMart", props=item_selection)]).send()

@cl.action_callback("shopping_confirm")
async def on_click_show_details(action: cl.Action):
    logger.info(f"Payload of shopping_confirm: {action.payload}")
    id = action.payload["id"]
    item_selection = mart_item_adapter(id)
    id_index = resolve_shopping_item_id_index(id)
    props = {"id": id, "name": item_selection["name"], "price": item_selection["price"], 
            "image_url": item_selection["image_url"], "id_index": id_index}
 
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

    item_selection = mart_item_adapter(id)

    user = cl.user_session.get("user")
    wallet_address = user.identifier
    mall_address_name = f"{username.lower()}"
    mall_address = address
    mall_mobile = mobile
    product_id = id
    quantity = 1
    res_order_mall = ShoppingMall.session_aware(wallet_address=wallet_address
        ).create_order(address_name=mall_address_name, address=mall_address, 
            mobile=mall_mobile, product_id=product_id, quantity=quantity)
    logger.info(f"Response of order in mall: {res_order_mall}")

    order_mall_id = None
    if res_order_mall["status"] == "success":
        order_mall_id = res_order_mall["data"]["order_number"]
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
    pay_url = f"{pay_prefix_url}/checkout/orders/{order_mall_id}?payment_method={payment_type}"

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