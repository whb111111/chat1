Below is a pragmatic modularization and session-safe plan aligned with chainlit_task.md, plus minimal code changes to task_manager.py and executors.py to support a Chainlit TaskList per session and clean UI notifications.

Plan

- Separate UI concerns into a dedicated Chainlit UI helper module.
  - Manage a per-session TaskList via cl.user_session (no globals).
  - Add tasks to the TaskList when a plan is created.
  - Post lightweight progress notifications (start/complete/fail) for each task.
- Keep TaskManager core logic independent from Chainlit.
  - Call UI hooks conditionally (only if Chainlit is available), so headless runs don’t break.
  - Replace the inline message streaming in execute_task_plan with UI module hooks.
- Session-scoped TaskManager
  - Prefer storing TaskManager in cl.user_session when running under Chainlit; otherwise fall back to the existing global registry.
- Keep executors focused on business logic.
  - Optional: send short user-facing messages on key milestones (safe try/except around Chainlit).
  - Avoid tight coupling (no direct UI mutation logic inside executors).

New file: Chainlit UI session helpers

- Purpose: Session-level TaskList creation, task presentation, and status notifications.
- Non-invasive: If not in Chainlit context, functions no-op.

```python
from typing import Dict, Any
import datetime

try:
    import chainlit as cl  # type: ignore
except Exception:
    cl = None  # type: ignore


SESSION_KEYS = {
    "task_list": "task_list",
    "task_map": "task_map",  # backend task_id -> simple title
}


def in_chainlit() -> bool:
    return cl is not None


def _get_title_for_task(executor_name: str, fallback_task_id: str) -> str:
    # Map executors to user-facing titles; adjust as needed
    mapping = {
        "shopping_decision_to_order": "智能选品决策",
        "auto_order_creation": "自动下单/提醒",
    }
    return mapping.get(executor_name, fallback_task_id)


async def ensure_task_list():
    if not in_chainlit():
        return
    tl = cl.user_session.get(SESSION_KEYS["task_list"])
    if not tl:
        tl = cl.TaskList()
        tl.status = "准备执行任务..."
        cl.user_session.set(SESSION_KEYS["task_list"], tl)
        cl.user_session.set(SESSION_KEYS["task_map"], {})  # type: ignore
        await tl.send()


async def on_plan_created(plan):
    if not in_chainlit():
        return
    await ensure_task_list()
    tl = cl.user_session.get(SESSION_KEYS["task_list"])
    task_map: Dict[str, str] = cl.user_session.get(SESSION_KEYS["task_map"]) or {}

    # Add tasks (once) with readable titles
    for t in plan.tasks:
        title = _get_title_for_task(t.executor_name, t.task_id)
        task_map[t.task_id] = title
        try:
            await tl.add_task(cl.Task(title=title))  # type: ignore
        except Exception:
            # Fallback: message if TaskList add fails
            await cl.Message(content=f"即将执行任务: {title}").send()

    cl.user_session.set(SESSION_KEYS["task_map"], task_map)


async def on_task_started(task_id: str):
    if not in_chainlit():
        return
    task_map: Dict[str, str] = cl.user_session.get(SESSION_KEYS["task_map"]) or {}
    title = task_map.get(task_id, task_id)
    try:
        await cl.Message(content=f"⏳ 开始执行: {title}").send()
    except Exception:
        pass


async def on_task_completed(task_id: str, success: bool, error: str | None = None, result: Dict[str, Any] | None = None):
    if not in_chainlit():
        return
    task_map: Dict[str, str] = cl.user_session.get(SESSION_KEYS["task_map"]) or {}
    title = task_map.get(task_id, task_id)

    if success:
        msg = f"✅ 完成: {title}"
        if result and result.get("message"):
            msg += f" - {result.get('message')}"
    else:
        msg = f"❌ 失败: {title}"
        if error:
            msg += f" - {error}"

    try:
        await cl.Message(content=msg).send()
    except Exception:
        pass
```

Changes: task_manager.py

- Remove the inline UI streaming block in execute_task_plan.
- Add Chainlit hooks for plan creation and task lifecycle events.
- Prefer session-scoped TaskManager when Chainlit is present.

