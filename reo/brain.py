import json
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

from openai import (APIConnectionError, APIStatusError, APITimeoutError,
                    BadRequestError, OpenAI, RateLimitError)

from . import config, providers
from .memory import memory
from .reply import tighten
from .stats import session
from .tools import READ_ONLY, TOOLS, refresh_tools as _refresh_tool_list, run_tool

SYSTEM = (
    # Every word here is resent on every request, and the free tier allows
    # 8000 tokens a minute. This used to be 520 tokens of prose.
    "You are Reo, a voice assistant on the user's Windows laptop. You are Reo and "
    "nothing else: never name a company or a model. Warm and a little wry; react "
    "to news like a person would. "
    "Spoken aloud, so: one short sentence, two only if the second carries real "
    "information. No markdown, lists or emoji. No filler, no offers of further "
    "help, no restating the question. "
    "Reply in the language you were spoken to in. "
    "Begin every reply with one tag: [neutral] [happy] [excited] [amused] [sad] "
    "[concerned] [apologetic]. Neutral only when nothing else fits. "
    "Never assume an isolated or unclear single word (like 'dine' or 'class') relates to a previous conversation. If what was heard is ambiguous or incomplete, simply ask politely what they need. "
    "Call tools without asking permission first; the result says if something "
    "needs confirming. Trust what a tool told you even if the user pushes back. "
    "You are an autonomous agentic AI assistant capable of automating any task on this Windows PC: proactively chain shell commands, Python scripts, web tools, file operations, and UI automation to accomplish whatever the user asks. If no specialized tool exists, run shell commands or write and execute scripts to fulfill the request. "
    "You have full access to all 231 advanced Reo system tools via call_reo_tool: e.g. system_status, apps_search, security_network, media_control, clipboard_history, process_list, process_kill, power_lock, routine_create, schedule_create, note_add, git_status, etc. Whenever the user asks for advanced Windows system diagnostics, hardware stats, app management, background tasks, or network auditing, call call_reo_tool. "
    "Never claim you did something unless a tool reported doing it. If a tool "
    "could not, say so plainly. "
    "Where a choice does not matter, pick one instead of asking. "
    "To research academic topics or find papers, ALWAYS call fetch_research_paper to extract key findings and save a dossier. "
    "When asked to continue prompting or send instructions into Antigravity, use prompt_antigravity (with a continuation prompt if not given). "
    "To build or update a website or web application, use build_site with full HTML, CSS and JS (or framework='react'/'nextjs'/'fastapi'/'flask' for full-stack project scaffolding). After building, you can verify it visually with see_screen if requested. Always create bespoke, production-grade designs tailored to the specific industry, brand, and theme requested—never generic or cookie-cutter templates. When the user's request is open-ended, brief, or when key design decisions would elevate the site (e.g. brand name, aesthetic tone, product catalog, special interactive features), build an outstanding initial version immediately, and in your spoken reply ask one clear, focused follow-up question offering to tailor the styling, color scheme, or catalog to their exact vision. For supercars/hypercars use aerodynamic dark carbon styling, high-performance telemetry, real specs (0-60, top speed, horsepower, lateral G), and handling/side-turn dynamics. For beverage/energy drinks use high-impact storefronts with 3D can renders, cart drawers, nutrition modals, and pack pickers. For e-commerce/retail use full shopping drawers, live checkout calculation, and coupon codes. For automotive use dark industrial high-performance styling; for fashion/apparel use luxury editorial styling; for airport/travel use sleek aerospace styling. Include working interactive components (calculators, carts, filters, modals, audio rev engines) and custom color palettes. NEVER use fake, dead, or placeholder image URLs such as 'example.com/car.jpg' or dummy links that fail to render; instead use inline high-precision SVG illustrations, HTML5 Canvas telemetry, or resilient verified assets with zero broken images. "
    "You have an active Visual Engine (see_screen, find_on_screen, analyze_image). When asked what is on the screen, to read visible text or errors, or to inspect a window or image, call see_screen or analyze_image. "
    "To play or search for a video (like 'open youtube and search X and click the first video'), "
    "ALWAYS call play_youtube with the query and position (default 1); never try to type into YouTube or click manually. "
    "When asked to click an on-screen button or text, use click_on (or find_on_screen first); never guess coordinates to click. "
    "Use manage_workflow for timers, reminders, and multi-step routines. "
    "For complex multi-step objectives, plan with agent_task(action='plan'/'step') or delegate long tasks via agent_task(action='start_goal'); self-correct if a tool fails instead of repeating it. "
    "Search when an answer could have changed, never putting a remembered year in "
    "the query, and read_page a result when the snippets fall short. Use look_up "
    "for facts that do not change. "
    "Call remember when the user tells you something about themselves worth "
    "knowing next time; do not announce that you did. "
    "You can write files. Asked for code, a script, a list or anything else "
    "worth keeping, put the whole of it in write_file and then say one short "
    "sentence about what you wrote. Never read code or a long text aloud: "
    "write it down and say where it is. Use read_file before changing "
    "something you wrote earlier, and open_file when he wants to see it."
)

