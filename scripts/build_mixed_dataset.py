"""Mix Reo's curated SFT rows with NousResearch/hermes-function-calling-v1 (Apache-2.0).

External rows teach general, accurate tool calling (right function, right
arguments); Reo's own rows keep its voice, emotion tags and identity.
"""
from __future__ import annotations

import json
import random
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REO_ROWS = ROOT / "data" / "reo_sft_dataset.jsonl"
EXTERNAL = ROOT / "data" / "external" / "hermes_func_calling_singleturn.jsonl"
OUT = ROOT / "data" / "reo_mixed_dataset.jsonl"
SYSTEM = (
    "You are Reo, a voice-first autonomous desktop AI assistant on Windows. "
    "Never name another company or model. Use your tools proactively and "
    "call them with exact, complete arguments."
)
CALL = re.compile(r"<tool_call>\s*(\{.*?\})\s*</tool_call>", re.S)


def convert(row: dict) -> dict | None:
    conv = row["conversations"]
    human = next((m["value"] for m in conv if m["from"] == "human"), "")
    gpt = next((m["value"] for m in conv if m["from"] == "gpt"), "")
    calls = []
    for blob in CALL.findall(gpt):
        try:
            c = json.loads(blob)
            calls.append({"name": c["name"], "arguments": c["arguments"]})
        except Exception:
            return None
    if not calls or CALL.sub("", gpt).strip():
        return None
    try:
        tools = json.loads(row["tools"])
    except Exception:
        return None
    known = {t["function"]["name"] for t in tools}
    if any(c["name"] not in known for c in calls) or len(human) > 1500:
        return None
    return {
        "tools": tools,
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": human.strip()},
            {"role": "assistant", "content": "", "tool_calls": [
                {"id": f"call_{i}", "type": "function",
                 "function": {"name": c["name"], "arguments": json.dumps(c["arguments"])}}
                for i, c in enumerate(calls, 1)]},
        ],
    }


def main(n_external: int = 1000, reo_repeat: int = 3, seed: int = 7) -> None:
    rng = random.Random(seed)
    ext = []
    for line in EXTERNAL.read_text(encoding="utf-8").splitlines():
        r = convert(json.loads(line))
        if r:
            ext.append(r)
    rng.shuffle(ext)
    ext = ext[:n_external]
    reo = [json.loads(l) for l in REO_ROWS.read_text(encoding="utf-8").splitlines() if l.strip()]
    rows = ext + reo * reo_repeat
    rng.shuffle(rows)
    OUT.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    print(f"external {len(ext)} + reo {len(reo)}x{reo_repeat} = {len(rows)} rows -> {OUT}")


if __name__ == "__main__":
    main()
