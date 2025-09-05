
import logging
from typing import Dict, List, Optional
import asyncio

# 配置日志
logger = logging.getLogger(__name__)

class OrderStatusAnalyzer:
    def __init__(self, llm_client=None):
        self.llm_client = llm_client
        # 定义状态映射词典
        self.status_patterns = {
            1: [  # 待支付/未付款
                "未支付", "待支付", "待付款", "未付款", "没支付", "没付款",
                "还没有付", "还没付", "未付", "要付款", "需要付款", "等待支付",
                "什么时候付", "怎么付", "如何付", "怎样付",
                "pending payment", "to pay", "unpaid", "not paid", "need to pay"
            ],
            2: [  # 已支付/已付款
                "已支付", "已付款", "支付了", "付过了", "付完了", "付好了",
                "付款成功", "支付成功", "已完成支付", "已经付", "付过钱", "付过款",
                "paid", "payment done", "already paid", "successfully paid",
                "completed payment"
            ],
            3: [  # 已发货/配送中
                "已发货", "发货了", "已经发货", "发出去了", "在路上了", "送到了吗",
                "送货中", "配送中", "物流中", "收到了", "收到货", "收货", "快递",
                "shipped", "delivered", "on the way", "in transit", "delivery",
                "tracking", "物流", "快递"
            ],
            7: [  # 已取消/已退款
                "已取消", "取消了", "取消订单", "取消掉", "不要了", "不想买了",
                "退货", "退款", "退单", "作废", "撤销", "申请退款",
                "cancelled", "canceled", "cancel order", "refund", "return"
            ]
        }
        
        # 否定词列表
        self.negative_indicators = ["没有", "没", "不是", "未", "不", "n't", "not ", "还没", "还没有"]
        
        # 疑问词列表（用于排除误匹配）
        self.question_indicators = ["吗", "么", "如何", "怎样", "怎么", "为什么", "何时", "什么时候", "?"]

    def _quick_status_match(self, question: str) -> int:
        """
        快速规则匹配 - 处理常见明确的情况
        返回: 状态码 (1,2,3,7) 或 0(不匹配)
        """
        if not question or len(question) < 2:
            return 0
            
        q = question.lower()
        
        # 检查是否是疑问句（可能不适合快速匹配）
        if any(indicator in q for indicator in self.question_indicators):
            # 如果是明确的问题，可能更适合LLM处理
            return 0
            
        # 处理否定情况
        has_negative = any(neg in q for neg in self.negative_indicators)
        
        # 精确匹配每个状态
        for status, patterns in self.status_patterns.items():
            for pattern in patterns:
                if pattern in q:
                    # 处理否定逻辑
                    if has_negative:
                        if status == 2:  # "没付款" -> 待支付
                            return 1
                        elif status == 3:  # "没发货" -> 可能是已支付
                            return 2
                        elif status == 1:  # "不是未付款" -> 已支付
                            return 2
                        # 其他否定情况保持原状态
                    return status
        
        return 0

    def _llm_status_analysis(self, question: str) -> int:
        """
        LLM精确分析 - 处理复杂和模糊的情况
        返回: 状态码 (1,2,3,7) 或 0(无法确定)
        """
        if not self.llm_client:
            logger.warning("LLM client not available, fallback to quick match")
            return 0
            
        prompt = f"""
你是一个订单查询分析专家。请仔细分析用户的以下问题，判断用户想查询什么状态的订单。

用户问题：「{question}」

请从以下选项中选择最匹配的状态：
1 - 待支付/未付款（用户询问或提及未支付的订单）
2 - 已支付/已付款（用户询问或提及已支付的订单）  
3 - 已发货/配送中（用户询问或提及已发货的订单）
7 - 已取消/已退款（用户询问或提及已取消的订单）
0 - 其他或不明确（无法确定或不是查询订单状态）

分析要求：
- 仔细理解用户的真实意图
- 考虑否定词的影响（如"没"、"不是"等）
- 考虑疑问句的语境
- 如果用户同时提到多个状态，选择最可能的主要状态

只需返回数字编号，不要返回任何其他内容。
"""
        
        try:
            # 调用LLM（根据你的LLM客户端调整）
            response =  self.llm_client.chat_complete(
                messages=[{"role": "user", "content": prompt}],
                temperature=0.1,
                max_tokens=10
            )
            
            # 提取数字响应
            status_code = int(response.strip())
            if status_code in [0, 1, 2, 3, 7]:
                logger.info(f"LLM analysis result: {status_code} for question: {question}")
                return status_code
            else:
                return 0
                
        except (ValueError, TypeError) as e:
            logger.warning(f"LLM returned invalid response: {response}, error: {e}")
            return 0
        except Exception as e:
            logger.error(f"LLM status analysis failed: {e}")
            return 0

    def get_order_status_from_question(self, question: str) -> int:
        """
        混合方法获取订单状态
        返回: 状态码 (1,2,3,7) 或 0(无法确定)
        """
        if not question or not isinstance(question, str):
            logger.error("Invalid question input")
            return 0
        
        # 第一步：快速规则匹配
        quick_result = self._quick_status_match(question)
        if quick_result != 0:
            logger.info(f"Quick match success: {quick_result} for question: {question}")
            return quick_result
        
        # 第二步：快速匹配失败，使用LLM分析
        llm_result =  self._llm_status_analysis(question)
        return llm_result

    def batch_analyze_questions(self, questions: List[str]) -> Dict[str, int]:
        """
        批量分析多个问题
        返回: {问题: 状态码} 的字典
        """
        results = {}
        for question in questions:
            status =  self.get_order_status_from_question(question)
            results[question] = status
        return results

