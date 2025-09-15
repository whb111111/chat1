"""Auto shopping utilities: decision + auto order creation.

Migrated from main.py to decouple business logic from UI bootstrap.
"""

from __future__ import annotations

from typing import Any
import os
import json
import requests
from urllib.parse import urljoin
import re

from langchain_openai import ChatOpenAI

from log import logger
import chainlit as cl  # type: ignore
from shopping_mall import ShoppingMall  # type: ignore
import redis

import asyncio
import httpx

DECISION_MODEL_NAME = os.getenv("MODEL_NAME")
DECISION_MODEL_BASE_URL = os.getenv("MODEL_BASE_URL")
DECISION_MODEL_API_KEY = os.getenv("MODEL_API_KEY")

REDIS_HOST = os.environ.get("REDIS_HOST", "120.133.37.233")
REDIS_PORT = os.environ.get("REDIS_PORT", 6379)
REDIS_DB = os.environ.get("REDIS_DB", 0)

redis_client = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, db=REDIS_DB, decode_responses=True)

decision_client = None
if DECISION_MODEL_API_KEY:
    try:
        decision_client = ChatOpenAI(model=DECISION_MODEL_NAME, api_key=DECISION_MODEL_API_KEY, base_url=DECISION_MODEL_BASE_URL)
    except Exception as e:
        logger.error(f"Failed to init decision model client: {e}")

marker = "[[DECISION]]"

def find_decision(content: str) -> str:
    for line in content.splitlines():
        if line and line.startswith(marker):
            return line[len(marker):]
    return None

async def auto_llm_decide_and_push(user_id: str, user_query: str, products: dict[str, Any]):
	"""Recommend a product without automatic ordering; returns natural language summary + action button.

	Stores decision in Chainlit user_session under key 'last_decision'.
	"""
	try:
		# Support wrapper form {"items": [...]} if provided
		logger.info(f"** auto_llm_decide_and_push for products: {products}")
		if isinstance(products, dict) and "items" in products:
			products = products.get("items") or []
		if not products:
			return
		chosen = None
		explanation = None
		# Limit candidate count (avoid oversized prompt): keep first 30 after sorting
		if len(products) > 30:
			products = sorted(products, key=lambda p: (p.get("priceFee", float("inf")), -p.get("stock", 0)))[:30]
		# Heuristic if no model client
		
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
User wants high‑waist flare jeans with budget <=120. Item 147 offers best style match, price and inventory (assume standard size fits).
[[DECISION]] {"chosen_id":147,"need_clarification":false,"clarification_question":null,"confidence":0.86,"analysis":"147: flare style, under budget, good stock"}

