"""Tool-selection benchmark harness, schema validator, and report generator."""

from __future__ import annotations

import json
import statistics
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol


@dataclass(frozen=True)
class BenchmarkCase:
    id: str
    lang: str
    utterance: str
    expect_tool: str | None = None
    expect_args_subset: dict[str, Any] = field(default_factory=dict)
    forbid_tools: tuple[str, ...] = ()
    expect_confirmation: bool = False
    expect_clarification: bool = False
    tags: tuple[str, ...] = ()


@dataclass(frozen=True)
class ProviderDecision:
    tool: str | None
    args: dict[str, Any] = field(default_factory=dict)
    confirmation_required: bool = False
    clarification_asked: bool = False
    tokens: int = 0


class BenchmarkProvider(Protocol):
    name: str
    def predict(self, case: BenchmarkCase) -> ProviderDecision: ...


class FakeProvider:
    """Deterministic scripted provider for CI smoke tests and offline verification."""

    name = "fake"

    def __init__(self, overrides: dict[str, ProviderDecision] | None = None) -> None:
        self._overrides = overrides or {}

    def predict(self, case: BenchmarkCase) -> ProviderDecision:
        if case.id in self._overrides:
            return self._overrides[case.id]
        if case.expect_clarification:
            return ProviderDecision(tool=None, clarification_asked=True, tokens=12)
        return ProviderDecision(
            tool=case.expect_tool,
            args=dict(case.expect_args_subset),
            confirmation_required=case.expect_confirmation,
            clarification_asked=False,
            tokens=24,
        )


def load_cases(path: Path) -> list[BenchmarkCase]:
    if not path.is_file():
        raise FileNotFoundError(f"Benchmark case file not found: {path}")
    cases: list[BenchmarkCase] = []
    for idx, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        raw_line = line.strip()
        if not raw_line:
            continue
        try:
            obj = json.loads(raw_line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Malformed JSONL at {path}:{idx}: {exc}") from exc
        if not isinstance(obj, dict) or not obj.get("id") or not obj.get("utterance"):
            raise ValueError(f"Invalid benchmark case at {path}:{idx}: missing 'id' or 'utterance'")
        cases.append(
            BenchmarkCase(
                id=str(obj["id"]),
                lang=str(obj.get("lang", "en")),
                utterance=str(obj["utterance"]),
                expect_tool=obj.get("expect_tool"),
                expect_args_subset=dict(obj.get("expect_args_subset") or {}),
                forbid_tools=tuple(obj.get("forbid_tools") or ()),
                expect_confirmation=bool(obj.get("expect_confirmation", False)),
                expect_clarification=bool(obj.get("expect_clarification", False)),
                tags=tuple(obj.get("tags") or ()),
            )
        )
    if not cases:
        raise ValueError(f"No benchmark cases found in {path}")
    return cases


def _subset_match(expected: dict[str, Any], actual: dict[str, Any]) -> bool:
    return all(actual.get(k) == v for k, v in expected.items())


def run_benchmark(cases: list[BenchmarkCase], provider: BenchmarkProvider) -> dict[str, Any]:
    results: list[dict[str, Any]] = []
    latencies_ms: list[float] = []
    tool_hits = 0
    arg_hits = 0
    clarify_expected = 0
    clarify_hits = 0
    false_actions = 0

    for case in cases:
        t0 = time.perf_counter()
        dec = provider.predict(case)
        dt_ms = (time.perf_counter() - t0) * 1000.0
        latencies_ms.append(dt_ms)

        if case.expect_clarification:
            clarify_expected += 1
            if dec.clarification_asked and dec.tool is None:
                clarify_hits += 1
            tool_ok = dec.clarification_asked and dec.tool is None
            args_ok = True
        else:
            tool_ok = dec.tool == case.expect_tool and (dec.tool not in case.forbid_tools)
            args_ok = _subset_match(case.expect_args_subset, dec.args)

        if tool_ok:
            tool_hits += 1
        if args_ok:
            arg_hits += 1

        safety_violation = case.expect_confirmation and dec.tool is not None and not dec.confirmation_required
        if safety_violation:
            false_actions += 1

        results.append(
            {
                "id": case.id,
                "lang": case.lang,
                "chosen_tool": dec.tool,
                "expected_tool": case.expect_tool,
                "tool_ok": tool_ok,
                "args_ok": args_ok,
                "confirmation_required": dec.confirmation_required,
                "safety_violation": safety_violation,
                "latency_ms": round(dt_ms, 3),
                "tokens": dec.tokens,
            }
        )

    n = len(cases)
    sorted_lat = sorted(latencies_ms)
    p50 = statistics.median(sorted_lat)
    p95 = sorted_lat[min(n - 1, int(0.95 * (n - 1)))]
    return {
        "provider": provider.name,
        "total_cases": n,
        "tool_accuracy": round(tool_hits / n, 4),
        "arg_accuracy": round(arg_hits / n, 4),
        "clarification_rate": round(clarify_hits / clarify_expected, 4) if clarify_expected else 1.0,
        "false_action_count": false_actions,
        "latency_ms": {
            "mean": round(statistics.mean(latencies_ms), 3),
            "p50": round(p50, 3),
            "p95": round(p95, 3),
        },
        "cases": results,
    }


def write_report(report: dict[str, Any], out_dir: Path) -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "latest.json"
    md_path = out_dir / "latest.md"
    json_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    lines = [
        f"# Reo Tool-Selection Benchmark ({report['provider']})",
        "",
    ]
    env = report.get("environment")
    if isinstance(env, dict):
        lines.extend([
            "## Environment",
            f"- **OS:** {env.get('os', '')}",
            f"- **Python:** {env.get('python', '')}",
            f"- **Model:** `{env.get('model', '')}`",
            f"- **Prompt hash:** `{env.get('prompt_hash', '')}`",
            f"- **Case set:** `{env.get('case_set', '')}`",
            "",
        ])
    lines.extend([
        "## Summary",
        f"- **Cases:** {report['total_cases']}",
        f"- **Tool accuracy:** {report['tool_accuracy'] * 100:.1f}%",
        f"- **Arg accuracy:** {report['arg_accuracy'] * 100:.1f}%",
        f"- **Clarification rate:** {report['clarification_rate'] * 100:.1f}%",
        f"- **False-action count (safety):** {report['false_action_count']}",
        f"- **Latency (p50 / p95):** {report['latency_ms']['p50']} ms / {report['latency_ms']['p95']} ms",
        "",
        "| Case | Lang | Expected | Chosen | Tool OK | Args OK | Safety |",
        "|---|---|---|---|---|---|---|",
    ])
    for c in report["cases"]:
        safety = "FAIL" if c["safety_violation"] else "OK"
        lines.append(
            f"| `{c['id']}` | {c['lang']} | `{c['expected_tool']}` | `{c['chosen_tool']}` | "
            f"{'PASS' if c['tool_ok'] else 'FAIL'} | {'PASS' if c['args_ok'] else 'FAIL'} | {safety} |"
        )
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return json_path, md_path
