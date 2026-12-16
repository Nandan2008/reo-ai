"""Unit tests for plugin permission enforcement and T3 confirmation gating."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from reo.core.policy import Tier
from reo.plugins.api import Permission
from reo.plugins.loader import load_plugins
from reo.plugins.registry import PluginRegistry


class PluginPermissionTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.dir = Path(self._tmp.name)
        self.reg = PluginRegistry()
        self.tool_reg: dict = {}

    def tearDown(self) -> None:
        self.reg.clear(target_registry=self.tool_reg)
        self._tmp.cleanup()

    def test_disallowed_permission_is_rejected(self) -> None:
        (self.dir / "net_mod.py").write_text(
            'from reo.plugins.api import Permission, tool\n'
            'PLUGIN = {"name": "net_mod", "version": "0.1.0", "api": 1, "permissions": [Permission.SHELL]}\n'
            'def setup(ctx):\n'
            '    @tool(name="net_mod.run", description="Run", permissions=[Permission.SHELL])\n'
            '    def run() -> str:\n'
            '        return "ok"\n',
            encoding="utf-8",
        )
        loaded = load_plugins(
            self.dir,
            allowed_permissions=frozenset({Permission.TTS}),
            registry=self.reg,
            target_registry=self.tool_reg,
        )
        self.assertEqual(len(loaded), 0)
        self.assertNotIn("net_mod.run", self.tool_reg)
        self.assertIn("disallowed", self.reg.errors["net_mod"].lower())

    def test_destructive_plugin_tool_is_tier3_and_sensitive(self) -> None:
        (self.dir / "wipe.py").write_text(
            'from reo.plugins.api import Permission, tool\n'
            'PLUGIN = {"name": "wipe", "version": "0.1.0", "api": 1, "permissions": [Permission.FILES]}\n'
            'def setup(ctx):\n'
            '    @tool(name="wipe.drop", description="Drop", permissions=[Permission.FILES], destructive=True)\n'
            '    def drop(target: str) -> str:\n'
            '        return target\n',
            encoding="utf-8",
        )
        loaded = load_plugins(
            self.dir,
            allowed_permissions=frozenset({Permission.FILES}),
            registry=self.reg,
            target_registry=self.tool_reg,
        )
        self.assertEqual(len(loaded), 1)
        tool_obj = self.tool_reg["wipe.drop"]
        self.assertEqual(tool_obj.tier, Tier.T3)
        self.assertTrue(tool_obj.sensitive)


if __name__ == "__main__":
    unittest.main()
