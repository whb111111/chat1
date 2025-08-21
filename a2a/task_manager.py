"""Task Manager for intelligent task planning and automatic shopping workflow."""

import asyncio
import json
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional
from log import logger


class TaskType(Enum):
    DECISION_TO_ORDER = "decision_to_order"
    ORDER_MANAGEMENT = "order_management"
    PAYMENT_PROCESSING = "payment_processing"
    USER_INTERACTION = "user_interaction"


class TaskStatus(Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class Task:
    task_id: str
    task_type: TaskType
    executor_name: str
    input_data: Dict[str, Any]
    dependencies: List[str] = field(default_factory=list)
    priority: int = 1
    deadline: Optional[float] = None
    status: TaskStatus = TaskStatus.PENDING
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    created_at: float = field(default_factory=time.time)
    started_at: Optional[float] = None
    completed_at: Optional[float] = None


@dataclass
class TaskContext:
    user_id: str
    session_id: str
    user_query: str
    current_state: Dict[str, Any]


@dataclass
class TaskPlan:
    plan_id: str
    tasks: List[Task]
    execution_order: List[str]  # task_ids in execution order
    context: TaskContext
    status: TaskStatus = TaskStatus.PENDING
    created_at: float = field(default_factory=time.time)


@dataclass
class TaskResult:
    task_id: str
    status: TaskStatus
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    execution_time: Optional[float] = None


class TaskExecutor:
    """Base class for task executors."""
    
    async def execute(self, task: Task) -> TaskResult:
        raise NotImplementedError


class TaskQueue:
    """Thread-safe task queue with priority support."""
    
    def __init__(self):
        self._queue: List[Task] = []
        self._lock = asyncio.Lock()
    
    async def enqueue(self, task: Task):
        async with self._lock:
            self._queue.append(task)
            # Sort by priority (higher priority first)
            self._queue.sort(key=lambda t: (-t.priority, t.created_at))
    
    async def dequeue(self) -> Optional[Task]:
        async with self._lock:
            if self._queue:
                return self._queue.pop(0)
            return None
    
    async def size(self) -> int:
        async with self._lock:
            return len(self._queue)


class TaskManager:
    """Task planning and execution manager for automatic shopping workflow."""

    def __init__(self):
        # Queues & registries
        self.task_queue: TaskQueue = TaskQueue()
        self.executors: Dict[str, TaskExecutor] = {}
        self.running_tasks: Dict[str, Task] = {}
        self.completed_tasks: Dict[str, Task] = {}
        self.task_plans: Dict[str, TaskPlan] = {}

        # Worker control
        self._worker_running: bool = False
        self._worker_task: Optional[asyncio.Task] = None

        # UI notification dedupe
        self._notified_plans: set[str] = set()
        # Additional lightweight dedupe: avoid repeating the same task type notification in a short window
        self._notified_task_types: set[TaskType] = set()
        self._last_notify_ts: Optional[float] = None

        # Register default executors
        self._register_default_executors()
    
    def _register_default_executors(self):
        """Register default task executors."""
        from .executors import ShoppingDecisionExecutor, AutoOrderCreationExecutor
        self.register_executor("shopping_decision_to_order", ShoppingDecisionExecutor())
        self.register_executor("auto_order_creation", AutoOrderCreationExecutor())
    
    def register_executor(self, name: str, executor: TaskExecutor):
        """Register a task executor."""
        self.executors[name] = executor
        logger.info(f"Registered task executor: {name}")
    
    async def start_worker(self):
        """Start the task execution worker."""
        if not self._worker_running:
            self._worker_running = True
            self._worker_task = asyncio.create_task(self._worker_loop())
            logger.info("Task manager worker started")
    
    async def stop_worker(self):
        """Stop the task execution worker."""
        if self._worker_running:
            self._worker_running = False
            if self._worker_task:
                self._worker_task.cancel()
                try:
                    await self._worker_task
                except asyncio.CancelledError:
                    pass
            logger.info("Task manager worker stopped")
    
    async def _worker_loop(self):
        """Main worker loop for task execution."""
        while self._worker_running:
            try:
                task = await self.task_queue.dequeue()
                if task:
                    await self._execute_task(task)
                else:
                    await asyncio.sleep(0.1)  # Short sleep if no tasks
            except Exception as e:
                logger.error(f"Error in task worker loop: {e}")
                await asyncio.sleep(1)  # Longer sleep on error
    
    async def _execute_task(self, task: Task):
        """Execute a single task."""
        try:
            task.status = TaskStatus.RUNNING
            task.started_at = time.time()
            self.running_tasks[task.task_id] = task
            
            logger.info(f"Executing task: {task.task_id} ({task.executor_name})")
            
            executor = self.executors.get(task.executor_name)
            if not executor:
                raise ValueError(f"No executor found for: {task.executor_name}")
            
            result = await executor.execute(task)
            
            task.status = result.status
            task.result = result.result
            task.error = result.error
            task.completed_at = time.time()
            
            # Move from running to completed
            self.running_tasks.pop(task.task_id, None)
            self.completed_tasks[task.task_id] = task
            
            logger.info(f"Task completed: {task.task_id} - Status: {task.status}")
            
        except Exception as e:
            task.status = TaskStatus.FAILED
            task.error = str(e)
            task.completed_at = time.time()
            
            self.running_tasks.pop(task.task_id, None)
            self.completed_tasks[task.task_id] = task
            
            logger.error(f"Task failed: {task.task_id} - Error: {e}")
    
    async def create_task_plan(self, tool_name: str, tool_output: Any, context: TaskContext) -> Optional[TaskPlan]:
        """Create a task plan based on tool output."""
        trigger_config = TASK_PLANNING_TRIGGERS.get(tool_name)
        if not trigger_config:
            logger.info(f"No task planning trigger for tool: {tool_name}")
            return None
        
        tasks = []
        for next_task_config in trigger_config["next_tasks"]:
            task = Task(
                task_id=f"{context.user_id}_{next_task_config['name']}_{int(time.time())}",
                task_type=trigger_config["task_type"],
                executor_name=next_task_config["executor"],
                input_data={
                    "tool_output": tool_output,
                    "user_query": context.user_query,
                    "user_id": context.user_id,
                    "session_id": context.session_id,
                    **next_task_config.get("additional_data", {})
                },
                dependencies=[],
                priority=next_task_config.get("priority", 1)
            )
            tasks.append(task)
        
        plan = TaskPlan(
            plan_id=f"plan_{context.user_id}_{int(time.time())}",
            tasks=tasks,
            execution_order=[t.task_id for t in tasks],
            context=context
        )
        
        self.task_plans[plan.plan_id] = plan
        logger.info(f"Created task plan: {plan.plan_id} with {len(tasks)} tasks")
        
        return plan
    
    async def execute_task_plan(self, plan: TaskPlan):
        """Execute a task plan."""
        plan.status = TaskStatus.RUNNING

        # --- New: Notify user (UI) with upcoming task list before actual enqueue ---
        try:  # import lazily to avoid hard dependency in non-UI contexts
            import chainlit as cl  # type: ignore
        except Exception:
            cl = None  # type: ignore

        if cl and plan.plan_id not in self._notified_plans:
            # Decide whether to suppress due to recent same-type notification
            now_ts = time.time()
            plan_task_types = {t.task_type for t in plan.tasks}
            suppress = False
            if self._last_notify_ts and (now_ts - self._last_notify_ts) < 5 and plan_task_types & self._notified_task_types:
                suppress = True
                logger.info("Suppressing duplicate auto-execution notification within debounce window")
            if not suppress:
                try:
                    await asyncio.sleep(2)  # Delay notification by 2 seconds as requested
                    # Follow user on_message pattern: create message, stream tokens, then send once
                    msg = cl.Message(content="")
                    header = "即将自动执行以下购物任务(无需手动操作，将自动推进)：\n\n"
                    await msg.stream_token(header)
                    for idx, t in enumerate(plan.tasks, start=1):
                        line = (
                            f"{idx}. 任务ID: {t.task_id}\n"
                            f"   类型: {t.task_type.value}\n"
                            f"   执行器: {t.executor_name}\n\n"
                        )
                        await msg.stream_token(line)
                    await msg.stream_token("如果不希望自动执行，请输入 '取消自动任务'。\n")
                    await msg.send()
                    self._notified_plans.add(plan.plan_id)
                    self._notified_task_types.update(plan_task_types)
                    self._last_notify_ts = now_ts
                except Exception as e:
                    logger.warning(f"Failed to stream pre-task notification: {e}")

        # Enqueue after notification
        for task in plan.tasks:
            await self.task_queue.enqueue(task)
            logger.info(f"Enqueued task: {task.task_id}")

        # Start worker if not running
        await self.start_worker()
    
    async def handle_mcp_tool_result(self, tool_name: str, tool_output: Any, context: TaskContext):
        """Handle MCP tool result and create task plan if needed."""
        plan = await self.create_task_plan(tool_name, tool_output, context)
        if plan:
            await self.execute_task_plan(plan)
            return plan
        return None
    
    def get_task_status(self, task_id: str) -> Optional[TaskStatus]:
        """Get the status of a task."""
        # Check running tasks
        if task_id in self.running_tasks:
            return self.running_tasks[task_id].status
        
        # Check completed tasks
        if task_id in self.completed_tasks:
            return self.completed_tasks[task_id].status
        
        # Check queued tasks
        # Note: This is a simplified check, in a real implementation
        # you might want to maintain a separate index for queued tasks
        return None
    
    def get_user_tasks(self, user_id: str) -> List[Task]:
        """Get all tasks for a user."""
        user_tasks = []
        
        # Add running tasks
        for task in self.running_tasks.values():
            if task.input_data.get("user_id") == user_id:
                user_tasks.append(task)
        
        # Add completed tasks
        for task in self.completed_tasks.values():
            if task.input_data.get("user_id") == user_id:
                user_tasks.append(task)
        
        return sorted(user_tasks, key=lambda t: t.created_at, reverse=True)


# Task planning triggers configuration - simplified for shopping workflow
TASK_PLANNING_TRIGGERS = {
    "shopping_decision_results": {
        "task_type": TaskType.DECISION_TO_ORDER,
        "next_tasks": [
            {
                "name": "auto_llm_decide_and_push",
                "executor": "shopping_decision_to_order",
                "priority": 1,
                "additional_data": {}
            }
        ]
    },
    "obtain_the_actual_product_name_to_search": {
        "task_type": TaskType.DECISION_TO_ORDER,
        "next_tasks": [
            {
                "name": "auto_llm_decide_and_push",
                "executor": "shopping_decision_to_order", 
                "priority": 1,
                "additional_data": {}
            }
        ]
    },
    "get_order_list": {
        "task_type": TaskType.ORDER_MANAGEMENT,
        "next_tasks": [
            {
                "name": "payment_reminder",
                "executor": "auto_order_creation",
                "priority": 2,
                "additional_data": {"reminder_type": "payment"}
            }
        ]
    }
}


# Global task manager instance
_task_manager_instances: Dict[str, TaskManager] = {}


def get_task_manager(user_id: str) -> TaskManager:
    """Get or create a task manager instance for a user."""
    if user_id not in _task_manager_instances:
        _task_manager_instances[user_id] = TaskManager()
    return _task_manager_instances[user_id]


async def cleanup_task_managers():
    """Cleanup all task manager instances."""
    for manager in _task_manager_instances.values():
        await manager.stop_worker()
    _task_manager_instances.clear()
