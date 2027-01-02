"""Training data for the Reo brain, built on the tools the Reo core really has.

The earlier brain learned the 40 tools of the old `python -m reo` mode (open_app, write_file, type_text...). The core
that run.bat starts has none of those names, so the brain guessed, for example running "echo hello" over and over
when asked to write in Notepad. Every example here uses the core's own tool names, the compact tool list a local
model is really offered (reo/core/providers/local_tools.py) and the core's real system prompt. Every tool call is
checked against the tool's own argument model before it is written, so a wrong argument name fails the build.

Three kinds of rows:
  single  one request, one tool call (many phrasings per tool)
  multi   whole tasks: the call, the tool's result, the next call ... and the final spoken reply, including tasks
          where a tool fails and the right move is a different tool or telling the user, never the same call again
  chat    questions that need no tool

Usage: .venv/Scripts/python.exe scripts/build_core_dataset.py  ->  data/reo_core_sft.jsonl
"""

from __future__ import annotations

import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from reo.core import tools  # noqa: E402
from reo.core.providers.local_tools import for_local  # noqa: E402
from scripts.core_examples import CHAT_EVAL_CORE, EVAL_SINGLE, MULTI, SINGLE  # noqa: E402
from scripts.reo_chat_examples import CHAT  # noqa: E402
from scripts import site_examples as SE  # noqa: E402
from scripts.fix_examples import FIX_TASKS  # noqa: E402

OUT = ROOT / "data" / "reo_core_sft.jsonl"
SCHEMA_OUT = ROOT / "data" / "reo_core_tools_schema.json"

CITIES = ["London, England, United Kingdom", "Pune, Maharashtra, India", "Austin, Texas, United States",
          "Toronto, Ontario, Canada", "Berlin, Germany", "Sydney, New South Wales, Australia",
          "Bengaluru, Karnataka, India", "Chennai, Tamil Nadu, India", "Dubai, United Arab Emirates",
          "Singapore", "Lagos, Nigeria", "Madrid, Spain"]
ZONES = {"India": "India Standard Time", "United Kingdom": "Greenwich Mean Time", "United States": "Central Standard Time",
         "Canada": "Eastern Standard Time", "Germany": "Central European Time", "Australia": "Australian Eastern Time",
         "United Arab Emirates": "Gulf Standard Time", "Singapore": "Singapore Standard Time",
         "Nigeria": "West Africa Time", "Spain": "Central European Time"}
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
MONTHS = ["January", "March", "April", "June", "July", "September", "October", "November", "December"]


def system_prompt(rng: random.Random) -> str:
    """The core's real prompt, with the time and place varied so no one user's details are learned."""
    from reo.core import config
    from reo.core.orchestrator import Orchestrator
    from reo.core.store import Store

    base = Orchestrator(Store(config.DB_PATH), None, None)._system_prompt("")  # type: ignore[arg-type]
    city = rng.choice(CITIES)
    zone = ZONES[city.split(", ")[-1]]
    when = f"{rng.choice(DAYS)} {rng.randint(1, 28)} {rng.choice(MONTHS)} 2026, {rng.randint(6, 23):02d}:{rng.choice(['05', '20', '35', '50'])} {zone}"
    base = re.sub(r"Local time [^.]*\d{2}:\d{2}[^.]*\.", f"Local time {when}.", base)
    base = re.sub(r"User location: [^\n]*", f"User location: {city}.", base)
    base = re.sub(r"(?m)^.*\b(?:User'?s? name|The user is called)\b.*$\n?", "", base)  # never learn one person's name
    return base


def check(name: str, args: dict) -> None:
    tool = tools.REGISTRY.get(name)
    if tool is None:
        raise SystemExit(f"unknown tool {name}")
    try:
        tool.args_model(**args)
    except Exception as exc:  # noqa: BLE001
        raise SystemExit(f"bad arguments for {name}{args}: {exc}") from exc


def call(i: int, name: str, args: dict) -> dict:
    check(name, args)
    return {"id": f"call_{i}", "type": "function", "function": {"name": name, "arguments": json.dumps(args, ensure_ascii=False)}}


