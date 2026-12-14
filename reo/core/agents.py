"""Background sub-agents with a task board (idea 64, 65).

An agent is a long-running background task that uses the model and tools to accomplish a goal.
Agents run as asyncio tasks, report progress, and can be paused/cancelled.

Also covers plan mode (idea 65): show a plan, let the user edit, then execute.
"""

from __future__ import annotations

import asyncio
import logging
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from .secrets import redact

log = logging.getLogger(__name__)


@dataclass
class AgentTask:
    id: str
    name: str
    goal: str
    status: str = "pending"  # pending | running | paused | done | failed | cancelled
    progress: float = 0.0
    steps: list[dict[str, Any]] = field(default_factory=list)
    result: Any = None
    error: str = ""
    max_steps: int = 10
    max_runtime_s: float = 120.0
    created_at: str = ""
    started_at: str = ""
    finished_at: str = ""

    def to_json(self) -> dict[str, Any]:
        return {
            "id": self.id, "name": self.name, "goal": self.goal, "status": self.status,
            "progress": self.progress, "steps": self.steps, "result": self.result,
            "error": self.error, "max_steps": self.max_steps, "max_runtime_s": self.max_runtime_s,
            "created_at": self.created_at,
            "started_at": self.started_at, "finished_at": self.finished_at,
        }


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


AgentRunner = Callable[[AgentTask, Callable[[str, float], Awaitable[None]]], Awaitable[Any]]


class AgentManager:
    """Manages background sub-agents."""

    def __init__(self, on_update: Callable[[], Awaitable[None]] | None = None) -> None:
        self._tasks: dict[str, AgentTask] = {}
        self._asyncio_tasks: dict[str, asyncio.Task[None]] = {}
        self._cancel_events: dict[str, asyncio.Event] = {}
        self._runners: dict[str, AgentRunner] = {}
        self._on_update = on_update

    def register_runner(self, name: str, runner: AgentRunner) -> None:
        self._runners[name] = runner

    def cancel_event(self, task_id: str) -> asyncio.Event | None:
        return self._cancel_events.get(task_id)

    def create(
        self,
        name: str,
        goal: str,
        runner_name: str = "default",
        *,
        max_steps: int = 10,
        max_runtime_s: float = 120.0,
    ) -> str:
        tid = uuid.uuid4().hex[:12]
        task = AgentTask(
            id=tid,
            name=name,
            goal=goal,
            max_steps=max(1, int(max_steps)),
            max_runtime_s=max(0.1, float(max_runtime_s)),
            created_at=_now(),
        )
        self._tasks[tid] = task
        self._cancel_events[tid] = asyncio.Event()
        return tid

    async def start(self, task_id: str, runner: AgentRunner | None = None) -> bool:
        task = self._tasks.get(task_id)
        if not task or task.status == "running":
            return False
        task.status = "running"
        task.started_at = _now()
        self._cancel_events.setdefault(task_id, asyncio.Event()).clear()
        run_fn = runner or self._runners.get("default")
        if not run_fn:
            task.status = "failed"
            task.error = "no runner registered"
            task.finished_at = _now()
            return False
        self._asyncio_tasks[task_id] = asyncio.create_task(self._run(task, run_fn))
        return True

    async def wait(self, task_id: str, timeout: float | None = None) -> dict[str, Any] | None:
        at = self._asyncio_tasks.get(task_id)
        if at is not None:
            try:
                if timeout is not None:
                    await asyncio.wait_for(asyncio.shield(at), timeout=timeout)
                else:
                    await at
            except (TimeoutError, asyncio.CancelledError):
                await self.cancel(task_id)
                raise
        return self.get(task_id)

    async def _run(self, task: AgentTask, runner: AgentRunner) -> None:
        async def report(step: str, progress: float) -> None:
            task.steps.append({"step": step, "at": _now()})
            task.progress = min(progress, 1.0)
            if self._on_update:
                await self._on_update()

        try:
            task.result = await runner(task, report)
            task.status = "done"
            task.progress = 1.0
        except asyncio.CancelledError:
            task.status = "cancelled"
        except Exception as exc:
            task.status = "failed"
            task.error = str(exc)[:500]
            log.exception("agent %s failed", task.name)
        task.finished_at = _now()
        if self._on_update:
            await self._on_update()

    async def cancel(self, task_id: str) -> bool:
        ev = self._cancel_events.get(task_id)
        if ev is not None:
            ev.set()
        at = self._asyncio_tasks.get(task_id)
        if at and not at.done():
            at.cancel()
            try:
                await at
            except asyncio.CancelledError:
                pass
            return True
        task = self._tasks.get(task_id)
        if task and task.status in ("pending", "paused"):
            task.status = "cancelled"
            task.finished_at = _now()
            return True
        return False

    def list_tasks(self, status: str | None = None) -> list[dict[str, Any]]:
        tasks = self._tasks.values()
        if status:
            tasks = [t for t in tasks if t.status == status]
        return [t.to_json() for t in sorted(tasks, key=lambda t: t.created_at, reverse=True)]

    def get(self, task_id: str) -> dict[str, Any] | None:
        task = self._tasks.get(task_id)
        return task.to_json() if task else None

    async def cleanup(self, max_done: int = 50) -> None:
        done = [t for t in self._tasks.values() if t.status in ("done", "failed", "cancelled")]
        done.sort(key=lambda t: t.finished_at)
        for task in done[:-max_done]:
            self._tasks.pop(task.id, None)
            self._asyncio_tasks.pop(task.id, None)


