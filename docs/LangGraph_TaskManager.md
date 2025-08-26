是的，LangGraph 完全可以实现 task_manager 的管理功能，而且可能是一个更好的选择。从你的代码来看，你目前实现了一个自定义的任务管理系统，LangGraph 可以提供更强大和灵活的工作流管理能力。

## LangGraph 实现 Task Manager 的优势

1. **状态管理**: LangGraph 提供了内置的状态管理机制
2. **图形化工作流**: 可以清晰地定义任务依赖关系
3. **条件路由**: 支持基于状态的条件执行
4. **并行执行**: 内置支持并行任务执行
5. **检查点**: 支持工作流状态持久化和恢复

## 重构建议

````python
from typing import TypedDict, Annotated, List, Dict, Any
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langchain_core.messages import BaseMessage
import asyncio
from dataclasses import dataclass
from enum import Enum
from log import logger

class TaskStatus(Enum):
    PENDING = "pending"
    RUNNING = "running" 
    COMPLETED = "completed"
    FAILED = "failed"

@dataclass
class TaskInfo:
    task_id: str
    task_type: str
    status: TaskStatus
    result: Any = None
    error: str = None

class TaskManagerState(TypedDict):
    """State for task management workflow"""
    user_id: str
    tool_name: str
    tool_output: Any
    user_query: str
    tasks: Annotated[List[TaskInfo], add_messages]
    current_task: str
    execution_context: Dict[str, Any]

