"""Unit tests for Reo's workflows/timers/routines, grounded click_on, and upgraded HUD Bridge."""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from reo import brain, config, fastpath, tools, vision_engine, webui, workflows


class WorkflowSchedulerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Path(self.tmp.name) / "workflows.json"
        self.sched = workflows.WorkflowScheduler(path=self.store)

    def tearDown(self):
        self.sched.stop()
        self.tmp.cleanup()

    def test_timer_lifecycle_and_due_callback(self):
        item = self.sched.set_timer(60, label="Stretch")
        self.assertEqual(item["label"], "Stretch")
        listed = self.sched.list_timers()
        self.assertEqual(len(listed), 1)
        self.assertEqual(listed[0]["id"], item["id"])

        # Force due and verify callback fires and removes timer
        fired = []
        self.sched._on_trigger = lambda t: fired.append(t["label"])
        self.sched._timers[0]["fire_at"] -= 120
        due = self.sched.check_due()
        self.assertEqual(len(due), 1)
        self.assertEqual(fired, ["Stretch"])
        self.assertEqual(self.sched.list_timers(), [])

    def test_timer_cancel_and_routine_crud(self):
        t = self.sched.set_timer(300, label="Coffee")
        self.assertIn("Cancelled", self.sched.cancel_timer(t["id"]))
        self.assertEqual(self.sched.list_timers(), [])

        msg = self.sched.save_routine("Morning Mode", ["what time is it", "open notepad"])
        self.assertIn("2 step(s)", msg)
        self.assertEqual([r["name"] for r in self.sched.list_routines()], ["morning mode"])

        ran = []
        res = self.sched.run_routine("morning mode", executor=lambda s: ran.append(s) or "OK")
        self.assertEqual(ran, ["what time is it", "open notepad"])
        self.assertIn("Ran routine 'morning mode'", res)

        self.assertIn("Deleted routine", self.sched.delete_routine("morning mode"))
        self.assertEqual(self.sched.list_routines(), [])


class FastpathWorkflowAndClickOnTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.sched = workflows.WorkflowScheduler(path=Path(self.tmp.name) / "wf.json")
        self.patcher = mock.patch.object(workflows, "scheduler", self.sched)
        self.patcher.start()

    def tearDown(self):
        self.patcher.stop()
        self.sched.stop()
        self.tmp.cleanup()

    def test_fastpath_timer_reminder_and_routine(self):
        res1 = fastpath.answer("set a timer for 5 minutes")
        self.assertIn("Timer set for 5m", res1)

        res2 = fastpath.answer("remind me in 10 minutes to check the build")
        self.assertIn("remind you to check the build in 10m", res2)

        listed = fastpath.answer("list my timers")
        self.assertIn("Active timers:", listed)

        cancelled = fastpath.answer("cancel timer check the build")
        self.assertIn("Cancelled", cancelled)

        self.sched.save_routine("focus", ["what time is it"])
        self.assertIn("focus", fastpath.answer("list routines"))
        self.assertIn("Ran routine 'focus'", fastpath.answer("run routine focus"))

    def test_click_on_uses_locate_on_screen(self):
        hit = [{"source": "UIA:Button", "label": "Submit", "x": 420, "y": 280}]
        with mock.patch.object(vision_engine, "locate_on_screen", return_value=(hit, "")), \
             mock.patch.object(tools.pointer, "click", return_value="Clicked (420, 280).") as clk:
            res = tools.click_on("Submit")
        clk.assert_called_once_with(420, 280, button="left", double=False)
        self.assertIn("Clicked (420, 280).", res)
        self.assertIn("UIA:Button", res)

    def test_click_on_missing_returns_clear_message(self):
        with mock.patch.object(vision_engine, "locate_on_screen", return_value=([], "")):
            res = tools.click_on("Nonexistent Button")
        self.assertIn("Could not find 'Nonexistent Button'", res)

    def test_refresh_tools_respects_mouse_toggle(self):
        orig = config.ALLOW_MOUSE
        try:
            config.ALLOW_MOUSE = False
            brain.refresh_tools()
            self.assertNotIn("click_on", brain.KNOWN_TOOLS)
            config.ALLOW_MOUSE = True
            brain.refresh_tools()
            self.assertIn("click_on", brain.KNOWN_TOOLS)
        finally:
            config.ALLOW_MOUSE = orig
            brain.refresh_tools()


class WebUIBridgeStateTests(unittest.TestCase):
    def test_bridge_hud_state_and_runtime_config(self):
        tmp = tempfile.TemporaryDirectory()
        sched = workflows.WorkflowScheduler(path=Path(tmp.name) / "wf.json")
        orig_shell = config.ALLOW_SHELL
        try:
            b = webui.Bridge()
            with mock.patch.object(workflows, "scheduler", sched), \
                 mock.patch("reo.webui._persist_env_flag") as persist:
                st = b.get_hud_state()
                self.assertIn("config", st)
                self.assertIn("timers", st)
                self.assertIn("routines", st)
                self.assertIn("memory", st)

                res = b.set_runtime_config("ALLOW_SHELL", not orig_shell)
                self.assertTrue(res["ok"])
                persist.assert_called_once()
                self.assertEqual(config.ALLOW_SHELL, not orig_shell)
        finally:
            config.ALLOW_SHELL = orig_shell
            brain.refresh_tools()
            sched.stop()
            tmp.cleanup()


if __name__ == "__main__":
    unittest.main()
