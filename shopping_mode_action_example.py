"""
Shopping Mode Action Example for Chainlit
This example shows how to handle shopping mode changes using callAction.
"""
import chainlit as cl


@cl.action_callback("shopping_mode_change")
async def shopping_mode_change(action):
    """处理购物模式变更"""
    payload = action.payload
    mode = payload.get("mode")
    timestamp = payload.get("timestamp")
    
    # 将购物模式存储到用户会话中
    cl.user_session.set("shopping_mode", mode)
    
    # 记录日志
    print(f"Shopping mode changed to: {mode} at {timestamp}")
    
    # 可以在这里添加更多业务逻辑
    if mode == "auto":
        await cl.Message(
            content=f"🛒 自动购物模式已启用！系统将为您智能推荐商品。",
            author="System"
        ).send()

        
    else:
        await cl.Message(
            content=f"🛍️ 手动购物模式已启用！您可以自由选择商品。",
            author="System"
        ).send()

        
    
    return {"status": "success", "mode": mode}


@cl.on_chat_start
async def start():
    """
    Called when a chat session starts.
    Initialize the shopping mode.
    """
    # 初始化购物模式为manual
    cl.user_session.set("shopping_mode", "manual")
    
    await cl.Message(
        content="🛍️ 欢迎使用购物助手！\n\n您可以通过下方的切换按钮来选择购物模式：\n- 🛍️ 手动模式：您可以自由选择商品\n- 🤖 自动模式：系统将为您智能推荐商品\n\n请发送消息开始购物！",
        author="Assistant"
    ).send()


@cl.on_message
async def main(message: cl.Message):
    """处理用户消息"""
    # 获取当前购物模式
    shopping_mode = cl.user_session.get("shopping_mode", "manual")
    
    response_content = f"收到消息: {message.content}\n当前购物模式: {shopping_mode}"
    
    if shopping_mode == "auto":
        response_content += "\n🤖 自动模式：正在为您分析最佳商品..."
        # 这里可以添加自动推荐逻辑
        response_content += "\n\n推荐商品：\n- 商品A (性价比高)\n- 商品B (用户评价好)\n- 商品C (热销商品)"
    else:
        response_content += "\n👤 手动模式：请告诉我您想要什么商品。"
        response_content += "\n\n您可以：\n- 搜索特定商品\n- 浏览分类\n- 查看推荐"
    
    await cl.Message(content=response_content).send()