class LangGraphTaskManager:
    """Task Manager implementation using LangGraph"""
    
    def __init__(self):
        self.graph = self._create_task_graph()
    
    def _create_task_graph(self) -> StateGraph:
        """Create the task management graph"""
        workflow = StateGraph(TaskManagerState)
        
        # Add nodes
        workflow.add_node("analyze_trigger", self._analyze_trigger)
        workflow.add_node("create_tasks", self._create_tasks)
        workflow.add_node("execute_shopping_decision", self._execute_shopping_decision)
        workflow.add_node("execute_auto_order", self._execute_auto_order)
        workflow.add_node("handle_completion", self._handle_completion)
        workflow.add_node("handle_error", self._handle_error)
        
        # Define edges
        workflow.add_edge(START, "analyze_trigger")
        workflow.add_edge("analyze_trigger", "create_tasks")
        workflow.add_conditional_edges(
            "create_tasks",
            self._route_next_task,
            {
                "shopping_decision": "execute_shopping_decision",
                "auto_order": "execute_auto_order", 
                "complete": "handle_completion",
                "error": "handle_error"
            }
        )
        workflow.add_conditional_edges(
            "execute_shopping_decision",
            self._route_after_decision,
            {
                "auto_order": "execute_auto_order",
                "complete": "handle_completion",
                "error": "handle_error"
            }
        )
        workflow.add_edge("execute_auto_order", "handle_completion")
        workflow.add_edge("handle_completion", END)
        workflow.add_edge("handle_error", END)
        
        return workflow.compile()
    
    async def _analyze_trigger(self, state: TaskManagerState) -> TaskManagerState:
        """Analyze the trigger and determine if task planning is needed"""
        tool_name = state["tool_name"]
        logger.info(f"Analyzing trigger for tool: {tool_name}")
        
        # Check if this tool requires task planning
        if tool_name not in TASK_PLANNING_TRIGGERS:
            state["tasks"] = []
            return state
            
        state["execution_context"] = {
            "trigger_config": TASK_PLANNING_TRIGGERS[tool_name],
            "timestamp": asyncio.get_event_loop().time()
        }
        return state
    
    async def _create_tasks(self, state: TaskManagerState) -> TaskManagerState:
        """Create tasks based on trigger configuration"""
        trigger_config = state["execution_context"].get("trigger_config")
        if not trigger_config:
            state["tasks"] = []
            return state
            
        tasks = []
        user_id = state["user_id"]
        timestamp = int(state["execution_context"]["timestamp"])
        
        for task_config in trigger_config["next_tasks"]:
            task_id = f"{user_id}_{task_config['name']}_{timestamp}"
            task_info = TaskInfo(
                task_id=task_id,
                task_type=task_config["name"],
                status=TaskStatus.PENDING
            )
            tasks.append(task_info)
        
        state["tasks"] = tasks
        state["current_task"] = tasks[0].task_id if tasks else None
        logger.info(f"Created {len(tasks)} tasks for execution")
        return state
    
    async def _execute_shopping_decision(self, state: TaskManagerState) -> TaskManagerState:
        """Execute shopping decision task"""
        current_task_id = state["current_task"]
        logger.info(f"Executing shopping decision task: {current_task_id}")
        
        try:
            # Import here to avoid circular imports
            from .auto_shopping import auto_llm_decide_and_push
            
            products = state["tool_output"]
            user_query = state["user_query"] 
            user_id = state["user_id"]
            
            await auto_llm_decide_and_push(user_id, user_query, products)
            
            # Update task status
            for task in state["tasks"]:
                if task.task_id == current_task_id:
                    task.status = TaskStatus.COMPLETED
                    task.result = {"message": "Shopping decision completed"}
                    break
            
            logger.info(f"Shopping decision task completed: {current_task_id}")
            
        except Exception as e:
            logger.error(f"Shopping decision task failed: {e}")
            for task in state["tasks"]:
                if task.task_id == current_task_id:
                    task.status = TaskStatus.FAILED
                    task.error = str(e)
                    break
        
        return state
    
    async def _execute_auto_order(self, state: TaskManagerState) -> TaskManagerState:
        """Execute auto order creation task"""
        current_task_id = state["current_task"]
        logger.info(f"Executing auto order task: {current_task_id}")
        
        try:
            from .auto_shopping import auto_create_order_and_push
            import chainlit as cl
            
            user_id = state["user_id"]
            
            # Get last decision from session
            last_decision = cl.user_session.get("last_decision") if cl else None
            chosen_product = None
            
            if last_decision and last_decision.get("chosen_id"):
                products = state["tool_output"]
                if isinstance(products, dict) and "items" in products:
                    products = products["items"]
                    
                for p in products or []:
                    if str(p.get("id")) == str(last_decision.get("chosen_id")):
                        chosen_product = p
                        break
            
            if not chosen_product and state["tool_output"]:
                products = state["tool_output"]
                if isinstance(products, dict) and "items" in products:
                    products = products["items"]
                if products:
                    chosen_product = products[0]
            
            if chosen_product:
                await auto_create_order_and_push(user_id, chosen_product)
            
            # Update task status
            for task in state["tasks"]:
                if task.task_id == current_task_id:
                    task.status = TaskStatus.COMPLETED
                    task.result = {"message": "Auto order creation completed"}
                    break
                    
            logger.info(f"Auto order task completed: {current_task_id}")
            
        except Exception as e:
            logger.error(f"Auto order task failed: {e}")
            for task in state["tasks"]:
                if task.task_id == current_task_id:
                    task.status = TaskStatus.FAILED
                    task.error = str(e)
                    break
        
        return state
    
    def _route_next_task(self, state: TaskManagerState) -> str:
        """Route to the next task based on current state"""
        if not state["tasks"]:
            return "complete"
            
        # Find next pending task
        for task in state["tasks"]:
            if task.status == TaskStatus.PENDING:
                state["current_task"] = task.task_id
                if task.task_type == "auto_llm_decide_and_push":
                    return "shopping_decision"
                elif task.task_type == "auto_create_order_and_push":
                    return "auto_order"
        
        return "complete"
    
    def _route_after_decision(self, state: TaskManagerState) -> str:
        """Route after shopping decision completion"""
        current_task = None
        for task in state["tasks"]:
            if task.task_id == state["current_task"]:
                current_task = task
                break
        
        if current_task and current_task.status == TaskStatus.FAILED:
            return "error"
            
        # Check for next pending task
        for task in state["tasks"]:
            if task.status == TaskStatus.PENDING:
                state["current_task"] = task.task_id
                if task.task_type == "auto_create_order_and_push":
                    return "auto_order"
        
        return "complete"
    
    async def _handle_completion(self, state: TaskManagerState) -> TaskManagerState:
        """Handle task completion"""
        completed_count = sum(1 for task in state["tasks"] if task.status == TaskStatus.COMPLETED)
        failed_count = sum(1 for task in state["tasks"] if task.status == TaskStatus.FAILED)
        
        logger.info(f"Task execution completed. Success: {completed_count}, Failed: {failed_count}")
        
        try:
            import chainlit as cl
            if cl:
                summary_msg = f"✅ Task execution completed: {completed_count} successful, {failed_count} failed"
                await cl.Message(content=summary_msg).send()
        except Exception as e:
            logger.warning(f"Failed to send completion message: {e}")
        
        return state
    
    async def _handle_error(self, state: TaskManagerState) -> TaskManagerState:
        """Handle task execution errors"""
        logger.error("Task execution encountered errors")
        
        try:
            import chainlit as cl
            if cl:
                await cl.Message(content="❌ Task execution failed. Please try again.").send()
        except Exception as e:
            logger.warning(f"Failed to send error message: {e}")
        
        return state
    
    async def handle_mcp_tool_result(self, tool_name: str, tool_output: Any, user_id: str, user_query: str):
        """Handle MCP tool result and execute task workflow"""
        if tool_name not in TASK_PLANNING_TRIGGERS:
            logger.info(f"No task planning needed for tool: {tool_name}")
            return
        
        initial_state = TaskManagerState(
            user_id=user_id,
            tool_name=tool_name,
            tool_output=tool_output,
            user_query=user_query,
            tasks=[],
            current_task="",
            execution_context={}
        )
        
        config = {"configurable": {"thread_id": f"task_{user_id}_{int(asyncio.get_event_loop().time())}"}}
        
        try:
            # Add 2 second delay before notification as requested
            await asyncio.sleep(2)
            
            # Send pre-execution notification
            try:
                import chainlit as cl
                if cl:
                    msg = cl.Message(content="")
                    await msg.stream_token("🤖 Preparing to execute automatic shopping tasks...\n\n")
                    await msg.send()
            except Exception as e:
                logger.warning(f"Failed to send pre-execution notification: {e}")
            
            # Execute the workflow
            async for event in self.graph.astream(initial_state, config):
                # Process streaming events if needed
                pass
                
        except Exception as e:
            logger.error(f"Task workflow execution failed: {e}")


