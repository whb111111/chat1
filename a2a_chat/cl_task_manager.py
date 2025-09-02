import chainlit as cl
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
from .auto_shopping import auto_llm_decide_and_push, auto_create_order_and_push, auto_payment, update_order_status, render_payresult_ui
from log import logger



async def get_or_create_task_list():
    """获取或创建会话级别的任务列表"""
    user_task_list = cl.user_session.get("task_list")
    if not user_task_list:
        user_task_list = cl.TaskList()
        cl.user_session.set("task_list", user_task_list)

    # 添加任务
    tasks = ["商品决策", "订单提交", "支付提交", "订单完成"]
    for task_name in tasks:
        task = cl.Task(title=task_name)
        await user_task_list.add_task(task)

    return user_task_list

async def execute_all_tasks(user_id: str, session_id: str, user_query: str, payload: dict):
    """执行所有任务的主函数"""

    logger.info(f"execute_all_tasks  start: user_id:{user_id} session_id:{session_id} user_query:{user_query},payload:{payload}")

    user_task_list = await get_or_create_task_list()
    await user_task_list.send()
    
    # 按顺序执行任务
    tasks = user_task_list.tasks
    
    # 执行商品决策
    if len(tasks) > 0:
        tasks[0].status = cl.TaskStatus.RUNNING
        await user_task_list.send()
        logger.info(f"product_decision  start")
        chosen_product = await product_decision(user_id, session_id, user_query, payload)
        logger.info(f"product_decision  end chosen_product:{chosen_product}")
        tasks[0].status = cl.TaskStatus.DONE
        await user_task_list.send()
    
    # 执行订单提交
    if len(tasks) > 1:
        tasks[1].status = cl.TaskStatus.RUNNING
        await user_task_list.send()
        chosen_address = payload.get("user_select_address_info")
        logger.info(f"submit_order  start chosen_address:{chosen_address}")
        order_id = await submit_order(user_id, chosen_product, chosen_address)
        logger.info(f"submit_order  end order_id:{order_id}")
        tasks[1].status = cl.TaskStatus.DONE
        await user_task_list.send()
    
    # 执行支付提交
    if len(tasks) > 2:
        tasks[2].status = cl.TaskStatus.RUNNING
        await user_task_list.send()
        logger.info(f"submit_payment  start ")
        pay_status = await submit_payment(user_id, order_id, chosen_product, chosen_address)
        logger.info(f"submit_payment  end result3:{pay_status}")
        tasks[2].status = cl.TaskStatus.DONE
        await user_task_list.send()
    
    # 执行订单完成
    if len(tasks) > 3:
        tasks[3].status = cl.TaskStatus.RUNNING
        await user_task_list.send()
        result4 = await complete_order(user_id, order_id, pay_status, chosen_product, chosen_address)
        tasks[3].status = cl.TaskStatus.DONE
        await user_task_list.send()
    
    return user_task_list

@cl.step(name="商品决策", type="tool")
async def product_decision(user_id: str, session_id: str, user_query: str, payload: dict):
    """实际的商品决策逻辑"""

    products =payload.get("items") or []

    chosen_product = await auto_llm_decide_and_push(user_id, user_query, products)

    # chosen_product = await choisen_product_from_all(user_id, products)
    """商品决策完成"""
    return chosen_product
    

@cl.step(name="订单提交", type="tool")
async def submit_order(user_id: str, chosen_product: dict, chosen_address: dict):
    """实际的订单提交逻辑"""
    order_id = await auto_create_order_and_push(user_id, chosen_product, chosen_address)
    """订单提交完成"""
    return order_id
    

@cl.step(name="支付提交", type="tool")
async def submit_payment(user_id: str, order_id: str, chosen_product: dict, chosen_address: dict):
    """实际的支付提交逻辑"""
    pay_status = await auto_payment(user_id, order_id, chosen_product, chosen_address)
    """支付提交完成"""
    return pay_status
   

@cl.step(name="订单完成", type="tool")
async def complete_order(user_id: str, order_id: str, pay_status: str, chosen_product: dict, chosen_address: dict):
    """实际的订单完成逻辑"""
    if pay_status == True :
        await update_order_status(user_id, order_id)
        await render_payresult_ui("finish", chosen_address, chosen_product)
    else:
        await render_payresult_ui("failed",chosen_address, chosen_product)
    """订单完成"""



async def choisen_product_from_all(user_id: str, payload: dict):
    try:
       try:
          import chainlit as cl  # type: ignore
          last_decision = cl.user_session.get("last_decision") if cl else None
       except Exception:
        last_decision = None
        chosen_product = None
       if last_decision and last_decision.get("chosen_id"):
            # Reconstruct minimal 'chosen' dict from provided tool_output list
          if isinstance(products, dict) and "items" in products:
             products = products["items"]
             for p in products or []:
                 if str(p.get("id")) == str(last_decision.get("chosen_id")):
                  chosen_product = p
                  break
             if not chosen_product:
               # Fallback: first product
                if isinstance(products, dict) and "items" in products:
                    products = products["items"]
                if products:
                    chosen_product = products[0]
       return chosen_product
    except Exception as e:
        logger.error(f"choisen_product_from_all failed: {e}")