def site_rows(rng: random.Random, offered: list[dict], offered_names: set[str], copies: int = 2) -> list[dict]:
    """Websites: pick website_build with the request as description, redo a site when asked again, own up after the
    core's nudge, and write the words / quiz questions as the JSON the site maker asks a local brain for."""
    from reo.core.tools.site_apps import QUIZ_PROMPT
    from reo.core.tools.site_templates import CONTENT_PROMPT, PERSONAL_PROMPT

    held = {q.lower() for q in SE.EVAL_TOOL_PHRASES + SE.EVAL_CONTENT + SE.EVAL_PERSONAL + SE.EVAL_QUIZ}
    assert "website_build" in offered_names
    out: list[dict] = []

    def tool_row(prev: list[dict], user: str, steps: list, reply: str, nudge: str | None = None) -> dict:
        assert user.lower() not in held, f"held-out prompt in training: {user}"
        msgs = [{"role": "system", "content": system_prompt(rng)}, *prev, {"role": "user", "content": user}]
        if nudge:  # a claim with no tool, the core's correction, then the real call
            msgs += [{"role": "assistant", "content": nudge}, {"role": "user", "content": SE.NUDGE}]
        for i, (name, args, result) in enumerate(steps, 1):
            msgs.append({"role": "assistant", "content": "", "tool_calls": [call(i, name, args)]})
            msgs.append({"role": "tool", "tool_call_id": f"call_{i}", "name": name,
                         "content": json.dumps(result, ensure_ascii=False)})
        msgs.append({"role": "assistant", "content": reply})
        return {"tools": offered, "messages": msgs}

    for _ in range(copies):
        for req, slug, reply in SE.TOOL_PHRASES:
            out.append(tool_row([], req, [("website_build", {"description": req}, SE.built(slug))], reply))
        for req, name, args, reply in SE.NOT_SITES:
            out.append(tool_row([], req, [(name, args, {"ok": True})], reply))
    for _ in range(copies + 1):
        for task in SE.SITE_MULTI:
            prev = [{"role": r, "content": t} for r, t in task.get("history", [])]
            out.append(tool_row(prev, task["user"], task["steps"], task["reply"], task.get("nudge")))

    def text_row(system: str, user: str, answer: dict) -> dict:
        assert user.lower() not in held, f"held-out prompt in training: {user}"
        return {"messages": [{"role": "system", "content": system}, {"role": "user", "content": user},
                             {"role": "assistant", "content": json.dumps(answer, ensure_ascii=False)}]}

    for _ in range(copies):
        out += [text_row(CONTENT_PROMPT, r, c) for r, c in SE.BUSINESS]
        out += [text_row(PERSONAL_PROMPT, r, c) for r, c in SE.PERSONAL]
        out += [text_row(QUIZ_PROMPT, r, q) for r, q in SE.QUIZZES]
    return out


def main(seed: int = 7, single_copies: int = 2, multi_copies: int = 3, chat_copies: int = 1) -> None:
    rng = random.Random(seed)
    schemas = for_local(tools.schemas())
    offered = [{"type": "function", "function": s} for s in schemas]
    offered_names = {s["name"] for s in schemas}
    SCHEMA_OUT.write_text(json.dumps(offered, ensure_ascii=False, indent=1), encoding="utf-8")

    held = {q.lower() for q, *_ in EVAL_SINGLE} | {q.lower() for q in CHAT_EVAL_CORE}
    rows: list[dict] = []

    for _ in range(single_copies):
        for prompt, name, args, reply, result in SINGLE:
            assert prompt.lower() not in held, f"training prompt is in the test set: {prompt}"
            assert name in offered_names, f"{name} is not in the local tool list"
            msgs = [{"role": "system", "content": system_prompt(rng)}, {"role": "user", "content": prompt},
                    {"role": "assistant", "content": "", "tool_calls": [call(1, name, args)]}]
            if reply:  # also teach the short spoken confirmation after the result comes back
                msgs += [{"role": "tool", "tool_call_id": "call_1", "name": name, "content": json.dumps(result)},
                         {"role": "assistant", "content": reply}]
            rows.append({"tools": offered, "messages": msgs})

    for _ in range(multi_copies):
        for task in MULTI + FIX_TASKS:
            history = task.get("history", 0)
            hand_html = any(n == "files_write" and str(a.get("path", "")).endswith(".html") for n, a, _ in task["steps"])
            if hand_html and not history:
                # Pages are made by website_build now: keep hand-written ones only as history, and learn the open.
                last_write = max(i for i, (n, *_r) in enumerate(task["steps"], 1) if n in ("files_write", "files_mkdir"))
                history = last_write
            msgs = [{"role": "system", "content": system_prompt(rng)}, {"role": "user", "content": task["user"]}]
            for i, (name, args, result) in enumerate(task["steps"], 1):
                assert name in offered_names, f"{name} is not in the local tool list"
                if hand_html and i <= history and name == "files_write":
                    # History only: a short stand-in keeps the row small enough for the GPU.
                    ext = str(args.get("path", "")).rsplit(".", 1)[-1]
                    args = dict(args, content={"html": "<!DOCTYPE html>...", "css": "body{}"}.get(ext, "//"))
                turn = {"role": "assistant", "content": "", "tool_calls": [call(i, name, args)]}
                if i <= history:
                    turn["train"] = False
                msgs.append(turn)
                msgs.append({"role": "tool", "tool_call_id": f"call_{i}", "name": name,
                             "content": json.dumps(result, ensure_ascii=False)})
            msgs.append({"role": "assistant", "content": task["reply"]})
            rows.append({"tools": offered, "messages": msgs})

    rows += site_rows(rng, offered, offered_names)

    chat_held = {q.lower() for q in CHAT_EVAL_CORE}
    for _ in range(chat_copies):
        for q, reply in CHAT:
            if q.lower() in chat_held:
                continue
            rows.append({"tools": offered, "messages": [
                {"role": "system", "content": system_prompt(rng)}, {"role": "user", "content": q},
                {"role": "assistant", "content": reply}]})

    rng.shuffle(rows)
    OUT.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
    kinds = {"single": len(SINGLE) * single_copies, "multi": len(MULTI + FIX_TASKS) * multi_copies}
    print(f"wrote {len(rows)} rows to {OUT.name} ({kinds}, chat {len(rows) - sum(kinds.values())}); "
          f"{len(offered)} tools offered in each")


if __name__ == "__main__":
    main()
