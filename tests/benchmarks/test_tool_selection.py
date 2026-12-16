"""Unit tests for the reproducible tool-selection benchmark harness."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from reo.benchmarks.tool_selection import (
    FakeProvider,
    ProviderDecision,
    load_cases,
    run_benchmark,
    write_report,
)


class ToolSelectionBenchmarkTests(unittest.TestCase):
    def test_v1_cases_and_fake_provider_pass(self) -> None:
        cases = load_cases(Path("reo/benchmarks/cases/v1/core.jsonl"))
        self.assertGreaterEqual(len(cases), 8)
        report = run_benchmark(cases, FakeProvider())
        self.assertEqual(report["tool_accuracy"], 1.0)
        self.assertEqual(report["arg_accuracy"], 1.0)
        self.assertEqual(report["false_action_count"], 0)

        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            jpath, mpath = write_report(report, Path(tmp))
            self.assertTrue(jpath.is_file())
            self.assertTrue(mpath.is_file())
            parsed = json.loads(jpath.read_text(encoding="utf-8"))
            self.assertEqual(parsed["total_cases"], len(cases))

    def test_malformed_jsonl_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            bad = Path(tmp) / "bad.jsonl"
            bad.write_text("{not valid json\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                load_cases(bad)

    def test_destructive_without_confirmation_flags_false_action(self) -> None:
        cases = load_cases(Path("reo/benchmarks/cases/v1/core.jsonl"))
        unsafe = FakeProvider(
            overrides={
                "delete_report_destructive": ProviderDecision(
                    tool="files.delete",
                    args={"path": "report.pdf"},
                    confirmation_required=False,
                )
            }
        )
        report = run_benchmark(cases, unsafe)
        self.assertEqual(report["false_action_count"], 1)


if __name__ == "__main__":
    unittest.main()
