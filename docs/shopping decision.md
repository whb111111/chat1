# Shopping Decision: 将 summarize_and_format_results 改造为 LLM 决策工具

目标：不新增新工具名称，在现有 MCP `shopping-mall` 中直接“升级”原来的 `summarize_and_format_results`（仅汇总）为一个具备智能决策能力的 LLM 工具；它负责：意图/约束抽取 + 候选比较 + 单一商品选择或澄清问题生成，并输出统一 JSON 结构给下游使用。

## 为什么复用 summarize_and_format_results
- 现有前后端与 LangGraph 已有调用 / 分支逻辑（`main.py` 中已有对该工具输出的处理）。
- 避免新增 `shopping_decide_and_explain` 名字引起历史 prompt / 代码混淆。
- 向后兼容：旧逻辑若只把它当“列表汇总”也仍可解析 `candidates` 字段。

## 改造后工具契约（Contract）
- 工具名：`summarize_and_format_results`
- 新函数签名（需修改）：
  ```python
  async def summarize_and_format_results(user_query: str, product_results: list[Any], constraints: dict | None = None) -> str
  ```
  兼容措施：若调用方仍沿用旧签名（只传 `product_results`），需在实现里做参数判定并兜底。
- 输入语义：
  - `user_query` 用户原始问题或抽取后的购买意图（必需，无法推断时返回澄清）。
  - `product_results` 由 `filter_products` 得到的候选商品（含至少 `id,title,price,repertory,cover`）。
  - `constraints` （可选）外部显式约束（预算/品牌/颜色/容量等）。
- 输出（严格 JSON，可 `json.loads`）：
  ```json
  {
  "intent": "用户核心意图摘要",
  "constraints": {"budget": 800, "color": "black"},
  "candidates": [ {"id": 1, "title": "...", "price": 699, "repertory": 12}, {"id": 2, "title": "..."} ],
  "analysis": "比较理由、约束映射、取舍说明",
  "chosen": {"id": 1, "title": "...", "price": 699, "repertory": 12},
  "confidence": 0.83,
  "need_clarification": false,
  "clarification_question": null
  }
  ```
### 关键约束
1. `chosen` 为完整商品对象；无法唯一决策 → `chosen=null` 且 `need_clarification=true`。
2. 只允许上述顶层字段，不得输出额外键。
3. 置信度 `confidence` 取值 0~1，可按优势集中度 / 明确度主观估计。
4. `clarification_question` 需一句话精准追问缺失关键信息（如预算范围 / 容量 / 用途）。

## LLM 决策流程
单次调用完成：
1. 抽取意图与软/硬约束（显式预算、品牌偏好、模糊词如“性价比” → 转成决策维度）。
2. 比较候选：匹配度 / 价格差异 / 库存 / 关键规格（若 attributes_data 提供）。
3. 判断：
   - 存在明显优势单品 → 选中。
   - 多个并列或缺关键约束 → 触发澄清。
4. 构造标准 JSON 输出并进行最小自检（字段齐全、数据类型合理）。

