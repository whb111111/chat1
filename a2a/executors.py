"""Task executors for different types of tasks."""

import json
from typing import Any, Dict, List
from .task_manager import TaskExecutor, Task, TaskResult, TaskStatus
from .auto_shopping import auto_llm_decide_and_push
from log import logger


class ShoppingDecisionExecutor(TaskExecutor):
    """Executor for shopping decision and order creation tasks."""
    
    async def execute(self, task: Task) -> TaskResult:
        """Execute shopping decision task by calling auto_llm_decide_and_push."""
        logger.info(f"Executing shopping decision task & input: {task.input_data}")
        try:
            products = task.input_data.get("tool_output")
            user_query = task.input_data.get("user_query", "")
            user_id = task.input_data.get("user_id")
            
            if not user_id:
                return TaskResult(
                    task_id=task.task_id,
                    status=TaskStatus.FAILED,
                    error="Missing user_id in task input"
                )            
            
            # Call the existing auto_llm_decide_and_push function
            await auto_llm_decide_and_push(user_id, user_query, products)
            
            return TaskResult(
                task_id=task.task_id,
                status=TaskStatus.COMPLETED,
                result={
                    "message": "Shopping decision and order creation completed",
                    "products_count": len(products),
                    "user_id": user_id
                }
            )
            
        except Exception as e:
            logger.error(f"Shopping decision task failed: {e}")
            return TaskResult(
                task_id=task.task_id,
                status=TaskStatus.FAILED,
                error=str(e)
            )
class AutoOrderCreationExecutor(TaskExecutor):
    """Executor for automatic order creation and management tasks."""
    
    async def execute(self, task: Task) -> TaskResult:
        """Execute auto order creation task."""
        try:
            user_id = task.input_data.get("user_id")
            reminder_type = task.input_data.get("reminder_type")
            
            if not user_id:
                return TaskResult(
                    task_id=task.task_id,
                    status=TaskStatus.FAILED,
                    error="Missing user_id in task input"
                )
            
            logger.info(f"Executing auto order creation task for user: {user_id}")
            
            if reminder_type == "payment":
                # Handle payment reminder logic
                result = await self._handle_payment_reminder(user_id, task.input_data)
            else:
                # Handle general order creation
                result = await self._handle_order_creation(user_id, task.input_data)
            
            return TaskResult(
                task_id=task.task_id,
                status=TaskStatus.COMPLETED,
                result=result
            )
            
        except Exception as e:
            logger.error(f"Auto order creation task failed: {e}")
            return TaskResult(
                task_id=task.task_id,
                status=TaskStatus.FAILED,
                error=str(e)
            )
    
    async def _handle_payment_reminder(self, user_id: str, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """Handle payment reminder functionality."""
        # This can be enhanced to send actual payment reminders
        logger.info(f"Payment reminder for user: {user_id}")
        
        # Import here to avoid circular imports
        import chainlit as cl
        
        try:
            await cl.Message(
                content="💳 Reminder: You have unpaid orders pending. Please complete payment."
            ).send()
        except Exception as e:
            logger.warning(f"Failed to send payment reminder message: {e}")
        
        return {
            "message": "Payment reminder sent",
            "user_id": user_id,
            "timestamp": input_data.get("timestamp")
        }
    
    async def _handle_order_creation(self, user_id: str, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """Handle general order creation."""
        logger.info(f"General order creation for user: {user_id}")
        
        return {
            "message": "Order creation handled",
            "user_id": user_id,
            "input_data": input_data
        }
