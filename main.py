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

import json

# ────────────────── 本地“数据库” ──────────────────
ITEMS_DB: dict[str, dict] = {
    # 每条记录至少包含 id/brand/name/price/thumbnail_url/specs
    "ip14-256": {
        "id": "ip14-256",
        "brand": "iphone 14 256",
        "name": "iPhone 14 256GB",
        "description": "Apple iPhone 14, 256GB, Purple - Unlocked",
        "type": "mobile phone",
        "price": 599,
        "shop": "Yaqing",
        "thumbnail": "iphone14.jpg",
        "image_url": f"https://api.zen7.com/static/iphone14.jpg",
        "specs": {
            "os": "iOS 17",
            "screen": "5.1″ OLED",
            "memory": "4 GB",
            "storage": "256 GB",
            "weight": "158 g",
        }
    },
    "ip15-128": {
        "id": "ip15-128",
        "brand": "iphone 15 128",
        "name": "iPhone 15 128GB",
        "description": "Apple iPhone 15, 128GB, Blue - AT&T",
        "type": "mobile phone",
        "price": 699,
        "shop": "Yaqing",
        "thumbnail": "iphone15.jpg",
        "image_url": f"https://api.zen7.com/static/iphone15.jpg",
        "specs": {
            "os": "iOS 17",
            "screen": "5.1″ OLED",
            "memory": "6 GB",
            "storage": "128 GB",
            "weight": "158 g",
        }
    },
    "ip16-pro-256": {
        "id": "ip16-pro-256",
        "brand": "iphone 16 pro 256",
        "name": "iPhone 16 Pro 256 GB",
        "description": "Apple iPhone 16 Pro, 256GB, Black - T Mobile",
        "type": "mobile phone",
        "price": 999,
        "shop": "Yaqing",
        "thumbnail": "iphone16pro.jpg",
        "image_url": f"https://api.zen7.com/static/iphone16pro.jpg",
        "specs": {
            "os": "iOS 18",
            "screen": "6.1″ OLED",
            "memory": "6 GB",
            "storage": "256 GB",
            "weight": "206 g",
        }
    }
}


load_dotenv()

REDIS_HOST = os.environ.get("REDIS_HOST", "120.133.37.233")
REDIS_PORT = os.environ.get("REDIS_PORT", 6379)
REDIS_DB = os.environ.get("REDIS_DB", 0)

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

def resolve_shopping_props(hint: str) -> tuple[str, dict[str, str]]:
    if hint.find("|") == -1:
        logger.error("None of split symbol found, skip...")
        return None, None
    command, identifier = hint.split("|")
    if identifier in ["NONE"]:
        logger.error("Failed to find item from shop")
        return None, None
    
    if command == "S_ITEM":
        item_show_list = []
        id_list = identifier.split(",")
        for id in id_list:
            item_show = ITEMS_DB[id]
            item_show.update(ITEMS_DB[id]["specs"])
            item_show_list.append(item_show)
        element = "ShoppingMart"
        if len(item_show_list) > 1:
            element = "ShoppingCarousel"
        logger.info(f"Resolved command: {command}, identifier: {identifier}, item show id_list: {id_list} by custom element: {element}")
        return element,  {"items": item_show_list}
    return None, None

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
        if tool_name == "search_items":
            element, p_data = resolve_shopping_props(tool_output)
            if "items" in p_data and len(p_data["items"]) == 1:
                props = p_data["items"][0]
            await cl.Message(content="", elements=[cl.CustomElement(name=element, props=props)]).send()
        elif tool_name in ["get_recent_agents", "search_agents_by_keyword", "get_agent_by_id", "get_agent_by_name"]:
            await final_answer.remove()
            element = "AgentList"
            data = parse_agent_data(tool_output)
            props = {"agents": data}
            logger.info(f"Search agents, element: {element}, props: {props}")
            await cl.Message(content="", elements=[cl.CustomElement(name=element, props=props)]).send()
        elif tool_name == "summarize_and_format_results":
            # await final_answer.remove()
            element, props = resolve_shopping_mall_search_results(tool_output)
            logger.info(f"Search products, element: {element}, props: {props}")
            await cl.Message(content="", elements=[cl.CustomElement(name=element, props=props)]).send()

def mart_item_adapter(id: str) -> dict[str, Any]:
    base_url = "http://api.shop.sr007.com"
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

    id_index = resolve_shopping_item_id_index(id)
    pay_prefix_url = "https://sr007.com"
    pay_url = f"{pay_prefix_url}/checkout/item{id_index}?payment_method={payment_type}"

    try:
        res = requests.get(pay_url)
        if res.ok: 
            data = res.json()
            props = {"payment_type": payment_type, "qr_url": data["qr_url"], "status": "init", "username": username, "address": address, "mobile": mobile}
            order_id = data["order_id"]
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
        )  
    ]