STRICT: Exactly one [[DECISION]] line; never request clarification; never wrap output in markdown fences.
"""
		question = user_query
		logger.info(f"** Got question: {question} from user_query.")
		payload = {"user_query": question, "candidates": products}
		messages = [
			{"role": "system", "content": system_prompt},
			{"role": "user", "content": json.dumps(payload, ensure_ascii=False)}
		]
		raw_output = ""
		for chunk in decision_client.stream(messages):
			raw_output += chunk.content
		
		item_selection = products[0]
		explanation = "(Model output invalid/missing id -> heuristic)"
		decision = find_decision(raw_output)
		natural_msg = re.sub(r"\[\[\DECISION\]\].*", "", raw_output, flags=re.DOTALL)
		# await render_ui(ui_hint="text", payload={"content": natural_msg})
		await cl.Message(content=natural_msg).send()
		
		decision_json = {}
		
		decision_json = json.loads(decision)
		explanation = decision_json.get("analysis") if decision_json else None
		chosen_id = decision_json.get("chosen_id") if decision_json else None
		if isinstance(chosen_id, (int, str)):
			chosen = next((p for p in products if str(p.get("spuId")) == str(chosen_id)), None)
		if not chosen:
			chosen = sorted(products, key=lambda p: (p.get("priceFee", float("inf")), -p.get("stock", 0)))[0]
			explanation = explanation
		if chosen:
			try:
				logger.info(f"mart_item_adapter chosen_id : {chosen["spuId"]};")
				spu_id = chosen["spuId"]
				item_selection = ShoppingMall.mart_item_adapter(str(spu_id))
				# ShoppingMall.mart_item_adapter returns a dict shaped for the ShoppingProduct component
				# (keys: id, name, brand, price, image_url, shop, specs, description ...), so we can reuse it
				payload = item_selection
				chosen["name"] = item_selection.get("name", 0)
				chosen["price"] = item_selection.get("price", 0)
				chosen["image_url"] = item_selection.get("image_url", "")
				chosen["sku_id"] = item_selection.get("skuId", 0)
				chosen["shop_id"] = item_selection.get("shopId", 0)
				cl.user_session.set("last_decision", {
					"chosen_id": item_selection.get("id"),
					"analysis": explanation,
					"raw": decision_json if 'decision_json' in locals() else None
				})
				# Render the ShoppingProduct custom element using item_selection directly
				await cl.Message(content="", elements=[cl.CustomElement(name="ShoppingProduct", props=payload)]).send()
				return chosen
			except Exception as e:
				logger.error(f"Decision product build error: {e}")
	except Exception as e:
		logger.error(f"auto_llm_decide_and_push error: {e}")
	return None

#show paysuccess page
async def render_orderinfo_ui(order: dict[str, Any], product: dict[str, Any]): 
	try:
		props = {"order_confirm_info": {
					 "Order": order.get("order_id") or "",
					 "Product": product.get("name") or "",
					 "Price": product.get("price") or "",
					 "ImageUrl":product.get("image_url") or "",
					 "consignee": order.get("username") or "",
					 "addr":order.get("address") or "",
					 "pay_method": cl.user_session.get("PayMethod") or "",
					 "Mobile": order.get("mobile") or "",
					}
			}

		await cl.Message(content="", elements=[cl.CustomElement(name="OrderShow", props=props)]).send()
	except Exception as e:
		  logger.error(f"render_paysuccess_ui error: {e}")

#show paysuccess page
async def render_payresult_ui(status: str, order: dict[str, Any], product: dict[str, Any]):
	try:
		props = {
			"status": status,
			"payment_type": cl.user_session.get("PayMethod", ""),	
			"order_id": order.get("order_id") or "",
			"consignee": order.get("username") or "",
			"mobile": order.get("mobile") or "",
            "addr":order.get("address") or "",
			"image_url": product.get("image_url") or "",
			"name": product.get("name") or "",
			"price": product.get("price") or ""
		}
		await cl.Message(content="", elements=[cl.CustomElement(name="ShoppingPayment", props=props)]).send()
	except Exception as e:
		  logger.error(f"render_paysuccess_ui error: {e}")


# update order pay status 
async def update_order_status(user_id: str, order_id: str):
	try:
		logger.info(f"update_order_status order_id: {order_id}")
		# 创建 ShoppingMall 实例
		session = ShoppingMall.session_aware(wallet_address=user_id, username=None, password=None)
		res = session.update_order(order_id=order_id)
		logger.info(f"update_order_status res: {res}")
	except Exception as e:
	  logger.error(f"update_order_status error: {e}")


async def auto_create_order_and_push(user_id: str, chosen: dict[str, Any], chosen_address: dict[str, Any] ):
	"""Create an order automatically for the chosen item and push order info to user."""
	try:
		product_id = chosen.get("spuId")
		if not product_id:
			return
		base_wallet = user_id.lower()
		session = ShoppingMall.session_aware(wallet_address=user_id, username=None, password=None)
		if not session:
			await cl.Message(content="Auto order failed: cannot obtain mall session." ).send()
			return

		resp = session.create_order(chosen_product=chosen, chosen_address=chosen_address, token=session.token)
		if resp.get("status") == "success":
			order_number = resp["data"][0]
			price = chosen.get("price")
			name = chosen.get("name") or chosen.get("title")

			chosen_address['order_id'] = order_number

			await render_orderinfo_ui(chosen_address, chosen )
			
			# Auto-call execute-permit backend to create payment and render payment UI
			#await auto_payment(user_id,  chosen, chosen_address)

			try:
				 # 清空 pending 并继续执行 graph
				logger.info(f"set user_session [pending_buy_question] is None")
				# cl.user_session.set("pending_buy_question", None)
			except Exception as e:
				logger.error(f"auto_create_order_and_push error: {e}")
			return order_number	
		else:
			msg = resp.get("msg", "Unknown error")
			await cl.Message(content=f"Auto order failed: {msg}").send()

					
	except Exception as e:
		logger.error(f"auto_create_order_and_push error: {e}")
		await cl.Message(content="An error occurred during automatic order creation.").send()
		await cl.Message(content="Error occurred during auto order process.").send()



async def auto_payment(user_id: str, order_id: str, chosen: dict[str, Any], chosen_address: dict[str, Any]):
    try:
        logger.info(f"[AutoShoppingPayment] user_id={user_id}")
        pay_method = cl.user_session.get("PayMethod")
        if pay_method and pay_method != "usdc":
            await cl.sleep(3)
            return True

        payment_base = os.getenv("PAYMENT_API_BASE_URL")
        permit_payload_str = redis_client.get("USDC_budget_signature_" + user_id)
        permit_payload = json.loads(permit_payload_str) if permit_payload_str else {}
        
        logger.info(f"[AutoShoppingPayment] PAYMENT_API_BASE_URL={payment_base}")
        logger.info(f"[AutoShoppingPayment] permit_payload_keys={list(permit_payload.keys())}")
        logger.info(f"[AutoShoppingPayment] Full signature string: {permit_payload.get('signature', '')}")

        
        if payment_base and permit_payload.get("signature"):
            # Directly use r, s, v from frontend payload
            v = permit_payload.get("v")
            r = permit_payload.get("r")
            s = permit_payload.get("s")
            owner = permit_payload.get("owner")
            spender = permit_payload.get("spender")
            value = permit_payload.get("value")
            deadline = permit_payload.get("deadline")
            chain_id = permit_payload.get("chainId")
            network_map = {11155111: "sepolia", 1: "mainnet", 8453: "base"}
            network = network_map.get(chain_id, str(chain_id))

            url = urljoin(payment_base, "/api/v1/permit/execute-permit")
            logger.info(f"[AutoShoppingPayment] Full payment API URL={url}")
            
            # 确保所有值都是字符串类型
            payload = {
                "owner": str(owner) if owner is not None else "",
                "spender": str(spender) if spender is not None else "",
                "value": str(value) if value is not None else "",
                "deadline": str(deadline) if deadline is not None else "",
                "v": str(v) if v is not None else "",
                "r": str(r) if r is not None else "",
                "s": str(s) if s is not None else "",
                "network": str(network) if network is not None else "",
            }
            
            logger.info(f"[AutoShoppingPayment] Request Payload={json.dumps(payload)}")
          
            async with httpx.AsyncClient(timeout=300.0) as client:
                res = await client.post(url, json=payload)
                
                if res and res.status_code == 200:
                    data = res.json() if "application/json" in res.headers.get("content-type", "") else {"text": res.text}
                    
                    # --- START: Auto-call transferFrom ---
                    try:
                        transfer_url = urljoin(payment_base, "/api/v1/permit/transfer-from")
                        transfer_payload = {
                            "owner": str(owner) if owner is not None else "",
                            "amount": str(value) if value is not None else "",
                            "network": str(network) if network is not None else "",
                        }
                        
                        logger.info(f"[AutoShoppingPayment] TransferFrom URL={transfer_url}")
                        logger.info(f"[AutoShoppingPayment] TransferFrom Payload={json.dumps(transfer_payload)}")
                        
                        async with httpx.AsyncClient(timeout=300.0) as transfer_client:
                            transfer_res = await transfer_client.post(transfer_url, json=transfer_payload)
                            
                            
                            if transfer_res and transfer_res.status_code == 200:
                                transfer_data = transfer_res.json() if "application/json" in transfer_res.headers.get("content-type", "") else {"text": transfer_res.text}
                                logger.info(f"transfer_data={transfer_data}")
                                return True
                            else:
                                status_code = transfer_res.status_code if transfer_res else "No response"
                                transfer_error_msg = f"TransferFrom service failed: HTTP {status_code}"
                                
                                if transfer_res and "application/json" in transfer_res.headers.get("content-type", ""):
                                    try:
                                        transfer_error_data = transfer_res.json()
                                        transfer_error_msg += f" - Details: {json.dumps(transfer_error_data)}"
                                    except Exception:
                                        transfer_error_msg += f" - Response text: {transfer_res.text}"
                                elif transfer_res:
                                    transfer_error_msg += f" - Response text: {transfer_res.text}"
                                
                                logger.error(f"[AutoShoppingPayment] {transfer_error_msg}")
                                return False
                    except Exception as tf_pe:
                        logger.error(f"Auto transferFrom failed: {tf_pe}")
                        return False
                    # --- END: Auto-call transferFrom ---
                else:
                    status_code = res.status_code if res else "No response"
                    error_msg = f"Payment service failed: HTTP {status_code}"
                    
                    if res and "application/json" in res.headers.get("content-type", ""):
                        try:
                            error_data = res.json()
                            error_msg += f" - Details: {json.dumps(error_data)}"
                        except Exception:
                            error_msg += f" - Response text: {res.text}"
                    elif res:
                        error_msg += f" - Response text: {res.text}"
                    
                    logger.error(f"[AutoShoppingPayment] {error_msg}")
                    return False
        else:
            error_msg = "Skip calling payment service: "
            if not payment_base:
                error_msg += "missing PAYMENT_API_BASE_URL"
            if not permit_payload.get("signature"):
                if not payment_base:
                    error_msg += " and "
                error_msg += "missing signature"
            return False

    except Exception as pe:
        logger.error(f"Auto execute-permit failed: {pe}")
        return False