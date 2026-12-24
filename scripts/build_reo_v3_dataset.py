"""Reo-only SFT mix: hand-written examples for every tool + the curated Reo rows."""
import json, random, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from scripts.reo_tool_examples import TRAIN as _T1
from scripts.reo_tool_examples2 import TRAIN2
from scripts.reo_chat_examples import CHAT
from scripts.reo_tool_examples import CHAT_EVAL
TRAIN = _T1 + TRAIN2
from scripts.build_training_data import COMPACT_SYSTEM

# Rows rebuilt from chats.jsonl kept only reo's last words, not the tool call that
# did the work. Training on them teaches "say it is done" without doing it, and
# "It is 7:47 PM" without checking the clock.
import re
COMMAND = re.compile(r"\b(open|search|build|create|make|enhance|add|play|click|type|launch|start)\b|what time", re.I)
CLAIM = re.compile(r"^\[\w+\]\s*done\b|\b(opened|is open|ready|up and running|results are showing|you.re set|it is \d|here.s your|enjoy)\b", re.I)


def claims_unseen_action(row: dict) -> bool:
    msgs = row["messages"]
    if any(m.get("tool_calls") for m in msgs):
        return False
    user = next((m["content"] for m in reversed(msgs) if m["role"] == "user"), "")
    reply = next((m.get("content") or "" for m in reversed(msgs) if m["role"] == "assistant"), "")
    return bool(COMMAND.search(user) or CLAIM.search(reply))


def main(copies=2, reo_copies=1, chat_copies=2, seed=11):
    rng = random.Random(seed)
    tools = json.loads((ROOT / "data" / "reo_tools_schema.json").read_text(encoding="utf-8"))
    by = {t["function"]["name"]: t for t in tools}
    rows = []
    for c in range(copies):
        for q, name, args in TRAIN:
            others = [n for n in by if n != name]
            rng.shuffle(others)
            chosen = [name] + others[:4]
            rng.shuffle(chosen)
            rows.append({"tools": [by[n] for n in chosen], "messages": [
                {"role": "system", "content": COMPACT_SYSTEM},
                {"role": "user", "content": q},
                {"role": "assistant", "content": "", "tool_calls": [{"id": "call_1", "type": "function",
                    "function": {"name": name, "arguments": json.dumps(args)}}]}]})
    held_out = {p.lower() for p in CHAT_EVAL}
    assert not any(q.lower() in held_out for q, _ in CHAT), "chat examples must not include the chat test prompts"
    for c in range(chat_copies):
        for q, reply in CHAT:
            names = list(by)
            rng.shuffle(names)  # tools are on offer, and the right move is still just to answer
            rows.append({"tools": [by[n] for n in names[:5]], "messages": [
                {"role": "system", "content": COMPACT_SYSTEM},
                {"role": "user", "content": q},
                {"role": "assistant", "content": reply}]})
    reo = [json.loads(l) for l in (ROOT / "data" / "reo_sft_dataset.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    kept = [r for r in reo if not claims_unseen_action(r)]
    print(f"dropped {len(reo) - len(kept)} rows that claim an action with no tool call")
    reo = kept
    rows += reo * reo_copies
    rng.shuffle(rows)
    out = ROOT / "data" / "reo_v5_dataset.jsonl"
    out.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    print(len(rows), "rows ->", out)

if __name__ == "__main__":
    main()