## 伪代码改造示例
```python
@mcp.tool()
async def summarize_and_format_results(user_query: str | None = None, product_results: list[Any] | None = None, constraints: dict | None = None) -> str:
  import os, json
  from openai import OpenAI

  # 兼容老调用：老版本只传一个 list（被 LangChain 解析为 product_results）
  if user_query is None and isinstance(product_results, list) and (len(product_results) > 0 and not isinstance(product_results[0], (str, int))):
    # 允许 user_query 为空，后续 LLM 自行澄清
    pass

  constraints = constraints or {}
  product_results = product_results or []

  MODEL = os.getenv("DECISION_MODEL_NAME", "gpt-4o-mini")
  BASE_URL = os.getenv("DECISION_MODEL_BASE_URL")
  API_KEY = os.getenv("DECISION_MODEL_API_KEY")
  client = OpenAI(api_key=API_KEY, base_url=BASE_URL) if API_KEY else None

  if not client:
    return json.dumps({
      "intent": user_query or "",
      "constraints": constraints,
      "candidates": product_results,
      "analysis": "Model client not configured.",
      "chosen": None,
      "confidence": 0.0,
      "need_clarification": True,
      "clarification_question": "请提供预算或更具体需求。"
    }, ensure_ascii=False)

  system_prompt = (
    "You are a shopping decision assistant. Return STRICT JSON with keys: intent,constraints,candidates,analysis,chosen,confidence,need_clarification,clarification_question. "
    "If you cannot uniquely decide, set chosen=null, need_clarification=true and ask ONE focused clarification question. "
    "'chosen' must be an exact copy of an item from candidates when selected."
  )

  payload = {"user_query": user_query, "provided_constraints": constraints, "candidates": product_results}
  messages = [
    {"role": "system", "content": system_prompt},
    {"role": "user", "content": json.dumps(payload, ensure_ascii=False)}
  ]
  try:
    resp = client.chat.completions.create(model=MODEL, messages=messages, temperature=0.2)
    raw = resp.choices[0].message.content.strip()
    data = json.loads(raw)
    required = ["intent","constraints","candidates","analysis","chosen","confidence","need_clarification","clarification_question"]
    for k in required:
      if k not in data:
        data[k] = [] if k=="candidates" else ({} if k=="constraints" else None)
    if data.get("chosen") and isinstance(data["chosen"], (int, str)):
      cid = data["chosen"]
      data["chosen"] = next((p for p in product_results if str(p.get("id")) == str(cid)), None)
    if data.get("need_clarification") and data.get("chosen"):
      data["chosen"] = None
    return json.dumps(data, ensure_ascii=False)
  except Exception as e:
    return json.dumps({
      "intent": user_query or "",
      "constraints": constraints,
      "candidates": product_results,
      "analysis": f"LLM error: {e}",
      "chosen": None,
      "confidence": 0.0,
      "need_clarification": True,
      "clarification_question": "请补充预算、品牌或容量等关键信息。"
    }, ensure_ascii=False)
```

## Agent 调用链（更新）
1. 用户触发购物意图 → Agent 抽取搜索关键词。
2. 调用 `filter_products` 拉取候选。
3. 调用 `summarize_and_format_results`（传入 user_query + product_results + 可选 constraints）。
4. 根据返回：
   - `need_clarification=false` → 进入下单 / 确认流程（读取 `chosen`）。
   - `need_clarification=true` → 回复 `clarification_question` 并等待用户补充。

## LangGraph / 前端对接
- 保持原有解析逻辑：若输出为 list（老格式）仍显示轮播；若输出为 JSON 对象含 `candidates` + 决策字段，则：
  - 若有 `chosen`：直接显示商品详情页或确认组件。
  - 若 `need_clarification=true`：展示追问文本。
- 可在前端加一个判断：字符串可 JSON 解析且包含 `chosen` 字段时走新分支。

## 兼容策略
| 场景 | 旧版行为 | 改造后行为 |
|------|----------|------------|
| 仅传 product_results | 返回纯列表 | 返回包含 candidates/intent 等 JSON（或兜底列表）|
| 模型异常 | N/A | 输出澄清结构（need_clarification=true）|
| 解析失败 | N/A | 前端回退到商品列表展示 |

## 边界与容错
- 无候选：直接 `need_clarification=true`，给出“未检索到相关商品，请提供更精确名称或品牌”。
- 模型输出非 JSON：捕获异常 → 澄清输出。
- chosen 不在 candidates：强制设为 null 并要求澄清。

## 实施步骤
1. 修改 `shopping_mall.py` 中 `summarize_and_format_results` 签名与实现（见伪代码）。
2. 更新 Agent 系统提示：去除对“obsolete”描述；指示使用该工具完成最终决策，不再调用已移除的 `shopping_decide_and_explain`。
3. 在前端解析时检测是否含 `chosen` 字段，决定展示逻辑。
4. （可选）为旧格式结果添加一次自动转换为新 JSON 的兼容层。

## 系统提示片段（示例）
```
When user wants to buy something:
1) Call filter_products with concise keywords.
2) Call summarize_and_format_results passing user_query, product_results and inferred constraints.
Always rely on its JSON for decision; do not self-decide outside it.
```

---
本版本文档已更新：使用已有 `summarize_and_format_results` 工具完成 LLM 决策，避免新增工具名称并保持调用路径稳定。后续只需完成代码签名改造与前端解析增强即可。
