"""Routine management and undo tools (Mark-LVII)."""

from __future__ import annotations

from typing import Any, Literal

from ..policy import Tier
from .registry import Args, ToolError, tool


class RoutineCreateArgs(Args):
    name: str
    routine_type: Literal["morning_briefing", "eod_recap", "health_check", "condition_monitor"]
    schedule: str
    config: dict[str, Any] | None = None


@tool(
    "routine_create",
    "Create a scheduled routine: morning_briefing (daily summary), eod_recap (end-of-day wrap-up), "
    "health_check (system monitoring), or condition_monitor (watch for a condition). "
    "Schedule examples: 'daily 08:00', 'every 30m', 'daily 18:00'.",
    RoutineCreateArgs, Tier.T1,
    summary=lambda a: f"Create {a.routine_type} routine '{a.name}' on schedule '{a.schedule}'",
)
async def routine_create(args: RoutineCreateArgs) -> dict[str, Any]:
    from ..tools.context import _hub
    if _hub is None:
        raise ToolError("Reo system hub not available.")
    engine = getattr(_hub, "routines", None)
    if engine is None:
        raise ToolError("Routine engine not initialized.")
    try:
        task_id = engine.create_routine(args.name, args.routine_type, args.schedule, args.config)
    except ValueError as exc:
        raise ToolError(str(exc)) from exc
    return {"task_id": task_id, "name": args.name, "type": args.routine_type, "schedule": args.schedule}


class RoutineListArgs(Args):
    pass


@tool(
    "routine_list",
    "List all active scheduled routines.",
    RoutineListArgs, Tier.T0,
    summary=lambda a: "List active routines",
)
async def routine_list(args: RoutineListArgs) -> dict[str, Any]:
    from ..tools.context import _hub
    if _hub is None:
        raise ToolError("Reo system hub not available.")
    engine = getattr(_hub, "routines", None)
    if engine is None:
        raise ToolError("Routine engine not initialized.")
    routines = engine.list_routines()
    return {"routines": routines, "count": len(routines)}


class RoutineDeleteArgs(Args):
    task_id: str


@tool(
    "routine_delete",
    "Delete a scheduled routine by its task ID.",
    RoutineDeleteArgs, Tier.T1,
    summary=lambda a: f"Delete routine {a.task_id}",
)
async def routine_delete(args: RoutineDeleteArgs) -> dict[str, Any]:
    from ..tools.context import _hub
    if _hub is None:
        raise ToolError("Reo system hub not available.")
    engine = getattr(_hub, "routines", None)
    if engine is None:
        raise ToolError("Routine engine not initialized.")
    removed = engine.delete_routine(args.task_id)
    if not removed:
        raise ToolError(f"Routine {args.task_id} not found.")
    return {"deleted": args.task_id}


class UndoLastArgs(Args):
    pass


@tool(
    "undo_last",
    "Undo the last reversible action (file write, move, copy, clipboard change).",
    UndoLastArgs, Tier.T1,
    summary=lambda a: "Undo last action",
)
async def undo_last(args: UndoLastArgs) -> dict[str, Any]:
    from ..tools.context import _hub
    if _hub is None:
        raise ToolError("Reo system hub not available.")
    undo = getattr(_hub, "undo_stack", None)
    if undo is None:
        raise ToolError("Undo stack not initialized.")
    entry = undo.undo_last()
    if entry is None:
        raise ToolError("Nothing to undo.")
    reverse = entry.reverse_action
    if not reverse:
        raise ToolError("The last action cannot be undone automatically.")

    # Execute the reverse action through the guarded orchestrator path when available
    from .registry import REGISTRY
    rev_tool_name = reverse.get("tool", "")
    rev_tool = REGISTRY.get(rev_tool_name)
    if rev_tool is None:
        return {"undone": entry.tool_name, "reverse_action": reverse,
                "note": f"Reverse tool '{rev_tool_name}' not found. Manual undo needed.",
                "manual": True}
    try:
        orch = getattr(_hub, "orchestrator", None)
        if orch is not None:
            import json
            import uuid
            from ..orchestrator import Run
            from ..providers import ToolCall

            run = Run(uuid.uuid4().hex[:12], await orch.conversation_id(), foreground=False)
            msg_out = await orch._execute(
                run,
                ToolCall(id=f"undo_{uuid.uuid4().hex[:8]}", name=rev_tool_name, args=reverse.get("args", {})),
            )
            payload = json.loads(msg_out["content"])
            if msg_out.get("is_error"):
                return {"undone": entry.tool_name, "error": payload.get("error", "Undo failed."),
                        "reverse_action": reverse, "manual": True}
        else:
            import asyncio
            from .. import policy
            from ..config import TOOL_TIMEOUT_S

            rev_args = rev_tool.validate(reverse.get("args", {}))
            tier, reason = rev_tool.classify_call(rev_args)
            decision = policy.decide(rev_tool.name, tier, reason, tainted=False,
                                     session_grants=set(), sensitive=rev_tool.sensitive)
            if decision.action == "ask":
                return {"undone": entry.tool_name,
                        "error": f"Approval required to undo via {rev_tool.name}.",
                        "reverse_action": reverse, "manual": True}
            await asyncio.wait_for(rev_tool.handler(rev_args), timeout=TOOL_TIMEOUT_S)
        return {"undone": entry.tool_name, "original_args": entry.args,
                "reverse_tool": rev_tool_name, "description": reverse.get("description", ""),
                "success": True}
    except Exception as exc:
        return {"undone": entry.tool_name, "error": f"Undo failed: {exc}",
                "reverse_action": reverse, "manual": True}


class UndoListArgs(Args):
    limit: int = 10


@tool(
    "undo_list",
    "List recent actions that can be undone.",
    UndoListArgs, Tier.T0,
    summary=lambda a: "List undoable actions",
)
async def undo_list(args: UndoListArgs) -> dict[str, Any]:
    from ..tools.context import _hub
    if _hub is None:
        raise ToolError("Reo system hub not available.")
    undo = getattr(_hub, "undo_stack", None)
    if undo is None:
        raise ToolError("Undo stack not initialized.")
    entries = undo.list_undoable(args.limit)
    return {"undoable": entries, "count": len(entries), "can_undo": undo.can_undo()}
