"""Task executors for different types of tasks."""

import json
from typing import Any, Dict, List
from .task_manager import TaskExecutor, Task, TaskResult, TaskStatus
from log import logger


class ShoppingDecisionExecutor(TaskExecutor):
    """Executor for shopping decision and order creation tasks."""
    
    async def execute(self, task: Task) -> TaskResult:
        """Execute shopping decision task by calling auto_llm_decide_and_push."""
        try:
            tool_output = task.input_data.get("tool_output")
            user_query = task.input_data.get("user_query", "")
            user_id = task.input_data.get("user_id")
            
            if not user_id:
                return TaskResult(
                    task_id=task.task_id,
                    status=TaskStatus.FAILED,
                    error="Missing user_id in task input"
                )
            
            if tool_output is None or (isinstance(tool_output, str) and not tool_output.strip()):
                logger.warning(
                    f"ShoppingDecisionExecutor: tool_output is empty/None for task {task.task_id}; skipping decision"
                )
                return TaskResult(
                    task_id=task.task_id,
                    status=TaskStatus.FAILED,
                    error="tool_output is empty or None"
                )

            logger.info(f"Executing shopping decision task for user: {user_id}")
            
            # Parse the shopping decision results
            products = self._parse_shopping_results(tool_output)
            
            if not products:
                snippet = str(tool_output)
                if len(snippet) > 240:
                    snippet = snippet[:237] + '...'
                logger.warning(
                    f"ShoppingDecisionExecutor: No valid products parsed (raw snippet: {snippet})"
                )
                # Notify user if Chainlit available
                try:
                    import chainlit as cl  # type: ignore
                    await cl.Message(content="Unable to extract product list from tool output. Please refine your query or try again.").send()
                except Exception:
                    pass
                return TaskResult(
                    task_id=task.task_id,
                    status=TaskStatus.FAILED,
                    error="No valid products found in tool output"
                )
            
            # Import from auto_shopping module (migrated from main)
            from .auto_shopping import auto_llm_decide_and_push
            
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
    
    def _parse_shopping_results(self, tool_output: Any) -> List[Dict[str, Any]]:
        """Parse shopping results from tool output."""
        try:
            data = tool_output
            # If direct string, attempt JSON parse first
            if isinstance(data, str):
                raw_str = data.strip()
                # Heuristic: if string looks like Python repr list of objects containing a quoted JSON array
                # e.g. "[PromptMessage(... text='"[{\"id\":110,...}]'")
                # Extract inner JSON array substring
                if "[{" not in raw_str and raw_str.startswith("["):
                    # maybe it's a JSON array already without dict keys
                    pass
                try:
                    data = json.loads(raw_str)
                except json.JSONDecodeError:
                    # Fallback: search for first '[{' and last '}]'
                    idx_start = raw_str.find('[{')
                    idx_end = raw_str.rfind('}]')
                    if idx_start != -1 and idx_end != -1 and idx_end > idx_start:
                        candidate = raw_str[idx_start:idx_end+2]
                        # Unescape if appears double-escaped (contains '\\"id\\"')
                        if '\\"' in candidate:
                            candidate_unescaped = candidate.encode('utf-8').decode('unicode_escape')
                            candidate = candidate_unescaped.replace('\"', '"')
                        try:
                            data = json.loads(candidate)
                        except Exception:
                            logger.warning("Embedded JSON extraction failed; candidate length=%d" % len(candidate))
                    else:
                        logger.warning("Failed to parse tool_output as JSON (no extractable array)")
            
            # Handle different data formats
            if isinstance(data, list):
                # Direct list of products
                products = [item for item in data if isinstance(item, dict) and "id" in item]
                if products:
                    return products
                # list but maybe each element wraps JSON string
                extracted: List[Dict[str, Any]] = []
                for item in data:
                    if isinstance(item, str) and item.strip().startswith('{'):
                        try:
                            obj = json.loads(item)
                            if isinstance(obj, dict) and 'id' in obj:
                                extracted.append(obj)
                        except Exception:
                            continue
                if extracted:
                    return extracted
                return []
            
            elif isinstance(data, dict):
                # Check if it's a single product
                if "id" in data:
                    return [data]
                
                # Check if it has products list
                if "products" in data and isinstance(data["products"], list):
                    return data["products"]
                
                # Check if it has items list
                if "items" in data and isinstance(data["items"], list):
                    return data["items"]
            
            logger.warning(f"Unexpected data format in shopping results: {type(data)}")
            return []
            
        except Exception as e:
            logger.error(f"Error parsing shopping results: {e}")
            return []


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
