"""Score a local Ollama model on making websites, using requests it was never trained on (site_examples.EVAL_*).

  tools     does a site request get website_build (and nothing else)?
  content   is the site JSON valid, with the keys the templates use, real items and no lorem ipsum?
  personal  the same for celebration pages, with no prices, addresses or phone numbers
  quiz      eight or so valid questions with an answer index in range?

Usage: .venv/Scripts/python.exe scripts/eval_sites.py reo-brain
"""

from __future__ import annotations

import json
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from reo.core import tools  # noqa: E402
from reo.core.providers.local_tools import for_local  # noqa: E402
from reo.core.tools.site_apps import QUIZ_PROMPT, quiz_questions  # noqa: E402
from reo.core.tools.site_templates import CONTENT_PROMPT, PERSONAL_PROMPT, parse_content  # noqa: E402
from scripts import site_examples as SE  # noqa: E402
from scripts.build_core_dataset import system_prompt  # noqa: E402

URL = "http://127.0.0.1:11434/api/chat"
SITE_KEYS = {"name", "headline", "subline", "about", "items", "features", "testimonials", "contact"}


def chat(model: str, messages: list[dict], tools_list: list | None = None) -> dict:
    body = {"model": model, "messages": messages, "stream": False, "options": {"temperature": 0.2, "num_ctx": 8192}}
    if tools_list:
        body["tools"] = tools_list
    req = urllib.request.Request(URL, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.loads(r.read())["message"]


def main(model: str) -> None:
    import random

    rng = random.Random(3)
    offered = [{"type": "function", "function": s} for s in for_local(tools.schemas())]
    score: dict[str, list[int]] = {"tools": [0, 0], "content": [0, 0], "personal": [0, 0], "quiz": [0, 0]}
    t0 = time.time()

    for q in SE.EVAL_TOOL_PHRASES:
        m = chat(model, [{"role": "system", "content": system_prompt(rng)}, {"role": "user", "content": q}], offered)
        names = [c["function"]["name"] for c in m.get("tool_calls") or []]
        ok = names[:1] == ["website_build"]
        score["tools"][0] += ok; score["tools"][1] += 1
        print(f"tools    {'PASS' if ok else 'FAIL'}  {q!r} -> {names or (m.get('content') or '')[:80]!r}")

    def site(kind: str, prompt: str, q: str, personal: bool) -> None:
        c = parse_content(chat(model, [{"role": "system", "content": prompt}, {"role": "user", "content": q}])["content"])
        items = [i for i in c.get("items") or [] if isinstance(i, dict) and i.get("name")]
        text = json.dumps(c, ensure_ascii=False).lower()
        problems = []
        if len(SITE_KEYS & c.keys()) < 6:
            problems.append(f"keys {sorted(c.keys())}")
        if len(items) < 4:
            problems.append(f"{len(items)} items")
        if "lorem" in text:
            problems.append("lorem ipsum")
        if personal and (c.get("plans") or c.get("contact") or any(i.get("price") for i in items)):
            problems.append("business parts")
        score[kind][0] += not problems; score[kind][1] += 1
        print(f"{kind:8} {'PASS' if not problems else 'FAIL'}  {q!r} {problems or c.get('headline', '')!r}")

    for q in SE.EVAL_CONTENT:
        site("content", CONTENT_PROMPT, q, False)
    for q in SE.EVAL_PERSONAL:
        site("personal", PERSONAL_PROMPT, q, True)
    for q in SE.EVAL_QUIZ:
        _, qs = quiz_questions(chat(model, [{"role": "system", "content": QUIZ_PROMPT}, {"role": "user", "content": q}])["content"])
        ok = len(qs) >= 6
        score["quiz"][0] += ok; score["quiz"][1] += 1
        print(f"quiz     {'PASS' if ok else 'FAIL'}  {q!r} {len(qs)} good questions")

    total = sum(a for a, _ in score.values()), sum(b for _, b in score.values())
    print(f"\n{model}: " + ", ".join(f"{k} {a}/{b}" for k, (a, b) in score.items())
          + f" | total {total[0]}/{total[1]} in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "reo-brain")
