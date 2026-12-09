"""Reo Agentic Runtime: Structured planning, self-reflection, and background autonomous goals.

Transforms Reo from a reactive single-turn loop into an autonomous agent that:
1. Decomposes multi-step tasks into visible ordered plan steps with live status.
2. Monitors tool outcomes for failures/loops and injects concise reflection hints.
3. Executes long-horizon goals asynchronously on a dedicated Brain without blocking voice/HUD.
4. Streams live phase, plan, reflections, and background goal status to the HUD cockpit.
"""
from __future__ import annotations

import json
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Callable

GOALS_PATH = Path(__file__).resolve().parent.parent / "agent_goals.json"

_FAILURE_MARKERS = (
    "failed:",
    "execution failed:",
    "execution exception:",
    "unknown tool",
    "could not find ",
    "could not ",
    "file not found:",
    "error:",
    "timeout",
    "refused ",
)


def looks_like_failure(result: str) -> bool:
    """Detect whether a tool output indicates failure or blocked execution."""
    low = (result or "").strip().lower()
    if not low:
        return True
    return any(marker in low for marker in _FAILURE_MARKERS)


class AgentRuntime:
    """Thread-safe live agent state + autonomous background goal orchestrator."""

    def __init__(self, path: Path | str = GOALS_PATH):
        self.path = Path(path)
        self._lock = threading.RLock()
        self.phase: str = "idle"
        self.objective: str = ""
        self.plan: list[dict[str, str]] = []
        self.reflections: list[str] = []
        self.trace: list[dict[str, Any]] = []
        self.goals: dict[str, dict[str, Any]] = self._load_goals()
        self._cancel_flags: dict[str, threading.Event] = {}
        self._on_goal_done: Callable[[dict[str, Any]], None] | None = None

    def _load_goals(self) -> dict[str, dict[str, Any]]:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        if not isinstance(raw, list):
            return {}
        loaded: dict[str, dict[str, Any]] = {}
        for item in raw[-20:]:
            if not isinstance(item, dict) or not item.get("id"):
                continue
            g = dict(item)
            if g.get("status") in ("running", "cancelling"):
                g["status"] = "interrupted"
            loaded[str(g["id"])] = g
        return loaded

    def _save_goals(self) -> None:
        if self.path == GOALS_PATH:
            # Guard unit tests that instantiate AgentRuntime without custom path? No, default uses GOALS_PATH;
            pass
        try:
            recent = list(self.goals.values())[-20:]
            self.path.write_text(json.dumps(recent, indent=2), encoding="utf-8")
        except OSError as e:
            print(f"  [agent] could not save goals: {e}")

    def set_goal_callback(self, cb: Callable[[dict[str, Any]], None] | None) -> None:
        with self._lock:
            self._on_goal_done = cb

    def set_phase(self, phase: str, objective: str = "") -> None:
        with self._lock:
            self.phase = phase
            if objective:
                self.objective = objective[:180]
            self._record("phase", f"{phase.upper()}" + (f": {self.objective}" if objective else ""))

    def set_plan(self, objective: str, steps: list[str]) -> str:
        clean_steps = [
            {"title": " ".join(str(s).split()).strip()[:100], "status": "pending"}
            for s in (steps or [])
            if str(s).strip()
        ]
        if not clean_steps:
            return "Provide at least one plan step."
        clean_steps[0]["status"] = "in_progress"
        with self._lock:
            self.objective = " ".join((objective or self.objective).split())[:180]
            self.plan = clean_steps[:10]
            self.phase = "executing"
            self._record("plan", f"Planned {len(self.plan)} steps for: {self.objective}")
        return f"Plan recorded with {len(self.plan)} step(s); starting step 1: {self.plan[0]['title']}."

    def update_step(self, step_index: int = 0, status: str = "done", note: str = "") -> str:
        valid = {"pending", "in_progress", "done", "failed", "skipped"}
        st = status.strip().lower() if status else "done"
        if st not in valid:
            st = "done"
        with self._lock:
            if not self.plan:
                if note:
                    self.record_reflection(note)
                return "No active plan steps; recorded note."
            idx = max(0, min(len(self.plan) - 1, int(step_index)))
            self.plan[idx]["status"] = st
            # Auto-advance next pending step when marking current done
            if st == "done" and idx + 1 < len(self.plan) and self.plan[idx + 1]["status"] == "pending":
                self.plan[idx + 1]["status"] = "in_progress"
            if note:
                self.reflections.append(note[:220])
                del self.reflections[:-20]
            self._record("step", f"Step {idx + 1} [{st}]: {self.plan[idx]['title']}")
        return f"Step {idx + 1} marked {st}."

    def record_reflection(self, message: str) -> None:
        clean = " ".join(str(message).split())[:220]
        if not clean:
            return
        with self._lock:
            self.reflections.append(clean)
            del self.reflections[:-20]
            self._record("reflect", clean)

    def record_tool(self, name: str, args: dict, ok: bool, summary: str = "") -> None:
        with self._lock:
            self._record(
                "tool_ok" if ok else "tool_err",
                f"{name}({', '.join(f'{k}={str(v)[:24]}' for k, v in (args or {}).items())}) -> {str(summary)[:100]}",
            )

    def _record(self, kind: str, text: str) -> None:
        self.trace.append({
            "time": time.strftime("%H:%M:%S"),
            "kind": kind,
            "text": text[:260],
        })
        if len(self.trace) > 50:
            self.trace.pop(0)

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "phase": self.phase,
                "objective": self.objective,
                "plan": [dict(s) for s in self.plan],
                "reflections": list(self.reflections[-8:]),
                "trace": list(reversed(self.trace[-25:])),
                "goals": [
                    {k: v for k, v in g.items()}
                    for g in reversed(list(self.goals.values())[-10:])
                ],
            }

    # --- Autonomous Background Goal Execution -----------------------------

    def start_goal(
        self,
        objective: str,
        brain_factory: Callable[[], Any] | None = None,
        max_steps: int = 18,
        budget_seconds: float = 90.0,
    ) -> dict[str, Any]:
        clean_obj = " ".join((objective or "").split()).strip()
        if not clean_obj:
            raise ValueError("Provide a clear objective for the autonomous goal.")

        gid = uuid.uuid4().hex[:6]
        cancel_ev = threading.Event()
        entry = {
            "id": gid,
            "objective": clean_obj[:200],
            "status": "running",
            "started_at": time.strftime("%H:%M:%S"),
            "finished_at": "",
            "result": "",
            "steps_done": 0,
        }
        with self._lock:
            self.goals[gid] = entry
            self._cancel_flags[gid] = cancel_ev
            self.set_phase("planning", clean_obj)
            self._record("goal", f"Launched autonomous goal #{gid}: {clean_obj}")
            self._save_goals()
            initial_snapshot = dict(entry)

        def _worker() -> None:
            try:
                if brain_factory is not None:
                    worker_brain = brain_factory()
                else:
                    from .brain import Brain
                    worker_brain = Brain()

                prompt = (
                    f"[AUTONOMOUS BACKGROUND GOAL #{gid}] Complete this goal end-to-end: {clean_obj}. "
                    "First plan your steps via agent_task(action='plan', ...), execute tools cleanly, "
                    "verify outcomes before finishing, and return a clear 1-2 sentence summary."
                )
                reply = worker_brain.think(
                    prompt,
                    max_steps=max_steps,
                    budget_seconds=budget_seconds,
                    cancel_event=cancel_ev,
                )
                status = "cancelled" if cancel_ev.is_set() else "completed"
                with self._lock:
                    entry["status"] = status
                    entry["finished_at"] = time.strftime("%H:%M:%S")
                    entry["result"] = str(reply)[:400]
                    self.phase = "idle"
                    self._record("goal_done", f"Goal #{gid} {status}: {entry['result'][:140]}")
                    self._save_goals()
                    cb = self._on_goal_done
            except Exception as e:
                with self._lock:
                    entry["status"] = "failed"
                    entry["finished_at"] = time.strftime("%H:%M:%S")
                    entry["result"] = f"{type(e).__name__}: {e}"[:300]
                    self.phase = "error"
                    self._record("goal_err", f"Goal #{gid} failed: {entry['result']}")
                    self._save_goals()
                    cb = self._on_goal_done

            if cb is not None:
                try:
                    cb(dict(entry))
                except Exception:
                    pass
            else:
                try:
                    from .workflows import _notify_windows
                    _notify_windows(f"Reo Goal #{gid} {entry['status']}", entry["result"][:180])
                except Exception:
                    pass

        threading.Thread(target=_worker, daemon=True, name=f"reo-goal-{gid}").start()
        return initial_snapshot

    def cancel_goal(self, goal_id: str = "") -> str:
        target = (goal_id or "").strip().lower()
        with self._lock:
            cancelled = []
            for gid, g in self.goals.items():
                if g["status"] != "running":
                    continue
                if not target or target == "all" or gid.lower() == target or target in g["objective"].lower():
                    ev = self._cancel_flags.get(gid)
                    if ev is not None:
                        ev.set()
                    g["status"] = "cancelling"
                    cancelled.append(gid)
            if not cancelled:
                return "No running autonomous goals to cancel."
            self._record("goal_cancel", f"Cancellation requested for: {', '.join(cancelled)}")
            return f"Stopping autonomous goal(s): {', '.join(cancelled)}."

    def list_goals(self) -> list[dict[str, Any]]:
        with self._lock:
            return [dict(g) for g in reversed(list(self.goals.values())[-10:])]


runtime = AgentRuntime()
