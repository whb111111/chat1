"""Auto shopping utilities: decision + auto order creation.

Migrated from main.py to decouple business logic from UI bootstrap.
"""

from __future__ import annotations

from typing import Any
import os
import json
import requests
from urllib.parse import urljoin

from langchain_openai import OpenAI
from openai import OpenAI  # type: ignore

from log import logger
import chainlit as cl  # type: ignore
from shopping_mall import ShoppingMall  # type: ignore
import redis
from .ui_adapter import render_ui
import asyncio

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
        decision_client = OpenAI(api_key=DECISION_MODEL_API_KEY, base_url=DECISION_MODEL_BASE_URL)
    except Exception as e:
        logger.error(f"Failed to init decision model client: {e}")


async def auto_llm_decide_and_push(user_id: str, user_query: str, products: list[dict[str, Any]]):
	"""Recommend a product without automatic ordering; returns natural language summary + action button.

	Stores decision in Chainlit user_session under key 'last_decision'.
	"""
	try:
		# Support wrapper form {"items": [...]} if provided
		if isinstance(products, dict) and "items" in products:
			products = products.get("items") or []
		if not products:
			return
		chosen = None
		explanation = None
		# Limit candidate count (avoid oversized prompt): keep first 30 after sorting
		if len(products) > 30:
			products = sorted(products, key=lambda p: (p.get("price", float("inf")), -p.get("repertory", 0)))[:30]
		# Heuristic if no model client
		if not decision_client:
			chosen = sorted(products, key=lambda p: (p.get("price", float("inf")), -p.get("repertory", 0)))[0]
			explanation = "(No model: heuristic = lower price + higher inventory)"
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
User wants high‑waist flare jeans with budget <=120. Item 147 offers best style match, price and inventory (assume standard size fits).
[[DECISION]] {"chosen_id":147,"need_clarification":false,"clarification_question":null,"confidence":0.86,"analysis":"147: flare style, under budget, good stock"}

