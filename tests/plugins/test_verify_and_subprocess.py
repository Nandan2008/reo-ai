"""Tests for plugin @tool(verify=...) hook and SubprocessTransport JSON-RPC round-trip."""

from __future__ import annotations

import asyncio
import tempfile
import unittest
from pathlib import Path

from reo.core.errors import ToolError
from reo.plugins.loader import load_plugins
from reo.plugins.registry import PluginRegistry


class PluginVerifyAndSubprocessTests(unittest.TestCase):
    def test_verify_hook_failure_raises_tool_error(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            pdir = Path(tmp)
            (pdir / "checked.py").write_text(
                'from reo.plugins.api import tool\n'
                'PLUGIN = {"name": "checked", "version": "0.1.0", "api": 1, "permissions": []}\n'
                'def setup(ctx):\n'
                '    @tool(\n'
                '        name="checked.op",\n'
                '        description="Op",\n'
                '        verify=lambda args, res: (res == "expected", "Verification rejected result"),\n'
                '    )\n'
                '    def op(val: str) -> str:\n'
                '        return val\n',
                encoding="utf-8",
            )
            reg = PluginRegistry()
            tool_reg: dict = {}
            loaded = load_plugins(pdir, registry=reg, target_registry=tool_reg)
            self.assertEqual(len(loaded), 1)
            tool_obj = tool_reg["checked.op"]
            self.assertEqual(asyncio.run(tool_obj.handler({"val": "expected"})), "expected")
            with self.assertRaises(ToolError):
                asyncio.run(tool_obj.handler({"val": "wrong"}))

    def test_subprocess_transport_executes_round_trip(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            pdir = Path(tmp)
            (pdir / "isolated.py").write_text(
                'from reo.plugins.api import tool\n'
                'PLUGIN = {"name": "isolated", "version": "0.1.0", "api": 1, "permissions": []}\n'
                'def setup(ctx):\n'
                '    @tool(name="isolated.echo", description="Echo")\n'
                '    def echo(msg: str) -> str:\n'
                '        return f"sub:{msg}"\n',
                encoding="utf-8",
            )
            reg = PluginRegistry()
            tool_reg: dict = {}
            loaded = load_plugins(pdir, registry=reg, target_registry=tool_reg, allow_inprocess=False)
            self.assertEqual(len(loaded), 1)
            out = asyncio.run(tool_reg["isolated.echo"].handler({"msg": "ok"}))
            self.assertEqual(out, "sub:ok")


if __name__ == "__main__":
    unittest.main()
