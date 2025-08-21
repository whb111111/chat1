"""Auto shopping utilities: decision + auto order creation.

Migrated from main.py to decouple business logic from UI bootstrap.
"""

from __future__ import annotations

from typing import Any
import os
import json

from langchain_openai import OpenAI
from openai import OpenAI  # type: ignore

from log import logger
import chainlit as cl  # type: ignore
from shopping_mall import ShoppingMall  # type: ignore

DECISION_MODEL_NAME = os.getenv("MODEL_NAME")
DECISION_MODEL_BASE_URL = os.getenv("MODEL_BASE_URL")
DECISION_MODEL_API_KEY = os.getenv("MODEL_API_KEY")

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
				product_json = {
					"id": item_selection.get("id"),
					"name": item_selection.get("name"),
					"price": item_selection.get("price"),
					"image_url": item_selection.get("image_url"),
					"brand": item_selection.get("brand"),
					"specs": item_selection.get("specs"),
					"description": item_selection.get("description"),
				}
				cl.user_session.set("last_decision", {
					"chosen_id": product_json["id"],
					"analysis": explanation,
					"raw": decision_json if 'decision_json' in locals() else None
				})
				await cl.Message(
					content=(
						"Click the button below to view details and optionally place an order "
						"(no automatic order placed)."
					),
					actions=[
						cl.Action(
							name="shopping_confirm",
							label="View details / Order",
							value=str(product_json["id"]),
							payload={"id": product_json["id"]}
						)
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
		base_wallet = user_id.lower()
		auto_username = f"{base_wallet[:10]}@auto.mall"
		auto_password = os.getenv("AUTO_ORDER_PASSWORD", "1234")
		session = ShoppingMall.session_aware(wallet_address=user_id, username=auto_username, password=auto_password)
		if not session:
			await cl.Message(content="Auto order failed: cannot obtain mall session." ).send()
			return
		address_name = "auto_addr"
		address = os.getenv("AUTO_ORDER_ADDRESS", "Auto Generated Address")
		mobile = os.getenv("AUTO_ORDER_MOBILE", "13800000000")
		resp = session.create_order(address_name=address_name, address=address, mobile=mobile, product_id=product_id, quantity=1)
		if resp.get("status") == "success":
			order_number = resp["data"].get("order_number")
			price = chosen.get("price")
			name = chosen.get("name") or chosen.get("title")
			_full_text = (
				"Order placed automatically for you:\n"
				f"Order #: {order_number}\n"
				f"Product: {name}\n"
				f"Price: {price}\n"
				f"Address: {address}\n"
				f"Mobile: {mobile}\n"
				"(Please review and complete payment in your order list)"
			)
			_msg = cl.Message(content="")
			for _line in _full_text.split('\n'):
				await _msg.stream_token(_line + '\n')
			await _msg.send()
		else:
			msg = resp.get("msg", "Unknown error")
			await cl.Message(content=f"Auto order failed: {msg}").send()
	except Exception as e:
		logger.error(f"auto_create_order_and_push error: {e}")
		await cl.Message(content="An error occurred during automatic order creation.").send()
		await cl.Message(content="Error occurred during auto order process.").send()