STRICT: Exactly one [[DECISION]] line; never request clarification; never wrap output in markdown fences.
"""
			payload = {"user_query": user_query, "candidates": products}
			messages = [
				{"role": "system", "content": system_prompt},
				{"role": "user", "content": json.dumps(payload, ensure_ascii=False)}
			]
			raw = ""
			natural_msg = cl.Message(content="")
			marker = "[[DECISION]]"
			marker_len = len(marker)
			marker_progress = 0
			marker_found = False
			show_debug = os.getenv("SHOW_DECISION_MARKER") == "1"
			try:
				stream = decision_client.chat.completions.create(
					model=DECISION_MODEL_NAME,
					messages=messages,
					temperature=0.15,
					stream=True
				)
				out_buffer: list[str] = []
				for chunk in stream:
					try:
						delta = chunk.choices[0].delta
						piece = getattr(delta, 'content', None)
						if not piece:
							continue
						raw += piece
						if marker_found:
							continue
						for ch in piece:
							if marker_found:
								break
							if ch == marker[marker_progress]:
								marker_progress += 1
								if marker_progress == marker_len:
									marker_found = True
									break
								continue
							else:
								if marker_progress > 0:
									out_buffer.append(marker[:marker_progress])
								marker_progress = 0
								if ch == marker[0]:
									marker_progress = 1
									continue
								out_buffer.append(ch)
						if out_buffer and not marker_found:
							segment = ''.join(out_buffer)
							await natural_msg.stream_token(segment)
							out_buffer.clear()
						if len(raw) > 25000:
							break
					except Exception as ie:
						logger.error(f"Decision streaming chunk error: {ie}")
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
			decision_json: dict[str, Any] = {}
			try:
				m_idx = raw.find(marker)
				if m_idx != -1:
					after = raw[m_idx + len(marker):].lstrip()
					if after.startswith('{'):
						brace = 0
						collected: list[str] = []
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
				logger.error(f"Decision marker JSON parse error: {pe};")
			explanation = decision_json.get("analysis") if decision_json else None
			chosen_id = decision_json.get("chosen_id") if decision_json else None
			chosen = None
			if isinstance(chosen_id, (int, str)):
				chosen = next((p for p in products if str(p.get("id")) == str(chosen_id)), None)
			if not chosen:
				chosen = sorted(products, key=lambda p: (p.get("price", float("inf")), -p.get("repertory", 0)))[0]
				explanation = (explanation or "") + " (Model output invalid/missing id -> heuristic)"
		if chosen:
			try:
				item_selection = ShoppingMall.mart_item_adapter(chosen["id"])
				# ShoppingMall.mart_item_adapter returns a dict shaped for the ShoppingProduct component
				# (keys: id, name, brand, price, image_url, shop, specs, description ...), so we can reuse it
				payload = item_selection
				cl.user_session.set("last_decision", {
					"chosen_id": item_selection.get("id"),
					"analysis": explanation,
					"raw": decision_json if 'decision_json' in locals() else None
				})
				# Render the ShoppingProduct custom element using item_selection directly
				await render_ui("product", payload)
			except Exception as e:
				logger.error(f"Decision product build error: {e}")
	except Exception as e:
		logger.error(f"auto_llm_decide_and_push error: {e}")


async def auto_create_order_and_push(user_id: str, chosen: dict[str, Any], chosen_address: dict[str, Any] ):
	"""Create an order automatically for the chosen item and push order info to user."""
	try:
		product_id = chosen.get("id")
		if not product_id:
			return
		base_wallet = user_id.lower()
		#auto_username = f"{base_wallet[:10]}@auto.mall"
		#auto_password = os.getenv("AUTO_ORDER_PASSWORD", "1234")
		session = ShoppingMall.session_aware(wallet_address=user_id, username=None, password=None)
		if not session:
			await cl.Message(content="Auto order failed: cannot obtain mall session." ).send()
			return
		address_name =chosen_address.get("username")
		address = chosen_address.get("address")
		mobile = chosen_address.get("mobile")
		addrid = chosen_address.get("addrid")
		resp = session.create_order(addrid = addrid, address_name=address_name, address=address, mobile=mobile, product_id=product_id, quantity=1)
		if resp.get("status") == "success":
			order_number = resp["data"][0]
			price = chosen.get("price")
			name = chosen.get("name") or chosen.get("title")
			# _full_text = (
			# 	"Order placed automatically for you:\n"
			# 	f"Order #: {order_number}\n"
			# 	f"Product: {name}\n"
			# 	f"Price: {price}\n"
			# 	f"Address: {address}\n"
			# 	f"Mobile: {mobile}\n"
			# 	"(Please review in your order list)"
			# )
			# _msg = cl.Message(content="")
			# for _line in _full_text.split('\n'):
			# 	await _msg.stream_token(_line + '\n')
			# await _msg.send()
			props = {"order_confirm_info": {
					 "Order": order_number,
					 "Product": name, 
					 "Price": price or "",
					 "username": address_name or "",
					 "Address": address or "",
					 "Mobile": mobile or ""
					}
			}
			await render_ui("order_show", props)
			# Auto-call execute-permit backend to create payment and render payment UI
			try:
				payment_base = os.getenv("PAYMENT_API_BASE_URL")
				#permit_payload = cl.user_session.get("last_budget_signature") or {}
				# Get the JSON string from Redis and parse it back to a dictionary
				permit_payload_str = redis_client.get("USDC_budget_signature_"+user_id)
				permit_payload = json.loads(permit_payload_str) if permit_payload_str else {}
				# Added logging for payment_base and permit_payload
				logger.info(f"[AutoShoppingPayment] PAYMENT_API_BASE_URL={payment_base}")
				logger.info(f"[AutoShoppingPayment] permit_payload_keys={list(permit_payload.keys())}")
				# Added logging for full signature string
				logger.info(f"[AutoShoppingPayment] Full signature string: {permit_payload.get("signature")}")
				if payment_base and permit_payload.get("signature"):
					# Directly use r, s, v from frontend payload (no re-parsing or normalization)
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

					url = urljoin(payment_base, "/api/v1/permit/execute-permit")  # Updated to new path
					# Added logging for the full payment API URL
					logger.info(f"[AutoShoppingPayment] Full payment API URL={url}")
					payload = {
						"owner": owner,
						"spender": spender,
						"value": str(value),  # Convert value to string
						"deadline": deadline,
						"v": v,
						"r": r,
						"s": s,
						"network": network,
					}
					# Added logging for the request payload
					logger.info(f"[AutoShoppingPayment] Request Payload={json.dumps(payload)}")
					res = requests.post(url, json=payload, timeout=120) # Increased timeout to 60 seconds
					if res and res.ok:
						data = res.json() if "application/json" in res.headers.get("content-type", "") else {"text": res.text}
						# await cl.Message(content=f"Payment service response: {json.dumps(data)}").send() # Removed output to chat

						# --- START: Auto-call transferFrom after successful execute-permit ---
						try:
							transfer_url = urljoin(payment_base, "/api/v1/permit/transfer-from") # Updated to new path
							transfer_payload = {
								"owner": owner,
								"amount": str(value), # Renamed value to amount and converted to string
								"network": network,
							}
							logger.info(f"[AutoShoppingPayment] TransferFrom URL={transfer_url}")
							logger.info(f"[AutoShoppingPayment] TransferFrom Payload={json.dumps(transfer_payload)}")
							transfer_res = requests.post(transfer_url, json=transfer_payload, timeout=120) # Increased timeout to 60 seconds

							if transfer_res and transfer_res.ok:
								transfer_data = transfer_res.json() if "application/json" in transfer_res.headers.get("content-type", "") else {"text": transfer_res.text}							
								logger.info(f"transfer_data={transfer_data}")
								#await cl.Message(content=f"TransferFrom service response: {json.dumps(transfer_data)}").send()
							else:
								transfer_error_msg = f"TransferFrom service failed: HTTP {transfer_res.status_code}"
								if "application/json" in transfer_res.headers.get("content-type", ""):
									try:
										transfer_error_data = transfer_res.json()
										transfer_error_msg += f" - Details: {json.dumps(transfer_error_data)}"
									except Exception:
										transfer_error_msg += f" - Response text: {transfer_res.text}"
								else:
									transfer_error_msg += f" - Response text: {transfer_res.text}"
								logger.error(f"[AutoShoppingPayment] {transfer_error_msg}")
								await cl.Message(content=transfer_error_msg).send()
								return
						except Exception as tf_pe:
							logger.error(f"Auto transferFrom failed: {tf_pe}")
							await cl.Message(content="Payment service error while executing transferFrom.").send()
							return
						# --- END: Auto-call transferFrom ---
					else:
						# Added detailed logging for failed payment service response
						error_msg = f"Payment service failed: HTTP {res.status_code}"
						if "application/json" in res.headers.get("content-type", ""):
							try:
								error_data = res.json()
								error_msg += f" - Details: {json.dumps(error_data)}"
							except Exception:
								error_msg += f" - Response text: {res.text}"
						else:
							error_msg += f" - Response text: {res.text}"
						logger.error(f"[AutoShoppingPayment] {error_msg}")
						await cl.Message(content=error_msg).send()
						return
				else:
					await cl.Message(content="Skip calling payment service: missing PAYMENT_API_BASE_URL or signature.").send()
					return
			except Exception as pe:
				logger.error(f"Auto execute-permit failed: {pe}")
				await cl.Message(content="Payment service error while executing permit.").send()
				return
			try:
				payres = session.update_order(order_id=order_number)
				props = {
					"status": "finish",
					"payment_type": "usdc", 
					"order_id": order_number or "",
					"username": address_name or "",
					"mobile": mobile or "",
					"image_url": chosen.get("image_url") or "",
					"name": chosen.get("name") or "",
					"price": chosen.get("price") or ""
					}
				await asyncio.sleep(0.5)
				await render_ui("payment", props)
				 # 清空 pending 并继续执行 graph
				logger.info(f"set redis [pending_buy_question] is None")
				cl.user_session.set("pending_buy_question", None)
			except Exception as e:
				logger.error(f"auto_create_order_and_push error: {e}")
		else:
			msg = resp.get("msg", "Unknown error")
			await cl.Message(content=f"Auto order failed: {msg}").send()			
	except Exception as e:
		logger.error(f"auto_create_order_and_push error: {e}")
		await cl.Message(content="An error occurred during automatic order creation.").send()
		await cl.Message(content="Error occurred during auto order process.").send()
	
	
   