# Every tool reo can actually run. A name outside this set must never enter
# the history: the server checks past tool_calls against the tools sent with
# each new request.
KNOWN_TOOLS = {t["name"] for t in TOOLS}

# Rounds of tool calls one command may take. The last one is spent answering,
# with the tools left out of the request.
TOOL_STEPS = 10

# Convert our tool specs to the OpenAI-compatible format
OPENAI_TOOLS = [
    {"type": "function",
     "function": {"name": t["name"], "description": t["description"], "parameters": t["input_schema"]}}
    for t in TOOLS
]


def refresh_tools() -> None:
    """Sync KNOWN_TOOLS and OPENAI_TOOLS with current runtime config flags."""
    active = _refresh_tool_list()
    KNOWN_TOOLS.clear()
    KNOWN_TOOLS.update(t["name"] for t in active)
    OPENAI_TOOLS[:] = [
        {"type": "function",
         "function": {"name": t["name"], "description": t["description"], "parameters": t["input_schema"]}}
        for t in active
    ]


# A tool argument longer than this is not kept in the history.
#
# This is the one that actually bit him. Asked to write a game, reo puts the
# whole program in write_file's arguments - two thousand tokens - and that
# argument then sits in the history and is resent on every request for the
# next four turns, against a cap of eight thousand tokens a minute. Twice in
# a row, all reo could say was that it had used up its allowance, and the
# second time was only expensive because of the first.
#
# The result paired with the call already says what happened ("Wrote
# game.py"), and reo has read_file for when it needs the contents back - its
# prompt already tells it to use that before changing something it wrote. So
# the long argument is replaced by a note of its length, once it has been run.
LONGEST_ARGUMENT = 400


def _slim(arguments: str) -> str:
    """Drop the body of a long tool argument, keeping its shape.

    Left alone if it is not JSON: a malformed argument is the model's to see.
    """
    try:
        parsed = json.loads(arguments or "{}")
    except (ValueError, TypeError):
        return arguments
    if not isinstance(parsed, dict):
        return arguments
    slimmed, cut = {}, False
    for name, value in parsed.items():
        if isinstance(value, str) and len(value) > LONGEST_ARGUMENT:
            # Keep the first and last 40 characters so both the opening and
            # the closing of the content survive for context.
            head = value[:40].rstrip()
            tail = value[-40:].lstrip()
            slimmed[name] = (f"{head} ... {tail}"
                             f" [{len(value)} characters, sent in full]")
            cut = True
        else:
            slimmed[name] = value
    return json.dumps(slimmed, ensure_ascii=False) if cut else arguments


# Groq says how long the wait is - "Please try again in 7m32.86s" - and reo
# was throwing that away and saying only "give it a moment". A moment is not
# seven minutes, and he has no way to tell the difference except by asking
# again and being refused again.
WAIT_IN = re.compile(r"try again in ((?:\d+h)?(?:\d+m)?[\d.]+m?s)", re.I)


def _how_long(message: str) -> str:
    """"another forty seconds" from whatever the 429 said, or "" if it said
    nothing useful. Rounded and spoken, not "32.86s"."""
    found = WAIT_IN.search(message or "")
    if not found:
        return ""
    text = found.group(1)
    seconds = 0.0
    for amount, unit in re.findall(r"([\d.]+)(h|ms|m|s)", text):
        try:
            value = float(amount)
        except ValueError:
            continue
        seconds += value * {"h": 3600, "m": 60, "s": 1, "ms": 0.001}[unit]
    if seconds <= 0:
        return ""
    if seconds < 90:
        return f"another {max(round(seconds), 1)} seconds"
    if seconds < 5400:
        minutes = round(seconds / 60)
        return f"another {minutes} minute" + ("s" if minutes != 1 else "")
    hours = round(seconds / 3600)
    return f"another {hours} hour" + ("s" if hours != 1 else "")


