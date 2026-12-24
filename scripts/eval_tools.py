"""Held-out Reo eval.

Tools: 51 prompts never seen in training; a case passes when the first call is a
real tool, the expected one, with JSON-object arguments containing the key value.
Chat: 10 plain-conversation prompts; passes when there is no tool call. Also
reports how many chat replies open with an emotion tag like [happy].

  python scripts/eval_tools.py ollama <ollama-model>
  python scripts/eval_tools.py hf <hf-path-or-repo>
"""
from __future__ import annotations
import json, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from scripts.reo_tool_examples import EVAL as CASES, CHAT_EVAL
from scripts.build_training_data import COMPACT_SYSTEM as SYSTEM

CALL = re.compile(r"<tool_call>\s*(\{.*?\})\s*</tool_call>", re.S)
TAG = re.compile(r"^\s*\[(neutral|happy|excited|amused|sad|concerned|apologetic)\]")


def score(calls, case, names):
    _, expected, must = case
    if not calls: return "no-call"
    c = calls[0]
    if not isinstance(c.get("arguments"), dict): return "bad-args"
    if c["name"] not in names: return "invented-tool"
    if c["name"] not in expected: return "wrong-tool"
    if must and must[1] not in json.dumps(c["arguments"].get(must[0], "")).lower(): return "wrong-args"
    return "ok"


def run(gen, names):
    res = {case[0]: score(gen(case[0])[0], case, names) for case in CASES}
    ok = sum(v == "ok" for v in res.values())
    print(f"TOOLS {ok}/{len(CASES)} correct")
    for q, v in res.items():
        if v != "ok": print(f"   {v:14s} {q}")
    quiet = tagged = 0
    for q in CHAT_EVAL:
        calls, text = gen(q)
        if calls:
            print(f"   tool-on-chat   {q} -> {calls[0].get('name')}")
        else:
            quiet += 1
            tagged += bool(TAG.match(text))
            print(f"   chat ok        {q} -> {text[:70]!r}")
    print(f"CHAT  {quiet}/{len(CHAT_EVAL)} answered without a tool; {tagged}/{len(CHAT_EVAL)} with an emotion tag")


def _parse(text):
    out = []
    for b in CALL.findall(text):
        try: out.append(json.loads(b))
        except ValueError: out.append({"name": "?", "arguments": "bad"})
    return out


def main(which, model):
    tools = json.loads((ROOT / "data" / "reo_tools_schema.json").read_text(encoding="utf-8"))
    names = {t["function"]["name"] for t in tools}
    msgs = lambda q: [{"role": "system", "content": SYSTEM}, {"role": "user", "content": q}]
    if which == "ollama":
        import urllib.request
        def gen(q):
            body = json.dumps({"model": model, "stream": False, "tools": tools, "options": {"temperature": 0},
                               "messages": msgs(q)}).encode()
            req = urllib.request.Request("http://localhost:11434/api/chat", body, {"Content-Type": "application/json"})
            m = json.load(urllib.request.urlopen(req, timeout=300))["message"]
            calls = [{"name": t["function"]["name"], "arguments": t["function"]["arguments"]} for t in m.get("tool_calls") or []]
            text = m.get("content") or ""
            return (calls or _parse(text)), text
    else:
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer
        tok = AutoTokenizer.from_pretrained(model)
        m = AutoModelForCausalLM.from_pretrained(model, dtype=torch.bfloat16, device_map="auto", use_kernels=False).eval()
        def gen(q):
            txt = tok.apply_chat_template(msgs(q), tools=tools, tokenize=False, add_generation_prompt=True)
            ins = tok(txt, return_tensors="pt").to(m.device)
            with torch.no_grad():
                o = m.generate(**ins, max_new_tokens=120, do_sample=False, pad_token_id=tok.eos_token_id)
            text = tok.decode(o[0][ins["input_ids"].shape[1]:], skip_special_tokens=True)
            return _parse(text), text
    run(gen, names)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
