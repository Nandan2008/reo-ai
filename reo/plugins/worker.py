"""JSON-RPC over stdio worker for executing untrusted Reo plugin tools out-of-process."""

from __future__ import annotations

import asyncio
import importlib.util
import inspect
import json
import sys
from pathlib import Path
from typing import Any

from .api import Permission, PluginContext, set_active_context


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    if not args:
        sys.stdout.write(json.dumps({"ok": False, "error": "Missing plugin path"}) + "\n")
        return 1
    plugin_path = Path(args[0])
    req_raw = sys.stdin.readline()
    if not req_raw:
        sys.stdout.write(json.dumps({"ok": False, "error": "Empty request"}) + "\n")
        return 1
    try:
        req = json.loads(req_raw)
        tool_name = str(req["tool"])
        tool_args = dict(req.get("args") or {})
        spec = importlib.util.spec_from_file_location(f"reo_sandbox_{plugin_path.stem}", plugin_path)
        if spec is None or spec.loader is None:
            raise RuntimeError(f"Cannot load {plugin_path}")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        manifest = getattr(mod, "PLUGIN", {})
        perms = frozenset(Permission(str(p)) for p in manifest.get("permissions", []))
        ctx = PluginContext(str(manifest.get("name", plugin_path.stem)), perms)
        set_active_context(ctx)
        try:
            mod.setup(ctx)
        finally:
            set_active_context(None)
        match = next((t for t in ctx.tools if t.name == tool_name), None)
        if match is None:
            raise RuntimeError(f"Tool not found in plugin: {tool_name}")
        res: Any
        if inspect.iscoroutinefunction(match.fn):
            res = asyncio.run(match.fn(**tool_args))
        else:
            res = match.fn(**tool_args)
        sys.stdout.write(json.dumps({"ok": True, "result": res}, default=str) + "\n")
        sys.stdout.flush()
        return 0
    except Exception as exc:
        sys.stdout.write(json.dumps({"ok": False, "error": str(exc)}) + "\n")
        sys.stdout.flush()
        return 1


if __name__ == "__main__":
    sys.exit(main())