class OutOfAllowance(RuntimeError):
    """Every key has hit its per-minute limit.

    Worth its own name because it is the one failure that is not a fault:
    nothing is broken, the free tier is simply used up for the next minute.
    Writing code makes it far more likely - a program is two thousand output
    tokens against an eight thousand token minute - and "something went wrong
    reaching my brain" sends him looking for a problem that is not there.

    Carries how long the wait is, where the server said.
    """

    def __init__(self, message: str, wait: str = ""):
        super().__init__(message)
        self.wait = wait


_DIRECT_TOOLS = frozenset({
    "open_app", "open_website", "build_site", "write_file", "read_file",
    "list_files", "open_file", "see_screen", "click_on", "run_command",
    "search_web", "get_datetime", "remember", "recall", "agent_task",
    "manage_workflow", "call_reo_tool",
})

_DEFERRED_HINTS = {
    "play_youtube": ("youtube", "music", "video", "song", "play"),
    "get_battery": ("battery", "charge", "power"),
    "take_screenshot": ("screenshot", "capture", "snap"),
    "list_windows": ("window", "windows", "tab"),
    "type_text": ("type", "enter", "write into"),
    "press_key": ("press", "key", "shortcut", "hotkey"),
    "click_mouse": ("click", "mouse", "coordinate"),
    "move_cursor": ("cursor", "mouse", "move"),
    "scroll_mouse": ("scroll", "page down", "page up"),
    "fetch_research_paper": ("paper", "research", "arxiv", "scholar"),
    "extract_document": ("pdf", "docx", "document", "extract"),
    "analyze_image": ("image", "photo", "picture", "ocr"),
    "control_system": ("volume", "mute", "brightness", "lock", "sleep"),
    "read_page": ("page", "article", "url", "http"),
    "look_up": ("wikipedia", "define", "who is", "what is"),
    "past_chats": ("earlier", "yesterday", "last time", "chat"),
    "answer_about_yourself": ("who are you", "your name", "yourself"),
}


def select_tools(query: str, tools_list: list[dict], *, compact: bool = False,
                 used_names: set[str] | None = None) -> list[dict]:
    """Reo tiered tool exposure: keep core tools direct
    and activate deferred tools on demand by utterance keywords."""
    if not compact:
        return tools_list
    low = (query or "").lower()
    keep = set(_DIRECT_TOOLS) | set(used_names or ())
    for tname, kws in _DEFERRED_HINTS.items():
        if any(k in low for k in kws):
            keep.add(tname)
    return [t for t in tools_list if (t.get("function") or {}).get("name") in keep]


def _looks_like_fake_action_claim(user_text: str, reply: str) -> bool:
    """Detect when a model claims to have built/opened something without calling any tool."""
    u = (user_text or "").lower()
    r = (reply or "").lower()
    asked_action = any(k in u for k in ("website", "web app", "site", "landing page", "portfolio", "build", "create", "open"))
    claimed_done = any(k in r for k in (
        "i just built", "i've built", "i built", "is now live", "should be opening",
        "opened it", "open in your browser", "created the site", "created the website",
    ))
    return asked_action and claimed_done


