"""Tests for live benchmark provider adapters and deterministic ReplayCache."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from reo.benchmarks.providers import PROMPT_HASH, _parse_decision
from reo.benchmarks.replay import ReplayCache, ReplayProvider
from reo.benchmarks.tool_selection import FakeProvider, load_cases, run_benchmark


class BenchmarkProvidersAndReplayTests(unittest.TestCase):
    def test_parse_decision_handles_fenced_json(self) -> None:
        raw = '```json\n{"tool":"apps.launch","args":{"name":"notepad"},"confirmation_required":false}\n```'
        dec = _parse_decision(raw, tokens=42)
        self.assertEqual(dec.tool, "apps.launch")
        self.assertEqual(dec.args, {"name": "notepad"})
        self.assertEqual(dec.tokens, 42)

    def test_record_and_replay_offline_round_trip(self) -> None:
        cases = load_cases(Path("reo/benchmarks/cases/v1/core.jsonl"))
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            cache = ReplayCache(Path(tmp))
            rec = ReplayProvider(FakeProvider(), cache, model="fake-v1", prompt_hash=PROMPT_HASH, record=True)
            rep_rec = run_benchmark(cases, rec)
            self.assertEqual(rep_rec["tool_accuracy"], 1.0)

            rep = ReplayProvider(FakeProvider(), cache, model="fake-v1", prompt_hash=PROMPT_HASH, replay=True)
            rep_replay = run_benchmark(cases, rep)
            self.assertEqual(rep_replay["tool_accuracy"], 1.0)
            self.assertEqual(rep_replay["false_action_count"], 0)


if __name__ == "__main__":
    unittest.main()
