"""Unit tests for Reo's Agentic AI runtime, reflection/loop-breaker, background goals, and HUD."""
import json
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from reo import agent, brain as brain_mod, fastpath, tools, webui


def _fake_resp(content="", tool_calls=None, finish="stop"):
    tcs = []
    for i, (name, args) in enumerate(tool_calls or []):
        tcs.append(
            SimpleNamespace(
                id=f"call_{i}_{name}",
                function=SimpleNamespace(name=name, arguments=json.dumps(args)),
            )
        )
    msg = SimpleNamespace(content=content, tool_calls=tcs)
    return SimpleNamespace(
        choices=[SimpleNamespace(message=msg, finish_reason=finish)],
        usage=SimpleNamespace(total_tokens=42),
    )


class AgentRuntimeAndBrainTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.rt = agent.AgentRuntime(path=Path(self.tmp.name) / "goals.json")
        self.patcher = mock.patch.object(agent, "runtime", self.rt)
        self.patcher.start()

    def tearDown(self):
        self.patcher.stop()
        self.tmp.cleanup()

    def test_plan_and_step_auto_advance(self):
        msg = self.rt.set_plan("Ship feature", ["Inspect code", "Run tests", "Verify"])
        self.assertIn("Plan recorded", msg)
        snap = self.rt.snapshot()
        self.assertEqual([s["status"] for s in snap["plan"]], ["in_progress", "pending", "pending"])

        self.rt.update_step(0, "done", "Inspected cleanly")
        snap2 = self.rt.snapshot()
        self.assertEqual([s["status"] for s in snap2["plan"]], ["done", "in_progress", "pending"])
        self.assertIn("Inspected cleanly", snap2["reflections"])

    def test_brain_reflection_and_duplicate_failing_call_blocker(self):
        b = brain_mod.Brain(pool=[])
        seq = iter([
            _fake_resp(tool_calls=[("click_on", {"text": "GhostBtn"})]),
            _fake_resp(tool_calls=[("click_on", {"text": "GhostBtn"})]),
            _fake_resp(content="[neutral] Adapted after reflection."),
        ])
        exec_calls = []

        def fake_run(name, args):
            exec_calls.append((name, args))
            return "Could not find 'GhostBtn' on screen."

        with mock.patch.object(b, "_complete", side_effect=lambda with_tools=True: next(seq)), \
             mock.patch("reo.brain.run_tool", side_effect=fake_run):
            out = b.think("Click GhostBtn")

        self.assertEqual(out, "[neutral] Adapted after reflection.")
        # Executed only once; second identical call was blocked by agentic loop-breaker
        self.assertEqual(len(exec_calls), 1)
        tool_msgs = [m["content"] for m in b.history if m.get("role") == "tool"]
        self.assertIn("[Agent Reflect:", tool_msgs[0])
        self.assertIn("already failed with those exact arguments", tool_msgs[1])

    def test_background_goal_execution_and_callback(self):
        done_ev = threading.Event()
        callbacks = []
        self.rt.set_goal_callback(lambda g: (callbacks.append(g), done_ev.set()))

        class FakeBrain:
            def think(self, prompt, max_steps=18, budget_seconds=90.0, cancel_event=None):
                self.prompt = prompt
                return "Completed autonomous check."

        entry = self.rt.start_goal("Check workspace", brain_factory=FakeBrain)
        self.assertIn(entry["status"], ("running", "completed"))
        self.assertTrue(done_ev.wait(timeout=3.0))
        self.assertEqual(callbacks[0]["status"], "completed")
        self.assertIn("Completed autonomous check.", callbacks[0]["result"])

    def test_agent_task_tool_and_fastpath_and_bridge(self):
        out = tools.agent_task("plan", objective="Audit repo", steps=["Scan", "Report"])
        self.assertIn("step 1: Scan", out)
        self.assertIn("Plan steps: 2", tools.agent_task("status"))

        fp_status = fastpath.answer("agent status")
        self.assertIn("plan steps done", fp_status)

        done_ev = threading.Event()
        self.rt.set_goal_callback(lambda g: done_ev.set())
        with mock.patch("reo.brain.Brain") as mock_brain_cls:
            mock_brain_cls.return_value.think.return_value = "Done autonomously."
            started = fastpath.answer("start autonomous goal summarize project")
            self.assertIn("Launched autonomous agent goal", started)
            done_ev.wait(timeout=3.0)

        b = webui.Bridge()
        poll_data = b.poll()
        self.assertIn("agent", poll_data)
        self.assertEqual(poll_data["agent"]["objective"], "summarize project")

    def test_goal_history_persists_and_recovers_interrupted(self):
        g_path = Path(self.tmp.name) / "persist.json"
        g_path.write_text(json.dumps([
            {"id": "stale1", "objective": "Long job", "status": "running", "result": ""},
            {"id": "ok1", "objective": "Done job", "status": "completed", "result": "All clear"},
        ]), encoding="utf-8")
        rt2 = agent.AgentRuntime(path=g_path)
        goals = {g["id"]: g for g in rt2.list_goals()}
        self.assertEqual(goals["stale1"]["status"], "interrupted")
        self.assertEqual(goals["ok1"]["status"], "completed")


if __name__ == "__main__":
    unittest.main()
