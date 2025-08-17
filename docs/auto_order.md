# 第一阶段实现方案：产品决策和自动下单

基于「方案二 (MCP 内部 LLM 决策工具 llm_decide_and_explain)」，本阶段仅实现产品决策与自动下单，订单创建后状态为「待支付」，暂不涉及任何支付流程。

## 实现流程概述
1. 现有对话 → Agent 调用检索工具链 → 调用 llm_decide_and_explain → tool_call_store 记录其输出(JSON)。
2. 新增图节点：
   - collect_decision: 从 tool_call_store 里抓取最新 llm_decide_and_explain 输出并解析 chosen。
   - ensure_address: 保障地址/手机号/收货人（缺失则暂停返回提示消息，下游不继续）。
   - create_order: 以 chosen.id 调 ShoppingMall.session_aware().create_order(...)
3. 条件：只有当 llm_decide_and_explain 已出现且 chosen 存在且用户地址信息完整时才进行下单。
4. 前端：收到 streaming 普通回复后，可再监听来自这些节点的追加消息（messages 字段）。

## 安全与回退
- ensure_address 若缺关键字段(address/mobile) → 返回消息提醒用户补全；不继续下单。
- 订单创建完成后，订单状态设置为「待支付」，等待后续支付功能上线。

## service.py 最小增量补丁（仅自动下单）

```python
# ...existing imports...
import json, re
from dataclasses import dataclass
from typing import Any, Optional, Literal
# ...existing code...

@dataclass
class MyState(MessagesState):
    input: str
    # 决策 & 下单新增字段（无支付相关）
    decision: dict[str, Any] | None = None
    chosen_product: dict[str, Any] | None = None
    address: dict[str, str] | None = None
    order: dict[str, Any] | None = None
# ...existing code...

# ===== 新增节点函数（无支付） =====

def _latest_tool_output(user_id: str, tool_name: str) -> Optional[str]:
    calls = tool_call_store.get(user_id, [])
    for call in reversed(calls):
        if call["name"] == tool_name:
            return call["output"]
    return None

async def collect_decision(state: MyState, user_id: str) -> dict:
    """
    抓取 llm_decide_and_explain 输出，解析 chosen。
    """
    raw = _latest_tool_output(user_id, "llm_decide_and_explain")
    if not raw:
        return {}
    try:
        data = json.loads(raw)
    except Exception:
        logger.warning("Failed to parse llm_decide_and_explain output.")
        return {}
    chosen = data.get("chosen")
    if not isinstance(chosen, dict):
        return {"decision": data}
    return {"decision": data, "chosen_product": chosen}

async def ensure_address(state: MyState, user_id: str) -> dict:
    """
    简易地址保障：若 address 缺失则尝试从历史找；仍缺则返回提示消息并停止后续链路。
    """
    if state.get("address"):
        return {}
    history = session_store.get(user_id)
    extracted = {"name": f"user_{user_id}", "address": None, "mobile": None}
    if history:
        for msg in reversed(history.messages):
            txt = getattr(msg, "content", "")
            if not isinstance(txt, str):
                continue
            if extracted["address"] is None and ("地址" in txt or "address" in txt.lower()):
                m = re.search(r"(?:地址|address)[:：]?\s*([\w\d\u4e00-\u9fa5\-# ,，]+)", txt, re.I)
                if m: extracted["address"] = m.group(1).strip()
            if extracted["mobile"] is None and re.search(r"(手机|电话|mobile)", txt):
                m = re.search(r"(\+?\d[\d\- ]{6,})", txt)
                if m: extracted["mobile"] = m.group(1).replace(" ", "")
            if all(extracted.values()):
                break

    # 若仍缺核心 → 输出提示消息（由 graph 追加给前端）
    messages = []
    if not extracted["address"] or not extracted["mobile"]:
        messages.append("需要您的收货地址与手机号才能继续自动下单，请提供：收货人姓名 / 地址 / 手机号。")
        return {"address": extracted, "messages": messages}
    return {"address": extracted}

from shopping_mall import ShoppingMall

async def create_order_node(state: MyState, user_id: str) -> dict:
    product = state.get("chosen_product")
    address = state.get("address") or {}
    if not product:
        return {}
    if not address.get("address") or not address.get("mobile"):
        return {}
    product_id = product.get("id")
    if not product_id:
        return {}
    try:
        resp = ShoppingMall.session_aware(wallet_address=user_id
            ).create_order(address_name=address.get("name") or f"user_{user_id}",
                           address=address["address"],
                           mobile=address["mobile"],
                           product_id=product_id,
                           quantity=1)
        msgs = []
        if resp.get("status") == "success":
            order_no = resp["data"].get("order_number")
            msgs.append(f"订单已创建，编号：{order_no}，状态：待支付。")
        else:
            msgs.append(f"订单创建失败：{resp}")
        return {"order": resp, "messages": msgs}
    except Exception as e:
        return {"order": {"error": str(e)}, "messages": [f"下单异常: {e}"]}

# 条件：是否可下单（已有 chosen_product 且没下单）

def can_order(state: MyState) -> Literal["go_order","skip_order"]:
    return "go_order" if state.get("chosen_product") else "skip_order"

# ===== 修改 get_graph，仅串联到下单结束 =====
async def get_graph(user_id: str, chat_profile: str):
    agent_executor = await instance_agent_executor(user_id, chat_profile)
    g = StateGraph(state_schema=MyState)
    # 原调用 MCP 的节点
    g.add_node("call_mcp", partial(stream_chat, user_id=user_id, agent_executor=agent_executor))
    # 新增
    g.add_node("collect_decision", partial(collect_decision, user_id=user_id))
    g.add_node("ensure_address", partial(ensure_address, user_id=user_id))
    g.add_node("create_order", partial(create_order_node, user_id=user_id))

    # 主链路（无支付）
    g.add_edge(START, "call_mcp")
    g.add_edge("call_mcp", "collect_decision")
    g.add_conditional_edges("collect_decision", can_order, {
        "go_order": "ensure_address",
        "skip_order": END
    })
    g.add_edge("ensure_address", "create_order")
    g.add_edge("create_order", END)
    return g.compile()
# ...existing code...
```

## 前端/输出处理建议（无支付）
1. 在 stream_chat 中已有 `yield {"messages":[...]}` 能把各节点 messages 推到前端；在 UI 中展示“正在收集地址信息/正在创建订单”等状态提示。
2. 若 ensure_address 返回提示消息且 address 缺失字段，前端提示用户提供“姓名/地址/手机”，用户补充后再次输入即可触发新一轮流程（工具结果仍在 store，可直接 go_order）。
3. 订单创建成功时显示订单号与状态“待支付”；后续上线支付再接入支付按钮与流程。

## 安全提示与可扩展（保持最小集）
- 不采集非必要个人信息，日志打码手机号中间四位。
- 仅服务端生成订单价格与编号，前端不可信。
- 可扩展节点：risk_check / coupon_validate；支付上线后串到 create_order 之后。

如需我把以上片段直接落到 `service.py` 并提交最小可运行版本，请告知。
