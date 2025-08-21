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
from a2a.ui_adapter import normalize_tool_output, render_ui
from a2a.task_manager import get_task_manager, TaskContext, TASK_PLANNING_TRIGGERS

import json
from openai import OpenAI

load_dotenv()

REDIS_HOST = os.environ.get("REDIS_HOST", "120.133.37.233")
REDIS_PORT = os.environ.get("REDIS_PORT", 6379)
REDIS_DB = os.environ.get("REDIS_DB", 0)

MALL_API_BASE_URL = os.environ.get("MALL_API_BASE_URL")

redis_client = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, db=REDIS_DB, decode_responses=True)

DECISION_MODEL_NAME = os.getenv("MODEL_NAME")
DECISION_MODEL_BASE_URL = os.getenv("MODEL_BASE_URL")
DECISION_MODEL_API_KEY = os.getenv("MODEL_API_KEY")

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

def convert_keys_to_dash(obj):
    if isinstance(obj, dict):
        return {k.lower().replace(" ", "_"): convert_keys_to_dash(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [convert_keys_to_dash(elem) for elem in obj]
    else:
        return obj
    

async def auto_llm_decide_and_push(user_id: str, user_query: str, products: list[dict[str, Any]]):
    """推荐一个产品，但不自动下单，返回自然语言摘要+操作按钮（内部仍保存决策数据）。"""
    try:
        # 兼容输入为 {"items": [...]} 的情况
        if isinstance(products, dict) and "items" in products:
            products = products.get("items") or []
        if not products:
            return
        chosen = None
        explanation = None
        # 限制候选数量（避免超长输入），按价格+库存排序，截断前 30 个
        if len(products) > 30:
            products = sorted(products, key=lambda p: (p.get("price", float("inf")), -p.get("repertory", 0)))[:30]
        # 无模型：启发式选择
        if not decision_client:
            chosen = sorted(products, key=lambda p: (p.get("price", float("inf")), -p.get("repertory", 0)))[0]
            explanation = "(无模型，启发式：更低价格+更高库存)"
        else:
            system_prompt = """You are a shopping decision assistant.
Goal: ALWAYS select EXACTLY ONE best product from the provided candidates (NO clarification requests; you must decide with available info).

OUTPUT = TWO PARTS in ONE assistant message:
PART 1 (Human Friendly – Chinese if user query is Chinese, else match language):
- 2-5 sentences: user's intent, inferred key constraints (brand/price/features), trade-offs, and why the chosen item wins. If info is missing, state assumptions explicitly (do NOT refuse; still choose).

PART 2 (Machine Readable Line):
- ONE line starting with [[DECISION]] then a JSON object parsable by json.loads.
- JSON keys (fixed): chosen_id, need_clarification, clarification_question, confidence, analysis.
- Rules:
    * chosen_id: integer ID of the selected product (MUST be from candidates; never null).
    * need_clarification: ALWAYS false.
    * clarification_question: ALWAYS null.
    * confidence: float 0~1 (lower if many assumptions).
    * analysis: concise (<=240 chars) distilled reasoning (English allowed) summarizing core selection logic.

SELECTION HEURISTICS (apply in order):
1. Semantic relevance to query intent / constraints.
2. Price within implied budget (if any); lower price favored when quality/features comparable.
3. If prices within 5%: prefer higher repertory (inventory) > closer feature match granularity > lower price.
4. If critical attributes unknown (size/color/etc.), assume the most generic or widely compatible option among candidates.
5. Never fabricate IDs or attributes.
6. Do NOT output full product JSON in Part 2.
7. Output NOTHING after the JSON line.

FORMAT EXAMPLE:
用户想要一条高腰微喇牛仔裤并倾向预算 <=120 元。比较后 147 号在价格、库存与版型匹配度最佳，假设默认尺码通用。
[[DECISION]] {"chosen_id":147,"need_clarification":false,"clarification_question":null,"confidence":0.86,"analysis":"147: flare style, under budget, good stock"}

STRICT: Exactly one [[DECISION]] line; never request clarification; never wrap output in markdown fences.
"""
            payload = {"user_query": user_query, "candidates": products}
            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": json.dumps(payload, ensure_ascii=False)}
            ]
            # 流式获取模型输出：严格隐藏 [[DECISION]] 行（包括其前可能已输出的部分前缀），仅展示自然语言说明
            raw = ""  # 全量输出（含 marker 与 JSON）
            natural_msg = cl.Message(content="")
            marker = "[[DECISION]]"
            marker_len = len(marker)
            marker_progress = 0  # 已匹配的 marker 前缀长度
            marker_found = False
            show_debug = os.getenv("SHOW_DECISION_MARKER") == "1"  # 调试开关，可显式展示完整输出
            try:
                stream = decision_client.chat.completions.create(
                    model=DECISION_MODEL_NAME,
                    messages=messages,
                    temperature=0.15,
                    stream=True
                )
                out_buffer = []  # 已确认可展示的字符缓冲
                for chunk in stream:
                    try:
                        delta = chunk.choices[0].delta
                        piece = getattr(delta, 'content', None)
                        if not piece:
                            continue
                        raw += piece
                        if marker_found:
                            # marker 已识别，后续全部隐藏（除非 debug 模式）
                            continue
                        for ch in piece:
                            if marker_found:
                                break
                            if ch == marker[marker_progress]:
                                # 仍在匹配 marker 前缀
                                marker_progress += 1
                                if marker_progress == marker_len:
                                    marker_found = True
                                    # 丢弃此前未发送的 marker 前缀，清理尾部可能悬挂的前缀不需要处理，因为我们未发送它们
                                    break
                                # 先暂不输出该字符（保留在潜在 marker 匹配区）
                                continue
                            else:
                                # 前缀匹配被打断：需要把之前累积的前缀字符全部输出
                                if marker_progress > 0:
                                    out_buffer.append(marker[:marker_progress])
                                marker_progress = 0
                                # 当前字符可能又是 marker 的起始
                                if ch == marker[0]:
                                    marker_progress = 1
                                    continue  # 同理先不输出
                                # 普通字符，直接缓存
                                out_buffer.append(ch)
                        # flush 缓冲（避免每字符 await）
                        if out_buffer and not marker_found:
                            segment = ''.join(out_buffer)
                            await natural_msg.stream_token(segment)
                            out_buffer.clear()
                        if len(raw) > 25000:
                            break
                    except Exception as ie:
                        logger.error(f"Decision streaming chunk error: {ie}")
                # 结束流：若还存在未完成的前缀（部分匹配但未形成完整 marker），应输出它
                if not marker_found and marker_progress > 0:
                    await natural_msg.stream_token(marker[:marker_progress])
                await natural_msg.send()
                if show_debug and marker_found:
                    await cl.Message(content=f"[DEBUG] RAW DECISION:\n{raw}").send()
            except Exception as se:
                logger.error(f"Decision streaming failed, fallback to non-stream: {se}")
                try:
                    resp = decision_client.chat.completions.create(model=DECISION_MODEL_NAME, messages=messages, temperature=0.15)
                    raw = resp.choices[0].message.content or ""
                    idx = raw.find(marker)
                    if idx != -1 and not show_debug:
                        await cl.Message(content=raw[:idx]).send()
                    else:
                        await cl.Message(content=raw).send()
                except Exception as e2:
                    logger.error(f"Decision non-stream fallback failed: {e2}")
                    raw = ""
            # 解析 [[DECISION]] JSON
            decision_json = {}
            try:
                m_idx = raw.find(marker)
                if m_idx != -1:
                    after = raw[m_idx + len(marker):].lstrip()
                    # 提取首个完整 JSON 对象
                    if after.startswith('{'):
                        brace = 0
                        collected = []
                        for ch in after:
                            collected.append(ch)
                            if ch == '{':
                                brace += 1
                            elif ch == '}':
                                brace -= 1
                                if brace == 0:
                                    break
                        json_str = ''.join(collected)
                        decision_json = json.loads(json_str)
            except Exception as pe:
                logger.error(f"Decision marker JSON parse error: {pe}; segment={raw[m_idx:m_idx+400] if 'm_idx' in locals() and m_idx!=-1 else ''}")
            # 依据 decision_json 设置 chosen / explanation
            explanation = decision_json.get("analysis")
            chosen_id = decision_json.get("chosen_id")
            # clarification fields ignored (prompt enforces always choosing)
            chosen = None
            if isinstance(chosen_id, (int, str)):
                chosen = next((p for p in products if str(p.get("id")) == str(chosen_id)), None)
            # 不允许澄清：若未找到匹配 ID 或模型输出异常则回退启发式
            if not chosen:
                # 回退启发式
                chosen = sorted(products, key=lambda p: (p.get("price", float("inf")), -p.get("repertory", 0)))[0]
                explanation = (explanation or "") + " (模型无有效结构/缺失 ID，回退启发式)"
        if chosen:
            try:
                item_selection = ShoppingMall.mart_item_adapter(chosen["id"])
                product_json = {
                    "id": item_selection.get("id"),
                    "name": item_selection.get("name"),
                    "price": item_selection.get("price"),
                    "image_url": item_selection.get("image_url"),
                    "brand": item_selection.get("brand"),
                    "specs": item_selection.get("specs"),
                    "description": item_selection.get("description"),
                }
                # 保存决策到会话，便于后续程序确认
                cl.user_session.set("last_decision", {
                    "chosen_id": product_json["id"],
                    "analysis": explanation,
                    "raw": decision_json if 'decision_json' in locals() else None
                })
                # 已经展示过自然语言部分，这里只补充操作提示
                await cl.Message(content="点击下方按钮查看详情并确认是否下单（不会自动下单）").send()
                # 添加操作按钮（复用 shopping_confirm 回调）
                await cl.Message(
                    content="请选择下一步:",
                    actions=[
                        cl.Action(name="shopping_confirm", label="查看详情 / 去下单", value=str(product_json["id"]), payload={"id": product_json["id"]})
                    ]
                ).send()
            except Exception as e:
                logger.error(f"Decision product build error: {e}")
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
            # 先生成完整文本，再按行流式输出
            _full_text = (
                "已自动为您下单：\n"
                f"订单号: {order_number}\n"
                f"商品: {name}\n"
                f"价格: {price}\n"
                f"地址: {address}\n"
                f"手机号: {mobile}\n"
                "(请在订单列表中查看并完成支付)"
            )
            _msg = cl.Message(content="")
            for _line in _full_text.split('\n'):
                await _msg.stream_token(_line + '\n')
            await _msg.send()
        else:
            msg = resp.get("msg", "未知错误")
            await cl.Message(content=f"自动下单失败：{msg}").send()
    except Exception as e:
        logger.error(f"auto_create_order_and_push error: {e}")
        await cl.Message(content="自动下单过程中出现错误。" ).send()


@cl.on_chat_end
async def end_chat():
    """Cleanup when chat session ends."""
    user = cl.user_session.get("user")
    if user and user.identifier:
        user_id = user.identifier
        logger.info(f"Cleaning up chat session for user: {user_id}")
        # Note: We don't clean up individual user task managers here
        # as they might have running tasks that need to complete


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
        pending = tool_call_store[user_id]
        plans: list[tuple[str, Any]] = []
        logger.info(f"[ToolRenderQueue] pending_count={len(pending)}")
        while pending:
            tool_info = pending.pop(0)
            tool_name = tool_info["name"]
            tool_output = tool_info["output"]
            needs_task_plan = tool_info.get("needs_task_plan")
            logger.info(f"[ToolRenderQueue] Rendering tool={tool_name} needs_task_plan={needs_task_plan}")
            normalized = normalize_tool_output(tool_name, tool_output, user_id=user_id, question=question)
            try:
                await render_ui(normalized)
                logger.info(f"[ToolRenderQueue] Rendered ui_hint={normalized.get('ui_hint')}")
            except Exception as e:
                logger.error(f"[ToolRenderQueue] Render failed for {tool_name}: {e}")
            if needs_task_plan and tool_name in TASK_PLANNING_TRIGGERS:
                plans.append((tool_name, tool_output))
        # After all UI components rendered, start task plans
        for tool_name, tool_output in plans:
            try:
                logger.info(f"[TaskPlan] Creating after render for tool={tool_name}")
                task_context = TaskContext(
                    user_id=user_id,
                    session_id=user_id,
                    user_query=question,
                    current_state={"tool_output": tool_output}
                )
                task_manager = get_task_manager(user_id)
                plan = await task_manager.handle_mcp_tool_result(tool_name, tool_output, task_context)
                if plan:
                    logger.info(f"[TaskPlan] Started plan_id={plan.plan_id} for tool={tool_name}")
            except Exception as e:
                logger.error(f"[TaskPlan] Failed to create for tool={tool_name}: {e}")
            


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

    item_selection =  ShoppingMall.mart_item_adapter(id)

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