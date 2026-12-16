"""Unit tests for drop-in plugin discovery, validation, and reload."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from reo.plugins.loader import load_plugins
from reo.plugins.registry import PluginRegistry


class PluginLoaderTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.dir = Path(self._tmp.name)
        self.reg = PluginRegistry()
        self.tool_reg: dict = {}

    def tearDown(self) -> None:
        self.reg.clear(target_registry=self.tool_reg)
        self._tmp.cleanup()

    def test_loads_valid_plugin_and_skips_malformed(self) -> None:
        (self.dir / "alpha.py").write_text(
            'from reo.plugins.api import tool\n'
            'PLUGIN = {"name": "alpha", "version": "0.1.0", "api": 1, "permissions": []}\n'
            'def setup(ctx):\n'
            '    @tool(name="alpha.ping", description="Ping")\n'
            '    def ping() -> str:\n'
            '        return "pong"\n',
            encoding="utf-8",
        )
        (self.dir / "broken.py").write_text("this is not valid python ===", encoding="utf-8")
        (self.dir / "Bad-Name.py").write_text('PLUGIN = {"name": "Bad-Name", "version": "1"}', encoding="utf-8")

        loaded = load_plugins(self.dir, registry=self.reg, target_registry=self.tool_reg)
        self.assertEqual(len(loaded), 1)
        self.assertEqual(loaded[0].manifest.name, "alpha")
        self.assertIn("alpha.ping", self.tool_reg)
        self.assertIn("broken", self.reg.errors)
        self.assertIn("Bad-Name", self.reg.errors)

    def test_rejects_tool_collision_with_builtin(self) -> None:
        self.tool_reg["alpha.ping"] = object()
        (self.dir / "alpha.py").write_text(
            'from reo.plugins.api import tool\n'
            'PLUGIN = {"name": "alpha", "version": "0.1.0", "api": 1, "permissions": []}\n'
            'def setup(ctx):\n'
            '    @tool(name="alpha.ping", description="Ping")\n'
            '    def ping() -> str:\n'
            '        return "pong"\n',
            encoding="utf-8",
        )
        loaded = load_plugins(self.dir, registry=self.reg, target_registry=self.tool_reg)
        self.assertEqual(len(loaded), 0)
        self.assertIn("collision", self.reg.errors["alpha"].lower())


if __name__ == "__main__":
    unittest.main()