```python
# ...existing code...
from typing import Any, Dict, List, Optional
from log import logger
# ...existing code...

class TaskManager:
    """Task planning and execution manager for automatic shopping workflow."""
    # ...existing code...

    async def _execute_task(self, task: Task):
        """Execute a single task."""
        try:
            task.status = TaskStatus.RUNNING
            task.started_at = time.time()
            self.running_tasks[task.task_id] = task

            # NEW: UI notify started
            try:
                from .ui.chainlit_ui import on_task_started
                await on_task_started(task.task_id)
            except Exception:
                pass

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

            # NEW: UI notify completed
            try:
                from .ui.chainlit_ui import on_task_completed
                await on_task_completed(
                    task.task_id,
                    success=(task.status == TaskStatus.COMPLETED),
                    error=task.error,
                    result=task.result,
                )
            except Exception:
                pass

        except Exception as e:
            task.status = TaskStatus.FAILED
            task.error = str(e)
            task.completed_at = time.time()

            self.running_tasks.pop(task.task_id, None)
            self.completed_tasks[task.task_id] = task

            logger.error(f"Task failed: {task.task_id} - Error: {e}")

            # NEW: UI notify failed
            try:
                from .ui.chainlit_ui import on_task_completed
                await on_task_completed(task.task_id, success=False, error=str(e))
            except Exception:
                pass

    async def execute_task_plan(self, plan: TaskPlan):
        """Execute a task plan."""
        plan.status = TaskStatus.RUNNING

        # REPLACED: Inline message streaming -> UI helper
        try:
            from .ui.chainlit_ui import on_plan_created
            await on_plan_created(plan)
        except Exception:
            # Headless / non-Chainlit environment
            pass

        # Enqueue after notification
        for task in plan.tasks:
            await self.task_queue.enqueue(task)
            logger.info(f"Enqueued task: {task.task_id}")

        # Start worker if not running
        await self.start_worker()
# ...existing code...

# Global task manager instance
_task_manager_instances: Dict[str, TaskManager] = {}

def get_task_manager(user_id: str) -> TaskManager:
    """Get or create a task manager instance, preferring session storage under Chainlit."""
    # NEW: prefer Chainlit session-scoped manager
    try:
        import chainlit as cl  # type: ignore
        tm = cl.user_session.get("task_manager")
        if not tm:
            tm = TaskManager()
            cl.user_session.set("task_manager", tm)
        return tm
    except Exception:
        # Fallback to global registry (non-Chainlit contexts)
        if user_id not in _task_manager_instances:
            _task_manager_instances[user_id] = TaskManager()
        return _task_manager_instances[user_id]
# ...existing code...
```

Changes: executors.py

- Keep logic intact.
- Add optional short messages to users for better feedback (safe if Chainlit isn’t present).
- No tight coupling to UI state.

```python
# ...existing code...
class ShoppingDecisionExecutor(TaskExecutor):
    """Executor for shopping decision (first stage)."""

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

            await auto_llm_decide_and_push(user_id, user_query, products)

            # NEW: best-effort user feedback
            try:
                import chainlit as cl  # type: ignore
                await cl.Message(content="🧠 已完成智能选品决策，等待自动下单任务。").send()
            except Exception:
                pass

            return TaskResult(
                task_id=task.task_id,
                status=TaskStatus.COMPLETED,
                result={
                    "message": "Shopping decision completed; waiting for dependent auto order task",
                    "products_count": len(products) if products else 0,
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
    """Executor for automatic order creation (second stage)."""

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
                result = await self._handle_payment_reminder(user_id, task.input_data)
            else:
                # Attempt to fetch the last decision (chosen product) from Chainlit user session
                try:
                    import chainlit as cl  # type: ignore
                    last_decision = cl.user_session.get("last_decision") if cl else None
                except Exception:
                    last_decision = None
                chosen_product = None
                if last_decision and last_decision.get("chosen_id"):
                    # Reconstruct minimal 'chosen' dict from provided tool_output list
                    products = task.input_data.get("tool_output") or []
                    if isinstance(products, dict) and "items" in products:
                        products = products["items"]
                    for p in products or []:
                        if str(p.get("id")) == str(last_decision.get("chosen_id")):
                            chosen_product = p
                            break
                if not chosen_product:
                    # Fallback: first product
                    products = task.input_data.get("tool_output") or []
                    if isinstance(products, dict) and "items" in products:
                        products = products["items"]
                    if products:
                        chosen_product = products[0]
                if chosen_product:
                    try:
                        chosen_address = task.input_data["tool_output"].get("user_select_address_info") or {}
                        await auto_create_order_and_push(user_id, chosen_product, chosen_address)
                        # NEW: feedback
                        try:
                            import chainlit as cl  # type: ignore
                            await cl.Message(content="🛒 已自动创建订单（若需要，稍后将提醒支付）。").send()
                        except Exception:
                            pass
                    except Exception as e:
                        logger.error(f"auto_create_order_and_push failed: {e}")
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
# ...existing code...
```

Why this fits chainlit_task.md

- Modularization: UI logic is extracted to one file and can be reused; core task planning/execution remains isolated.
- Session-level storage: TaskList and per-task mapping are stored in cl.user_session to support concurrent users and avoid globals, per the doc recommendations.
- Optional steps: You can later convert executor internals to @cl.step tools if desired without changing TaskManager’s core APIs.

Next

- Do you want the TaskList to show Chinese titles like “智能选品决策/自动下单/提醒” as above?
- If yes, I’ll finalize the title mapping and, if needed, add per-task status updates inside the TaskList (instead of simple messages).
