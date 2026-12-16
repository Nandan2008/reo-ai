"""Subprocess JSON-RPC over stdio transport for untrusted Reo plugins."""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path
from typing import Any

from ..core.errors import ToolError


class SubprocessTransport:
    """Runs a plugin tool call in an isolated Python subprocess via stdio JSON-RPC."""

    def __init__(self, plugin_path: Path, timeout_s: float = 15.0) -> None:
        self.plugin_path = plugin_path
        self.timeout_s = timeout_s

    async def call(self, tool_name: str, args: dict[str, Any]) -> Any:
        proc = await asyncio.create_subprocess_exec(
            sys.executable, "-m", "reo.plugins.worker", str(self.plugin_path),
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        payload = (json.dumps({"tool": tool_name, "args": args}) + "\n").encode("utf-8")
        try:
            stdout, stderr = await asyncio.wait_for(proc.communicate(payload), timeout=self.timeout_s)
        except TimeoutError as exc:
            proc.kill()
            raise ToolError(f"Plugin tool {tool_name} timed out") from exc

        line = stdout.decode("utf-8", errors="replace").strip().splitlines()[-1] if stdout else ""
        if not line:
            err = stderr.decode("utf-8", errors="replace").strip()
            raise ToolError(f"Plugin subprocess failed for {tool_name}: {err or 'no output'}")
        data = json.loads(line)
        if not data.get("ok"):
            raise ToolError(str(data.get("error") or "Plugin execution failed"))
        return data.get("result")
