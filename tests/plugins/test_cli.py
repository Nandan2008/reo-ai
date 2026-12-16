"""Tests for the Reo plugin CLI subcommands (list, validate, enable, disable, reload)."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from reo.plugins.__main__ import main


class PluginCliTests(unittest.TestCase):
    def test_list_validate_enable_disable_reload(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            pdir = Path(tmp)
            (pdir / "hello_world.py").write_text(
                'from reo.plugins.api import tool\n'
                'PLUGIN = {"name": "hello_world", "version": "0.1.0", "api": 1, "permissions": []}\n'
                'def setup(ctx):\n'
                '    @tool(name="hello_world.say", description="Say")\n'
                '    def say(text: str = "hi") -> str:\n'
                '        return text\n',
                encoding="utf-8",
            )
            self.assertEqual(main(["--dir", str(pdir), "list"]), 0)
            self.assertEqual(main(["--dir", str(pdir), "validate"]), 0)
            self.assertEqual(main(["--dir", str(pdir), "disable", "hello_world"]), 0)
            self.assertEqual(main(["--dir", str(pdir), "enable", "hello_world"]), 0)
            self.assertEqual(main(["--dir", str(pdir), "reload"]), 0)

            (pdir / "bad.py").write_text("PLUGIN = {}", encoding="utf-8")
            self.assertEqual(main(["--dir", str(pdir), "validate"]), 1)


if __name__ == "__main__":
    unittest.main()
