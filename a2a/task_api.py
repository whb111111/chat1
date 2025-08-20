"""Task management API endpoints for monitoring and control."""

from typing import Dict, List, Optional, Any
import chainlit as cl
from .task_manager import get_task_manager, TaskStatus, Task
from log import logger


class TaskManagementAPI:
    """API for task management operations."""
    
    @staticmethod
    async def get_user_task_status(user_id: str) -> Dict[str, Any]:
        """Get task status for a user."""
        try:
            task_manager = get_task_manager(user_id)
            user_tasks = task_manager.get_user_tasks(user_id)
            
            status_summary = {
                "user_id": user_id,
                "total_tasks": len(user_tasks),
                "pending": 0,
                "running": 0,
                "completed": 0,
                "failed": 0,
                "cancelled": 0,
                "recent_tasks": []
            }
            
            for task in user_tasks:
                # Count by status
                if task.status == TaskStatus.PENDING:
                    status_summary["pending"] += 1
                elif task.status == TaskStatus.RUNNING:
                    status_summary["running"] += 1
                elif task.status == TaskStatus.COMPLETED:
                    status_summary["completed"] += 1
                elif task.status == TaskStatus.FAILED:
                    status_summary["failed"] += 1
                elif task.status == TaskStatus.CANCELLED:
                    status_summary["cancelled"] += 1
                
                # Add to recent tasks (last 10)
                if len(status_summary["recent_tasks"]) < 10:
                    status_summary["recent_tasks"].append({
                        "task_id": task.task_id,
                        "task_type": task.task_type.value,
                        "executor": task.executor_name,
                        "status": task.status.value,
                        "created_at": task.created_at,
                        "completed_at": task.completed_at,
                        "error": task.error
                    })
            
            return status_summary
            
        except Exception as e:
            logger.error(f"Error getting task status for user {user_id}: {e}")
            return {"error": str(e)}
    
    @staticmethod
    async def send_task_status_message(user_id: str):
        """Send task status as a Chainlit message."""
        try:
            status = await TaskManagementAPI.get_user_task_status(user_id)
            
            if "error" in status:
                await cl.Message(content=f"❌ 获取任务状态失败: {status['error']}").send()
                return
            
            # Format status message
            message_parts = [
                f"📊 **任务状态概览**",
                f"",
                f"👤 用户: {user_id}",
                f"📈 总任务数: {status['total_tasks']}",
                f"",
                f"🟡 等待中: {status['pending']}",
                f"🔄 执行中: {status['running']}",
                f"✅ 已完成: {status['completed']}",
                f"❌ 失败: {status['failed']}",
                f"⏹️ 已取消: {status['cancelled']}"
            ]
            
            if status["recent_tasks"]:
                message_parts.extend([
                    f"",
                    f"🕒 **最近任务**"
                ])
                
                for task in status["recent_tasks"][:5]:  # Show only 5 most recent
                    status_emoji = {
                        "pending": "🟡",
                        "running": "🔄", 
                        "completed": "✅",
                        "failed": "❌",
                        "cancelled": "⏹️"
                    }.get(task["status"], "❓")
                    
                    task_line = f"{status_emoji} {task['task_type']} ({task['executor']}) - {task['status']}"
                    if task.get("error"):
                        task_line += f" - 错误: {task['error'][:50]}..."
                    
                    message_parts.append(task_line)
            
            await cl.Message(content="\n".join(message_parts)).send()
            
        except Exception as e:
            logger.error(f"Error sending task status message: {e}")
            await cl.Message(content=f"❌ 发送任务状态失败: {str(e)}").send()
    
    @staticmethod
    async def cancel_user_tasks(user_id: str, task_type: Optional[str] = None) -> Dict[str, Any]:
        """Cancel tasks for a user."""
        try:
            task_manager = get_task_manager(user_id)
            user_tasks = task_manager.get_user_tasks(user_id)
            
            cancelled_count = 0
            for task in user_tasks:
                # Only cancel pending or running tasks
                if task.status in [TaskStatus.PENDING, TaskStatus.RUNNING]:
                    if not task_type or task.task_type.value == task_type:
                        task.status = TaskStatus.CANCELLED
                        cancelled_count += 1
            
            return {
                "user_id": user_id,
                "cancelled_count": cancelled_count,
                "task_type_filter": task_type
            }
            
        except Exception as e:
            logger.error(f"Error cancelling tasks for user {user_id}: {e}")
            return {"error": str(e)}


# Helper function to add task management commands to the chat
async def register_task_commands():
    """Register task management commands."""
    
    @cl.action_callback("task_status")
    async def on_task_status(action: cl.Action):
        """Handle task status request."""
        user = cl.user_session.get("user")
        if user and user.identifier != "Visitor":
            await TaskManagementAPI.send_task_status_message(user.identifier)
        else:
            await cl.Message(content="❌ 请先连接钱包").send()
    
    @cl.action_callback("cancel_tasks")
    async def on_cancel_tasks(action: cl.Action):
        """Handle task cancellation request.""" 
        user = cl.user_session.get("user")
        if user and user.identifier != "Visitor":
            result = await TaskManagementAPI.cancel_user_tasks(user.identifier)
            if "error" in result:
                await cl.Message(content=f"❌ 取消任务失败: {result['error']}").send()
            else:
                await cl.Message(content=f"✅ 已取消 {result['cancelled_count']} 个任务").send()
        else:
            await cl.Message(content="❌ 请先连接钱包").send()
