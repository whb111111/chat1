import chainlit as cl


async def get_or_create_task_list():
    """获取或创建会话级别的任务列表"""
    # 清空现有的任务列表
    cl.user_session.set("task_list", None)
    
    # 创建新的任务列表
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

    user_task_list = await get_or_create_task_list()
    # await user_task_list.send()
    
    # 按顺序执行任务
    tasks = user_task_list.tasks
    
    # 执行商品决策
    if len(tasks) > 0:
        tasks[0].status = cl.TaskStatus.RUNNING
        # await user_task_list.send()
        result1 = await product_decision(payload)
        tasks[0].status = cl.TaskStatus.DONE
        # await user_task_list.send()
    
    # 执行订单提交
    if len(tasks) > 1:
        tasks[1].status = cl.TaskStatus.RUNNING
        # await user_task_list.send()
        result2 = await submit_order(result1)
        tasks[1].status = cl.TaskStatus.DONE
        # await user_task_list.send()
    
    # 执行支付提交
    if len(tasks) > 2:
        tasks[2].status = cl.TaskStatus.RUNNING
        # await user_task_list.send()
        result3 = await submit_payment(result2)
        tasks[2].status = cl.TaskStatus.DONE
        # await user_task_list.send()
    
    # 执行订单完成
    if len(tasks) > 3:
        tasks[3].status = cl.TaskStatus.RUNNING
        # await user_task_list.send()
        result4 = await complete_order(result3)
        tasks[3].status = cl.TaskStatus.DONE
        # await user_task_list.send()
    
    return user_task_list

@cl.step(name="商品决策", type="tool")
async def product_decision(payload: dict):
    """实际的商品决策逻辑"""
    await cl.sleep(3)
    return "商品决策完成"

@cl.step(name="订单提交", type="tool")
async def submit_order(payload: dict):
    """实际的订单提交逻辑"""
    await cl.sleep(4)
    return "订单提交完成"

@cl.step(name="支付提交", type="tool")
async def submit_payment(payload: dict):
    """实际的支付提交逻辑"""
    await cl.sleep(2)
    return "支付提交完成"

@cl.step(name="订单完成", type="tool")
async def complete_order(payload: dict):
    """实际的订单完成逻辑"""
    await cl.sleep(3)
    return "订单完成"
