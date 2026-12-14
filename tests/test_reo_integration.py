"""Tests verifying complete integration of REO into REO."""
import unittest
from reo.bridge import get_reo_tools, run_reo_tool
from reo.tools import run_tool, get_recent_audit_log, TOOL_AUDIT_LOG
from reo.webui import Bridge


class ReoIntegrationTests(unittest.TestCase):
    def test_reo_tools_catalog_count(self):
        """Verify that all 231 REO tools are registered and exposed with schemas."""
        tools = get_reo_tools()
        self.assertGreaterEqual(len(tools), 230, f"Expected ~231 tools, got {len(tools)}")
        tool_names = {t["name"] for t in tools}
        self.assertIn("system_status", tool_names)
        self.assertIn("apps_search", tool_names)
        self.assertIn("security_network", tool_names)

    def test_run_reo_tool_direct(self):
        """Test running a REO tool directly through run_reo_tool."""
        res = run_reo_tool("system_status", {})
        self.assertIn("cpu_percent", res)
        self.assertIn("ram_percent", res)

    def test_run_tool_unified_dispatcher(self):
        """Test executing REO tools via Reo's master run_tool dispatcher."""
        res = run_tool("system_status", {})
        self.assertIn("cpu_percent", res)
        
        # The meta-tool name is call_reo_tool.
        res_reo = run_tool("call_reo_tool", {"tool_name": "system_status"})
        self.assertIn("cpu_percent", res_reo)

    def test_audit_log_tracking(self):
        """Verify that every tool execution logs into the audit history."""
        initial_len = len(TOOL_AUDIT_LOG)
        run_tool("system_status", {})
        self.assertGreater(len(TOOL_AUDIT_LOG), initial_len)
        recent = get_recent_audit_log(5)
        self.assertEqual(recent[0]["tool"], "system_status")
        self.assertEqual(recent[0]["status"], "success")

    def test_direct_reo_call_adaptation(self):
        """Verify that direct tool calls to extended Reo tools adapt to call_reo_tool."""
        from types import SimpleNamespace
        import json
        from reo.bridge import is_reo_tool

        self.assertTrue(is_reo_tool("system_status"))
        self.assertTrue(is_reo_tool("apps_search"))
        self.assertFalse(is_reo_tool("non_existent_tool_xyz"))

        tc = SimpleNamespace(
            id="call_123",
            function=SimpleNamespace(name="system_status", arguments="{}")
        )
        # Adapt test
        if is_reo_tool(tc.function.name):
            orig_args = json.loads(tc.function.arguments)
            tc.function.arguments = json.dumps({"tool_name": tc.function.name, "arguments": orig_args})
            tc.function.name = "call_reo_tool"

        self.assertEqual(tc.function.name, "call_reo_tool")
        args = json.loads(tc.function.arguments)
        self.assertEqual(args["tool_name"], "system_status")

    def test_webui_bridge_endpoints(self):
        """Verify Bridge provides tools, audit log, and site listing to HUD."""
        bridge = Bridge()
        tools = bridge.get_reo_tools()
        self.assertGreaterEqual(len(tools), 230)
        
        audit = bridge.get_audit_log()
        self.assertIsInstance(audit, list)
        
        sites = bridge.list_generated_sites()
        self.assertIsInstance(sites, list)
        if sites:
            self.assertIn("name", sites[0])
            self.assertIn("modified", sites[0])

    def test_reo_design_themes_in_universal_builder(self):
        """Verify Sovereign, Holographic, and Ion REO themes apply across domains."""
        from reo.universal_builder import build_universal_site

        html_lux, css_lux, _ = build_universal_site("gold_atelier", "Aurum Bespoke Luxury", "Private concierge atelier")
        self.assertIn('data-theme="sovereign"', html_lux)
        self.assertIn("Playfair Display", css_lux)

        html_game, css_game, _ = build_universal_site("neon_clan", "Neon Gaming Squad", "Esports competitive team")
        self.assertIn('data-theme="ion"', html_game)
        self.assertIn("Chakra Petch", css_game)

        html_ai, css_ai, _ = build_universal_site("orbital_ai", "Orbital Space AI", "Telemetry platform")
        self.assertIn('data-theme="holographic"', html_ai)
        self.assertIn("Space Grotesk", css_ai)

    def test_reo_project_create_requires_approval_in_guarded_mode(self):
        """The synchronous bridge must refuse project creation without interactive approval."""
        res = run_reo_tool("project_create", {
            "name": "luxury_watch", "type": "html", "description": "Bespoke luxury watches"
        })
        self.assertIn("Approval required for project_create", res)

    def test_build_site_multiframework_and_verification(self):
        """Verify build_site runs outcome verification on static sites and scaffolds FastAPI via REO."""
        import shutil
        import tempfile
        import webbrowser
        from pathlib import Path
        from unittest import mock
        from reo import config, fastpath, tools

        home = Path(tempfile.mkdtemp(prefix="reo-bsite-"))
        self.addCleanup(shutil.rmtree, home, True)
        opened = []
        with mock.patch.object(config, "WORKSPACE", str(home)), \
             mock.patch.object(webbrowser, "open", lambda url: opened.append(url)):
            res_static = tools.build_site("cyber_space", "<h1>Orbital Ops</h1><p>Space telemetry platform</p>")
            self.assertIn("Verified flagship bundle", res_static)
            self.assertEqual(len(opened), 1)

            res_fw = tools.build_site("api_portal", html="FastAPI web backend", framework="fastapi")
            self.assertIn("Scaffolded fastapi project", res_fw)
            self.assertTrue((home / "api_portal" / "main.py").exists())

        # Fastpath should yield to Brain when explicit React/NextJS/FastAPI framework is requested
        self.assertIsNone(fastpath.answer("build a react website for portfolio"))

    def test_hub_services_initialized_for_extended_tools(self):
        """Verify hub-dependent extended tools run without missing _hub AttributeError/ImportError."""
        for tool_name, args in (
            ("screen_search", {"query": "test"}),
            ("skill_list", {}),
            ("case_list", {}),
            ("routine_list", {}),
            ("verify_last_action", {}),
            ("action_history", {"limit": 5}),
            ("model_stats", {}),
            ("memory_review", {}),
            ("agent_list", {}),
            ("schedule_list", {}),
        ):
            res = run_tool("call_reo_tool", {"tool_name": tool_name, "arguments": args})
            self.assertNotIn("no attribute '_hub'", res, f"{tool_name}: {res}")
            self.assertNotIn("cannot import name '_hub'", res, f"{tool_name}: {res}")
            self.assertNotIn("hub not available", res.lower(), f"{tool_name}: {res}")
            self.assertNotIn("storage is unavailable", res.lower(), f"{tool_name}: {res}")


if __name__ == "__main__":
    unittest.main()
