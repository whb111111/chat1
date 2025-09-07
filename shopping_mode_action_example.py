"""
Shopping Mode Action Example for Chainlit
This example shows how to handle shopping mode changes using callAction.
"""
import chainlit as cl


@cl.action_callback("shopping_mode_change")
async def shopping_mode_change(action):
    """Handle shopping mode change"""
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
            content=f"🛒 shopping by auto.",
            author="System"
        ).send()

        
    else:
        await cl.Message(
            content=f"🛍️ shopping by manual.",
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
        content="🛍️ Welcome to the Shopping Assistant!\n\nYou can choose your shopping mode using the toggle button below:\n- 🛍️ Manual Mode: You can freely select products\n- 🤖 Auto Mode: The system will intelligently recommend products for you\n\nPlease send a message to start shopping!",
        author="Assistant"
    ).send()


@cl.on_message
async def main(message: cl.Message):
    """Handle user messages"""
    # Get current shopping mode
    shopping_mode = cl.user_session.get("shopping_mode", "manual")

    response_content = f"Received message: {message.content}\nCurrent shopping mode: {shopping_mode}"

    if shopping_mode == "auto":
        response_content += "\n🤖 Auto Mode: Analyzing the best products for you..."
        # You can add auto recommendation logic here
        response_content += "\n\nRecommended products:\n- Product A (Best value)\n- Product B (Highly rated)\n- Product C (Best seller)"
    else:
        response_content += "\n👤 Manual Mode: Please tell me what product you want."
        response_content += "\n\nYou can:\n- Search for specific products\n- Browse categories\n- View recommendations"

    await cl.Message(content=response_content).send()