@dataclass
class Plan:
    """A plan the user can review and edit before execution (idea 65)."""
    id: str
    title: str
    steps: list[dict[str, Any]]
    status: str = "draft"  # draft | approved | executing | done | cancelled
    current_step: int = 0

    def to_json(self) -> dict[str, Any]:
        return {"id": self.id, "title": self.title, "steps": self.steps,
                "status": self.status, "current_step": self.current_step}


PlanExecutor = Callable[[str, Plan, dict[str, Any]], Awaitable[Any]]
PlanVerifier = Callable[[str, Any, Plan, dict[str, Any]], Awaitable[Any]]


def _result_looks_failed(raw_result: Any) -> tuple[bool, str]:
    if raw_result is None:
        return True, "Step produced no output."
    if isinstance(raw_result, dict):
        if raw_result.get("is_error") or raw_result.get("denied") or raw_result.get("refused_by_policy"):
            return True, str(raw_result.get("error") or "Step action was denied or refused.")
        if raw_result.get("error"):
            return True, str(raw_result["error"])
        return False, ""
    text = str(raw_result).strip()
    if not text:
        return True, "Step produced an empty response."
    low = text.lower()
    if low.startswith(("error:", "failed:", "denied:", "refused:")):
        return True, text[:300]
    return False, ""


class PlanManager:
    def __init__(
        self,
        executor: PlanExecutor | None = None,
        verifier: PlanVerifier | None = None,
    ) -> None:
        self._plans: dict[str, Plan] = {}
        self._executor = executor
        self._verifier = verifier

    def set_handlers(self, executor: PlanExecutor | None, verifier: PlanVerifier | None = None) -> None:
        self._executor = executor
        self._verifier = verifier

    def create(self, title: str, steps: list[str]) -> str:
        pid = uuid.uuid4().hex[:12]
        plan_steps = [
            {
                "index": i,
                "description": s,
                "status": "pending",
                "result": None,
                "verified": False,
                "evidence": "",
            }
            for i, s in enumerate(steps)
        ]
        self._plans[pid] = Plan(id=pid, title=title, steps=plan_steps)
        return pid

    def approve(self, plan_id: str) -> bool:
        plan = self._plans.get(plan_id)
        if plan and plan.status == "draft":
            plan.status = "approved"
            return True
        return False

    def cancel(self, plan_id: str) -> bool:
        plan = self._plans.get(plan_id)
        if not plan or plan.status in ("done", "cancelled"):
            return False
        plan.status = "cancelled"
        for step in plan.steps[plan.current_step:]:
            if step["status"] in ("pending", "running"):
                step["status"] = "cancelled"
        return True

    async def advance(
        self,
        plan_id: str,
        executor: PlanExecutor | None = None,
        verifier: PlanVerifier | None = None,
    ) -> dict[str, Any] | None:
        """Execute the current step's described action and mark complete only after verification."""
        plan = self._plans.get(plan_id)
        if not plan or plan.status not in ("approved", "executing"):
            return None
        if plan.current_step >= len(plan.steps):
            plan.status = "done"
            return plan.to_json()

        step = plan.steps[plan.current_step]
        exec_fn = executor or self._executor
        verify_fn = verifier or self._verifier
        if exec_fn is None:
            step["status"] = "failed"
            step["verified"] = False
            step["evidence"] = "No step executor configured; step was not run."
            plan.status = "failed"
            return plan.to_json()

        plan.status = "executing"
        step["status"] = "running"
        try:
            raw_result = await exec_fn(step["description"], plan, step)
        except asyncio.CancelledError:
            step["status"] = "cancelled"
            step["verified"] = False
            step["evidence"] = "Step cancelled."
            plan.status = "cancelled"
            raise
        except Exception as exc:
            step["status"] = "failed"
            step["verified"] = False
            step["evidence"] = f"{type(exc).__name__}: {exc}"[:300]
            plan.status = "failed"
            return plan.to_json()

        failed, err_reason = _result_looks_failed(raw_result)
        verified = not failed
        evidence = err_reason if failed else "Execution completed."

        if verified and verify_fn is not None:
            try:
                v_out = await verify_fn(step["description"], raw_result, plan, step)
                if isinstance(v_out, tuple):
                    verified, evidence = bool(v_out[0]), str(v_out[1])
                elif hasattr(v_out, "verified"):
                    verified = bool(v_out.verified)
                    evidence = str(getattr(v_out, "evidence", "") or evidence)
                else:
                    verified = bool(v_out)
            except Exception as exc:
                verified = False
                evidence = f"Verification error: {exc}"[:300]

        step["result"] = raw_result
        step["verified"] = verified
        step["evidence"] = evidence
        if verified:
            log.info("plan verification: plan=%s step=%d verified=True evidence=%s",
                     plan_id, plan.current_step + 1, redact(str(evidence))[:200])
            step["status"] = "done"
            plan.current_step += 1
            if plan.current_step >= len(plan.steps):
                plan.status = "done"
        else:
            log.warning("plan verification failed: plan=%s step=%d verified=False evidence=%s",
                        plan_id, plan.current_step + 1, redact(str(evidence))[:200])
            step["status"] = "failed"
            plan.status = "failed"
        return plan.to_json()

    def get(self, plan_id: str) -> dict[str, Any] | None:
        plan = self._plans.get(plan_id)
        return plan.to_json() if plan else None

    def list_plans(self) -> list[dict[str, Any]]:
        return [p.to_json() for p in self._plans.values()]
