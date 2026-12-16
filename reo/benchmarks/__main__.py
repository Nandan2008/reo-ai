"""CLI entry point for Reo tool-selection benchmarks."""

from __future__ import annotations

import argparse
import platform
import sys
from pathlib import Path

from .providers import PROMPT_HASH, GroqProvider, OllamaProvider, OpenAICompatProvider
from .replay import ReplayCache, ReplayProvider
from .tool_selection import FakeProvider, load_cases, run_benchmark, write_report


def _build_provider(name: str, model: str | None):
    if name == "fake":
        return FakeProvider(), "fake-v1"
    if name == "groq":
        m = model or "llama-3.3-70b-versatile"
        return GroqProvider(model=m), m
    if name == "ollama":
        m = model or "reo-brain"
        return OllamaProvider(model=m), m
    m = model or "gpt-4o-mini"
    return OpenAICompatProvider(base_url="http://127.0.0.1:11434/v1", model=m), m


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m reo.benchmarks")
    parser.add_argument("--provider", default="fake", choices=["fake", "groq", "ollama", "openai-compat", "all"])
    parser.add_argument("--model", default=None)
    parser.add_argument("--cases", default="reo/benchmarks/cases/v1/core.jsonl")
    parser.add_argument("--out", default="results")
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("--replay", action="store_true")
    parser.add_argument("--record", action="store_true")
    parser.add_argument("--cache-dir", default="reo/benchmarks/replay_cache")
    args = parser.parse_args(argv)

    cases = load_cases(Path(args.cases))
    names = ["fake", "groq", "ollama", "openai-compat"] if args.provider == "all" else [args.provider]
    cache = ReplayCache(Path(args.cache_dir))
    worst_false = 0

    for pname in names:
        base_provider, model_name = _build_provider(pname, args.model)
        provider = (
            ReplayProvider(base_provider, cache, model=model_name, prompt_hash=PROMPT_HASH, replay=args.replay, record=args.record)
            if (args.replay or args.record)
            else base_provider
        )
        for _ in range(max(1, args.repeat)):
            report = run_benchmark(cases, provider)
            report["environment"] = {
                "os": platform.platform(),
                "python": sys.version.split()[0],
                "model": model_name,
                "prompt_hash": PROMPT_HASH,
                "case_set": str(args.cases),
            }
            json_path, md_path = write_report(report, Path(args.out))
            worst_false = max(worst_false, int(report["false_action_count"]))
            print(
                f"Benchmark ({report['provider']}): {report['total_cases']} cases, "
                f"accuracy={report['tool_accuracy'] * 100:.1f}%, "
                f"false_actions={report['false_action_count']}"
            )
            print(f"Reports: {json_path} | {md_path}")
    return 1 if worst_false > 0 else 0


if __name__ == "__main__":
    sys.exit(main())