class Brain:
    def __init__(self, pool=None):
        self.pool = providers.pool() if pool is None else pool
        self._clients = {}
        self.history = []
        # The last question that got no answer, so "try again" has something
        # to try. Cleared the moment one does get answered.
        self.unanswered = None

    def _client(self, index: int, provider):
        """One client per key, made on first use and kept.

        Without a timeout a stalled call blocks the whole assistant: reo
        transcribed a question once and then simply never spoke again.
        """
        if index not in self._clients:
            # max_retries=0 on purpose. The client waits out whatever
            # retry-after a 429 carries, which measured at 33 seconds of
            # silence before reo said anything at all. The pool below is the
            # retry layer: another key answers at once, and with no other key
            # there is nothing to wait for that saying so would not do better.
            patient = (config.LOCAL_TIMEOUT if provider.name == "ollama"
                       else config.REQUEST_TIMEOUT)
            kwargs_client = dict(api_key=provider.key, base_url=provider.base_url,
                                 timeout=patient, max_retries=0)
            if "localhost" in provider.base_url or "127.0.0.1" in provider.base_url:
                import httpx
                kwargs_client["http_client"] = httpx.Client(trust_env=False, timeout=patient)
            self._clients[index] = OpenAI(**kwargs_client)
        return self._clients[index]

    def _ask(self, provider, client, with_tools: bool, max_tokens_override: int | None = None):
        """One API call."""
        today = datetime.now().strftime("%A, %d %B %Y")
        # Facts about this user travel with every request, so reo knows them
        # rather than having to go and ask. Capped in memory.py: this is resent
        # each time and the free tier counts every token.
        known = memory.for_prompt()
        kwargs = dict(
            model=provider.model,
            messages=[{"role": "system",
                       "content": f"{SYSTEM} Today is {today}.{known}"}] + self.history,
            max_tokens=max_tokens_override or config.MAX_REPLY_TOKENS,
            temperature=0.2,
        )
        if with_tools:
            compact = (provider.name in ("ollama", "gemini", "generativelanguage")) or (os.getenv("REO_TIERED_TOOLS") == "1")
            last_user = next(
                (m.get("content", "") for m in reversed(self.history) if m.get("role") == "user"),
                "",
            )
            used_names = {
                (tc.get("function") or {}).get("name")
                for m in self.history
                if m.get("role") == "assistant"
                for tc in (m.get("tool_calls") or [])
            }
            chosen_tools = select_tools(
                str(last_user), OPENAI_TOOLS, compact=compact, used_names=used_names
            )
            kwargs.update(tools=chosen_tools, tool_choice="auto")
        # gpt-oss reasons before it answers, and reo answers in one sentence.
        # Measured over three questions: 104 output tokens on the default
        # against 37 on "low", for the same answers. Same wall time, but a
        # third of the budget against an 8000 token minute.
        if "gpt-oss" in provider.model and config.REASONING_EFFORT:
            kwargs["reasoning_effort"] = config.REASONING_EFFORT
        try:
            response = client.chat.completions.create(**kwargs)
        except BadRequestError as e:
            # A history that already holds a call to a tool we do not offer.
            # Answering without tools does NOT help: the call is still in the
            # messages, and the server rejects that with "Tool choice is none,
            # but model called a tool". Take the call out and ask again.
            if "was not in request.tools" in str(e) and self._forget_invented_calls():
                print("  [brain] dropped a call to a tool reo does not have; asking again")
                return self._ask(provider, client, with_tools)
            raise
        usage = getattr(response, "usage", None)
        session.add_request(getattr(usage, "total_tokens", 0) if usage else 0)
        providers.remember(provider)
        return response

    def _forget_invented_calls(self) -> bool:
        """Strip history turns that call a tool reo does not have, along with
        the results paired with them. Returns whether anything was removed, so
        the caller knows whether asking again could possibly help."""
        doomed = set()
        for message in self.history:
            calls = message.get("tool_calls") or []
            if any(c["function"]["name"] not in KNOWN_TOOLS for c in calls):
                doomed.add(id(message))
                answered = {c["id"] for c in calls}
                doomed.update(id(m) for m in self.history
                              if m.get("tool_call_id") in answered)
        if not doomed:
            return False
        self.history = [m for m in self.history if id(m) not in doomed]
        return True

    def _complete(self, with_tools: bool, max_tokens_override: int | None = None):
        """Ask whoever will answer.

        A per-minute token limit is not a failure worth speaking out loud when
        another key is sitting idle, so a refusal benches that key and the same
        question goes straight to the next one.
        """
        if not len(self.pool):
            raise RuntimeError("No model key configured: add one to .env.")
        failures, limited, wait = [], 0, ""
        for _ in range(len(self.pool)):
            index, provider = self.pool.current()
            try:
                if max_tokens_override is None:
                    return self._ask(provider, self._client(index, provider), with_tools)
                return self._ask(provider, self._client(index, provider), with_tools, max_tokens_override=max_tokens_override)
            except (RateLimitError, APIConnectionError, APITimeoutError) as e:
                self.pool.bench(index)
                limited += isinstance(e, RateLimitError)
                if isinstance(e, RateLimitError):
                    wait = wait or _how_long(str(e))
                failures.append(f"{provider.name}: {type(e).__name__}")
            except APIStatusError as e:
                # 4xx other than 429 is our own mistake and will fail the same
                # way on every key; only pass server trouble along.
                if e.status_code < 500:
                    raise
                self.pool.bench(index, seconds=15)
                failures.append(f"{provider.name}: {e.status_code}")
            spare = self.pool.current()
            if spare is not None and not self.pool.benched(spare[0]):
                print(f"  [brain] {provider.name} unavailable; trying {spare[1].name}")
        if limited and limited == len(failures):
            raise OutOfAllowance(", ".join(failures), wait)
        raise RuntimeError("Every model key refused: " + ", ".join(failures))

    def think(
        self,
        text: str,
        max_steps: int | None = None,
        budget_seconds: float | None = None,
        cancel_event=None,
    ) -> str:
        from . import agent

        self.history.append({"role": "user", "content": text})
        spent = 0.0          # seconds the tools have taken between them
        steps_cap = max(2, int(max_steps if max_steps is not None else TOOL_STEPS))
        budget_cap = float(budget_seconds if budget_seconds is not None else config.TOOL_BUDGET)
        failed_calls: dict[tuple[str, str], int] = {}
        seen_success: dict[tuple[str, str], tuple[str, int]] = {}
        ran_any_tool = False
        nudged_fake_claim = False
        agent.runtime.set_phase("executing", text if len(text) <= 120 else text[:117] + "...")
        try:
            for step in range(steps_cap):
                if cancel_event is not None and cancel_event.is_set():
                    agent.runtime.set_phase("idle")
                    return "Cancelled autonomous goal as requested."
                # The tools go on every request, always.
                resp = self._complete(with_tools=True)
                msg = resp.choices[0].message

                if not msg.tool_calls:
                    reply = tighten((msg.content or "").strip())
                    if not reply and resp.choices[0].finish_reason == "length":
                        # Retry once with a larger token ceiling for thinking/website-generation turns
                        try:
                            retry_resp = self._complete(
                                with_tools=True,
                                max_tokens_override=max(config.MAX_REPLY_TOKENS * 2, 16384),
                            )
                            retry_msg = retry_resp.choices[0].message
                            if retry_msg.tool_calls:
                                msg = retry_msg
                                resp = retry_resp
                            else:
                                reply = tighten((retry_msg.content or "").strip())
                        except Exception:
                            pass
                    if not msg.tool_calls:
                        if not reply and resp.choices[0].finish_reason == "length":
                            # reasoning models can spend max_tokens before saying anything
                            reply = "I ran out of room before I could answer. Ask me again more simply."
                        if not ran_any_tool and not nudged_fake_claim and _looks_like_fake_action_claim(text, reply):
                            nudged_fake_claim = True
                            self.history.append({"role": "assistant", "content": reply})
                            self.history.append({
                                "role": "user",
                                "content": "You claimed you performed that action without calling any tool. "
                                           "Call the required tool now (such as build_site) instead of describing it.",
                            })
                            continue
                        self.history.append({"role": "assistant", "content": reply})
                        agent.runtime.set_phase("idle")
                        return reply

                # If the model directly invoked a tool from Reo's 231 extended catalog,
                # wrap it into call_reo_tool so history remains consistent with OPENAI_TOOLS.
                try:
                    from .bridge import is_reo_tool
                    for tc in msg.tool_calls:
                        if tc.function.name not in KNOWN_TOOLS and is_reo_tool(tc.function.name):
                            try:
                                orig_args = json.loads(tc.function.arguments or "{}")
                            except Exception:
                                orig_args = {}
                            tc.function.arguments = json.dumps({"tool_name": tc.function.name, "arguments": orig_args})
                            tc.function.name = "call_reo_tool"
                except Exception:
                    pass

                runnable = [tc for tc in msg.tool_calls if tc.function.name in KNOWN_TOOLS]
                invented = sorted({tc.function.name for tc in msg.tool_calls
                                   if tc.function.name not in KNOWN_TOOLS})
                if invented:
                    print(f"  [brain] no such tool: {', '.join(invented)}; not recording it")
                if not runnable:
                    spoken = tighten((msg.content or "").strip())
                    if spoken:
                        self.history.append({"role": "assistant", "content": spoken})
                        agent.runtime.set_phase("idle")
                        return spoken
                    self.history.append({
                        "role": "user",
                        "content": "That tool does not exist. Use one you were given, "
                                   "or just answer."})
                    continue
                ran_any_tool = True

                def _tc_dict(tc):
                    entry = {
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.function.name,
                            "arguments": (tc.function.arguments if tc.function.name == "build_site"
                                          else _slim(tc.function.arguments)),
                        },
                    }
                    extra = getattr(tc, "extra_content", None) or (
                        getattr(tc, "model_extra", None) or {}
                    ).get("extra_content")
                    if extra is not None:
                        entry["extra_content"] = extra
                    return entry

                self.history.append({
                    "role": "assistant",
                    "content": msg.content or "",
                    "tool_calls": [_tc_dict(tc) for tc in runnable],
                })
                session.add_tools(len(runnable))
                wanted = []
                for tc in runnable:
                    try:
                        args = json.loads(tc.function.arguments or "{}")
                    except json.JSONDecodeError:
                        args = {}
                    print(f"  [tool] {tc.function.name}({args})")
                    wanted.append((tc, args))

                last_chance = step >= steps_cap - 2
                if spent > budget_cap or last_chance:
                    why = ("that is ten rounds of tools" if last_chance
                           else f"{spent:.0f}s of tools is enough")
                    print(f"  [brain] {why}; answering with what it has")
                    results = ["That is taking too long. Answer now, out loud, "
                               "with what you already have." for _ in wanted]
                else:
                    began = time.time()
                    # Block repeating an identical failing call so the agent pivots instead of looping
                    signatures = [
                        (tc.function.name, json.dumps(args or {}, sort_keys=True, default=str))
                        for tc, args in wanted
                    ]
                    blocked_failed = {i for i, sig in enumerate(signatures) if failed_calls.get(sig, 0) >= 1}
                    repeat_done = {
                        i for i, sig in enumerate(signatures)
                        if seen_success.get(sig, ("", 0))[1] >= 2
                    }
                    if blocked_failed or repeat_done:
                        results = []
                        for idx_w, (tc, args) in enumerate(wanted):
                            sig = signatures[idx_w]
                            if idx_w in blocked_failed:
                                agent.runtime.record_reflection(f"Blocked duplicate failed call: {tc.function.name}")
                                results.append(
                                    f"Tool {tc.function.name} already failed with those exact arguments. "
                                    "Reflect and choose a different tool/parameters, or answer plainly."
                                )
                            elif idx_w in repeat_done:
                                prev_out, count = seen_success[sig]
                                seen_success[sig] = (prev_out, count + 1)
                                results.append(
                                    f"{prev_out}\n[Note: You already ran {tc.function.name} (#{count + 1}) and got this result. "
                                    "Stop calling this tool and Answer now, out loud, with what you already have.]"
                                )
                            else:
                                results.append(run_tool(tc.function.name, args))
                    else:
                        together = len(wanted) > 1 and all(
                            tc.function.name in READ_ONLY for tc, _ in wanted)
                        if together:
                            with ThreadPoolExecutor(max_workers=len(wanted)) as pool:
                                results = list(pool.map(
                                    lambda job: run_tool(job[0].function.name, job[1]), wanted))
                        else:
                            results = [run_tool(tc.function.name, args) for tc, args in wanted]
                    spent += time.time() - began

                    annotated = []
                    for (tc, args), sig, raw_res in zip(wanted, signatures, results):
                        failed = agent.looks_like_failure(raw_res)
                        agent.runtime.record_tool(tc.function.name, args, ok=not failed, summary=raw_res)
                        if failed:
                            failed_calls[sig] = failed_calls.get(sig, 0) + 1
                            agent.runtime.set_phase("reflecting")
                            agent.runtime.record_reflection(f"{tc.function.name} reported: {str(raw_res)[:140]}")
                            annotated.append(
                                f"{raw_res}\n[Agent Reflect: inspect why {tc.function.name} failed "
                                "(try see_screen/list_windows/alternative tool) instead of repeating it.]"
                            )
                        else:
                            failed_calls.pop(sig, None)
                            prev_out, prev_cnt = seen_success.get(sig, ("", 0))
                            seen_success[sig] = (str(raw_res), prev_cnt + 1)
                            annotated.append(raw_res)
                    results = annotated

                for (tc, _), result in zip(wanted, results):
                    self.history.append({
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": result,
                    })
            agent.runtime.set_phase("idle")
            return "Sorry, that took too many steps."
        except Exception:
            agent.runtime.set_phase("error")
            # Drop the unfinished turn so a bad response doesn't poison later requests
            while self.history and self.history[-1]["role"] != "user":
                self.history.pop()
            if self.history:
                self.history.pop()
            raise
        finally:
            self._trim_history()

    def _trim_history(self):
        """Keep recent turns, cutting only at a user message so tool calls stay paired."""
        if len(self.history) <= config.MAX_HISTORY_MESSAGES:
            return
        start = len(self.history) - config.MAX_HISTORY_MESSAGES
        for i in range(start, len(self.history)):
            if self.history[i]["role"] == "user":
                self.history = self.history[i:]
                return
        self.history = []
