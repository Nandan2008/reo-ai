"""CLI entry point for Reo tool-selection benchmarks."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .tool_selection import FakeProvider, load_cases, run_benchmark, write_report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m reo.benchmarks")
    parser.add_argument("--provider", default="fake", choices=["fake"])
    parser.add_argument("--cases", default="reo/benchmarks/cases/v1/core.jsonl")
    parser.add_argument("--out", default="results")
    args = parser.parse_args(argv)

    cases = load_cases(Path(args.cases))
    provider = FakeProvider()
    report = run_benchmark(cases, provider)
    json_path, md_path = write_report(report, Path(args.out))
    print(f"Benchmark ({provider.name}): {report['total_cases']} cases, "
          f"accuracy={report['tool_accuracy'] * 100:.1f}%, "
          f"false_actions={report['false_action_count']}")
    print(f"Reports: {json_path} | {md_path}")
    return 1 if report["false_action_count"] > 0 else 0


if __name__ == "__main__":
    sys.exit(main())