# Global task manager instances per user
_langgraph_task_managers: Dict[str, LangGraphTaskManager] = {}

def get_langgraph_task_manager(user_id: str) -> LangGraphTaskManager:
    """Get or create a LangGraph task manager for a user"""
    if user_id not in _langgraph_task_managers:
        _langgraph_task_managers[user_id] = LangGraphTaskManager()
    return _langgraph_task_managers[user_id]

# Reuse existing trigger configuration
from .task_manager import TASK_PLANNING_TRIGGERS
````

## 集成到现有代码

````python
# ...existing code...

# Replace the existing task manager import
from a2a.task_graph import get_langgraph_task_manager

@cl.on_message
async def start(m: cl.Message):
    # ...existing code...
    
    if needs_task_plan and tool_name in TASK_PLANNING_TRIGGERS:
        # Replace the existing task manager call
        task_manager = get_langgraph_task_manager(user_id)
        await task_manager.handle_mcp_tool_result(tool_name, payload, user_id, question)

    # ...existing code...
````

## LangGraph 的主要优势

1. **可视化**: LangGraph 支持图形可视化，便于调试和理解工作流
2. **状态持久化**: 内置检查点功能，支持长时间运行的任务
3. **条件路由**: 更灵活的条件执行逻辑
4. **并行执行**: 原生支持并行任务执行
5. **错误处理**: 更好的错误处理和恢复机制

使用 LangGraph 可以让你的任务管理系统更加健壮、可维护，并且具有更好的扩展性。