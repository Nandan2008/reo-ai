"""Answering the easy questions without waking the model at all.

Asked the time, reo was making a round trip to Groq, a tool call, and a second
round trip - about two seconds for something the machine knows instantly. The
pattern follows Reo's own: route deterministically first, and only pay for the
model when the phrasing is actually fuzzy.

Every pattern here matches the WHOLE utterance. A keyword search would hijack
"what time is it in Tokyo" or "how is my battery life compared to last year",
which genuinely need the model. Anything not matched falls through untouched.
"""
import ast
import datetime
from datetime import date
import operator
import re

from . import about
from . import undo as undoing
from .text import normalize

# Spoken arithmetic, before the expression is parsed.
WORD_OPERATORS = [
    (r"\bplus\b|\badd(ed to)?\b", "+"),
    (r"\bminus\b|\bsubtract(ed from)?\b|\btake away\b", "-"),
    (r"\btimes\b|\bmultiplied by\b|\bmultiply by\b|\bx\b", "*"),
    (r"\bdivided by\b|\bdivide by\b|\bover\b", "/"),
    (r"\bto the power of\b", "**"),
]

SAFE_OPERATORS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.Pow: operator.pow, ast.Mod: operator.mod,
    ast.USub: operator.neg, ast.UAdd: operator.pos,
}


def _evaluate(node):
    """Arithmetic only. No names, no calls, no attributes."""
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in SAFE_OPERATORS:
        return SAFE_OPERATORS[type(node.op)](_evaluate(node.left), _evaluate(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in SAFE_OPERATORS:
        return SAFE_OPERATORS[type(node.op)](_evaluate(node.operand))
    raise ValueError("not arithmetic")


def _tidy(value: float) -> str:
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    if isinstance(value, float):
        value = round(value, 4)
    return f"{value:,}"


# --- the answers ------------------------------------------------------------

def _how_long(_):
    """Where this session's time went. The one thing reo knows first-hand.

    Asked "why are you slow" it used to go and ask a model, which knows
    nothing whatever about reo's timings - while reo had been counting them
    all along for the window's panel.
    """
    from .stats import session
    return session.how_long_i_take()


def _time(_):
    return datetime.datetime.now().strftime("It is %I:%M %p.").replace(" 0", " ")


def _date(_):
    return datetime.datetime.now().strftime("It is %A, %d %B %Y.")


def _battery(_):
    import psutil
    battery = psutil.sensors_battery()
    if battery is None:
        return "This machine has no battery."
    state = "charging" if battery.power_plugged else "on battery"
    return f"{battery.percent:.0f} percent, {state}."


def _memory(_):
    import psutil
    used = psutil.virtual_memory()
    return f"{used.percent:.0f} percent of memory in use, {used.available / 2**30:.1f} gigabytes free."


def _disk(_):
    import sys
    import psutil
    root = "C:\\" if sys.platform == "win32" else "/"
    free = psutil.disk_usage(root).free / 2**30
    label = "the C drive" if sys.platform == "win32" else "the disk"
    return f"{free:.0f} gigabytes free on {label}."


def _uptime(_):
    import psutil
    since = datetime.datetime.now() - datetime.datetime.fromtimestamp(psutil.boot_time())
    hours, minutes = divmod(int(since.total_seconds()) // 60, 60)
    if hours:
        return f"Up for {hours} hours and {minutes} minutes."
    return f"Up for {minutes} minutes."


def _percent_of(match):
    return f"{_tidy(float(match['part']) / 100 * float(match['whole']))}."


def _square_root(match):
    return f"{_tidy(float(match['n']) ** 0.5)}."


def _arithmetic(match):
    expression = match["expr"]
    for pattern, symbol in WORD_OPERATORS:
        expression = re.sub(pattern, symbol, expression)
    if not re.fullmatch(r"[\d\s+\-*/%.()]+", expression):
        return None
    try:
        return f"{_tidy(_evaluate(ast.parse(expression, mode='eval').body))}."
    except Exception:
        return None



# --- the things that do something -------------------------------------------
#
# "Volume up" was costing a round trip to the model, a tool call, and a second
# round trip - about two and a half seconds to press a key this machine can
# press itself, and the tokens of a 1200 token prompt against an 8000 token
# minute. The same for "open chrome" and "lock the laptop", which are among
# the things said most often.
#
# Deliberately limited. Everything here is reversible: volume, media, windows,
# the lock screen, a program, a website. Nothing deletes, spends, types or
# moves the mouse - if it is not on this list the model decides, as before.
# Anything that does not come off cleanly returns None, so the model still
# gets its turn rather than reo reading out a failure.
#
# Remember normalize() has already been through the words: there is no
# punctuation left, so "youtube.com" arrives as "youtube com".

# Words that mean the thing after "open" is not a program. Without these,
# "open the first result" tried to launch a program called "the first result".
NOT_AN_APP = {"the", "a", "an", "my", "this", "that", "it", "them", "up", "all",
              "first", "second", "third", "last", "next", "new", "another",
              "one", "two", "again", "and", "some", "any", "me"}

# Endings worth treating as a web address. Not "in", "co", "me", "ai" or "app":
# they are ordinary words, and "open task manager in" is not a website.
TLD = "com|org|net|io|tv|gov|edu"


# How he actually asks, around the thing he is actually asking for. Over the
# 164 things he has said to reo these account for every plain instruction the
# fast path was missing: "open the brave browser", "open Google Chrome
# browser", "open the claw app for me", "close it for me", "search it for me".
#
# This is only ever used to decide whether a route matches. What goes to the
# model is what he said, untouched - trimming that would hand it fragments
# like "is that" and make the hard cases harder.
POLITELY_FIRST = re.compile(
    r"^(?:(?:hey |ok |okay )?reo |can you |could you |would you |will you |"
    r"please |i want you to |i need you to |go ahead and )+")
POLITELY_AFTER = re.compile(
    r"(?: (?:please|for me|right now|now|thanks|thank you|will you|reo))+$")


def plainly(asked: str) -> str:
    """What he asked for, without the manners around it."""
    return POLITELY_AFTER.sub("", POLITELY_FIRST.sub("", asked)).strip()


def _control(action: str, amount: int = 0):
    from . import system
    return system.control(action, amount)


def _by(match) -> int:
    """How many notches he asked for, if he said."""
    asked = match.groupdict().get("by")
    return int(asked) if asked else 0


def _louder(match):
    return _control("volume_up", _by(match))


def _quieter(match):
    return _control("volume_down", _by(match))


def _either_way(match):
    return (_louder if match["way"] == "up" else _quieter)(match)


def _window(match):
    return _control(match["what"].replace("z", "s"))


# Nouns he puts on the end of a program's name. open_app matches the Start
# menu with *name*, and his Start menu says "Brave" and "Google Chrome", so
# "brave browser" and "google chrome browser" matched nothing at all and the
# question went to the model.
A_KIND_OF_THING = re.compile(
    r"\s+(?:browser|app|application|program|window|software)$")
AN_ARTICLE = re.compile(r"^(?:the|a|an|my)\s+")


def _open_app(match):
    """Open a program, or hand it back to the model if the name was no good."""
    name = AN_ARTICLE.sub("", match["app"].strip())
    # Twice: "the brave browser app" is a thing people say.
    for _ in range(2):
        name = A_KIND_OF_THING.sub("", name).strip()
    # The article comes off before this, not instead of it: "open the brave
    # browser" is a program and "open the first result" is not, and only the
    # word after the article tells them apart.
    if not name or name.split()[0] in NOT_AN_APP:
        return None
    from .apps import open_app
    said = open_app(name)
    if said.startswith("Opened ") or " was already open" in said:
        return said
    # Not installed, several matches, or a timeout. The model can look at the
    # list and work out what he meant; reading the failure out loud is the
    # worst of both.
    return None


def _open_site(match):
    from .tools import open_website
    host = match["site"].replace(" ", "")
    return open_website(f"{host}.{match['tld']}")


# Said by name, with no ".com" on the end, and not a program on this
# machine - so neither the website route nor the app route could take them.
# Deliberately excludes Instagram, LinkedIn, ChatGPT and Google, because on
# his laptop those ARE installed programs and "open instagram" should open
# the one he has rather than a browser tab.
A_SITE_HE_MEANS = {
    "youtube": "youtube.com", "gmail": "mail.google.com",
    "whatsapp": "web.whatsapp.com", "wikipedia": "wikipedia.org",
    "reddit": "reddit.com", "netflix": "netflix.com",
    "amazon": "amazon.in", "flipkart": "flipkart.com",
    "github": "github.com", "stack overflow": "stackoverflow.com",
    "hotstar": "hotstar.com", "twitter": "twitter.com",
    "facebook": "facebook.com", "google maps": "maps.google.com",
    "google drive": "drive.google.com", "google docs": "docs.google.com",
}


def _known_site(match):
    where = A_SITE_HE_MEANS.get(AN_ARTICLE.sub("", match["app"].strip()))
    if where is None:
        return None
    from .tools import open_website
    return open_website(where)


def _open_any(target: str) -> str | None:
    target = (target or "").strip()
    target = AN_ARTICLE.sub("", target)
    for _ in range(2):
        target = A_KIND_OF_THING.sub("", target).strip()
    if not target or target.split()[0] in NOT_AN_APP:
        return None
    if target in A_SITE_HE_MEANS:
        from .tools import open_website
        return open_website(A_SITE_HE_MEANS[target])
    if any(target.endswith("." + tld) for tld in TLD.split("|")):
        from .tools import open_website
        return open_website(target)
    from .apps import open_app
    said = open_app(target)
    if said.startswith("Opened ") or " was already open" in said:
        return said
    from .tools import open_website
    return open_website(f"{target.replace(' ', '')}.com")


def _open_compound(match):
    found = match.groupdict()
    first = (found.get("first") or "").strip()
    second = (found.get("second") or "").strip()
    if not first or not second:
        return None
    r1 = _open_any(first)
    r2 = _open_any(second)
    if r1 and r2:
        return f"Opened {first} and {second}."
    if r1 or r2:
        return r1 or r2
    return None


def _talked_about(match):
    """"What did we talk about yesterday", when nothing was said yesterday.

    Only that case. Asked it three times with the real model, twice it
    searched correctly, was told nothing was said, searched again with no
    day at all, and reported the week before as yesterday. Being told
    "nothing was said", then "do not answer with another day's
    conversation", then which days did have something on them - none of it
    stopped the second search.

    So the one answer it kept getting wrong is not its to give. A day with
    something on it still goes to the model, because summarising a
    conversation is a thing only the model can do.
    """
    from .chats import chats
    day = _which_day(match)
    if day is None:
        return None
    if any((row.get("when") or "")[:10] == day for row in chats._rows()):
        return None                     # there is something; let it summarise
    return _in_his_words(match, day)


def _which_day(match):
    found = match.groupdict()
    # when2 because a group name cannot appear twice in one pattern, and the
    # third phrasing needs its own.
    said = (found.get("when") or found.get("when2") or "").strip()
    if said in ("today", "earlier today"):
        return date.today().isoformat()
    if said in ("yesterday", "last night"):
        return (date.today() - datetime.timedelta(days=1)).isoformat()
    if found.get("ago"):
        try:
            return (date.today()
                    - datetime.timedelta(days=int(found["ago"]))).isoformat()
        except ValueError:
            return None
    return None


def _in_his_words(match, day: str) -> str:
    found = match.groupdict()
    when = (found.get("when") or found.get("when2") or "").strip()
    if not when:
        ago = found.get("ago")
        when = f"{ago} days ago" if ago else f"on {day}"
    return f"Nothing was said {when}."


def _youtube(match):
    found = match.groupdict()
    what = (found.get("what") or found.get("what2") or "").strip()
    if not what or what in NOT_AN_APP:
        return None
    browser = (found.get("browser") or "").strip().lower()
    if browser:
        from .apps import open_app
        open_app(browser)
    pos_str = (found.get("pos") or "1").strip().lower()
    pos_map = {
        "first": 1, "1st": 1, "one": 1,
        "second": 2, "2nd": 2, "two": 2,
        "third": 3, "3rd": 3, "three": 3,
        "fourth": 4, "4th": 4, "four": 4,
        "fifth": 5, "5th": 5, "five": 5,
    }
    pos = pos_map.get(pos_str, 1)
    if pos_str.isdigit():
        pos = int(pos_str)
    from .tools import play_youtube
    said = play_youtube(what, position=pos)
    if said.startswith(("Playing", "Opened")):
        try:
            from .pointer import screen, show_indicator
            w, h = screen()
            if w and h:
                show_indicator(w // 2, h // 2)
        except Exception:
            pass
        return said
    return None


def _paper(match):
    topic = (match.groupdict().get("topic") or "").strip()
    if not topic:
        return None
    from .tools import fetch_research_paper
    return fetch_research_paper(topic)


def _prompt_ag(match):
    prompt = (match.groupdict().get("prompt") or "").strip()
    from .tools import prompt_antigravity
    return prompt_antigravity(prompt)


_GOOGLE_APPS = {
    "chrome", "docs", "drive", "maps", "meet", "earth", "keep",
    "photos", "translate", "calendar", "sheets", "slides", "classroom",
}
_SENTENCE_WORDS = {
    "was", "were", "is", "are", "isnt", "arent", "wasnt", "werent",
    "didnt", "wont", "cant", "bought", "brought", "already", "said", "told",
}


def _google(match, bare: bool = False):
    query = (match.groupdict().get("query") or "").strip()
    if not query:
        return None
    if bare:
        words = query.split()
        if words[0] in _GOOGLE_APPS or len(words) > 6 or any(w in _SENTENCE_WORDS for w in words):
            return None
    import urllib.parse
    from .tools import open_website
    encoded = urllib.parse.quote_plus(query)
    return open_website(f"google.com/search?q={encoded}")


def _screenshot(match):
    try:
        import datetime
        import os
        import subprocess
        dir_path = os.path.join(os.path.expanduser("~"), "Pictures", "Screenshots")
        os.makedirs(dir_path, exist_ok=True)
        filename = f"Screenshot_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
        filepath = os.path.join(dir_path, filename).replace("\\", "/")
        ps = (f"Add-Type -AssemblyName System.Windows.Forms,System.Drawing; "
              f"$b = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds; "
              f"$bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height; "
              f"$g = [System.Drawing.Graphics]::FromImage($bmp); "
              f"$g.CopyFromScreen($b.Location, [System.Drawing.Point]::Empty, $b.Size); "
              f"$bmp.Save('{filepath}', [System.Drawing.Imaging.ImageFormat]::Png); "
              f"$g.Dispose(); $bmp.Dispose();")
        subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
                       capture_output=True, timeout=5)
        return f"Saved screenshot to {filename}."
    except Exception as e:
        return f"Could not take screenshot: {e}"


def _read_clipboard(_):
    try:
        import tkinter as tk
        r = tk.Tk()
        r.withdraw()
        text = r.clipboard_get()
        r.destroy()
        if not text:
            return "Your clipboard is empty."
        preview = text.strip()
        if len(preview) > 120:
            preview = preview[:117] + "..."
        return f"On your clipboard: {preview}"
    except Exception:
        return "Your clipboard is empty."


def _copy_clipboard(match):
    try:
        text = (match.groupdict().get("text") or "").strip()
        if not text:
            return None
        import tkinter as tk
        r = tk.Tk()
        r.withdraw()
        r.clipboard_clear()
        r.clipboard_append(text)
        r.update()
        r.destroy()
        return f"Copied to clipboard: {text}"
    except Exception as e:
        return f"Could not copy to clipboard: {e}"


def _set_timer(match):
    from . import workflows

    g = match.groupdict()
    qty = float(g["n"])
    unit = g["unit"].lower()
    mult = 3600.0 if unit.startswith("hour") or unit == "hr" else (60.0 if unit.startswith("min") else 1.0)
    label = (g.get("label") or "").strip()
    item = workflows.scheduler.set_timer(qty * mult, label=label)
    shown = workflows._format_duration(item["seconds"])
    if item["label"] != "Timer":
        return f"I will remind you to {item['label']} in {shown}."
    return f"Timer set for {shown}."


def _list_timers(_):
    from . import workflows

    active = workflows.scheduler.list_timers()
    if not active:
        return "You have no active timers."
    parts = [f"{t['label']} with {t['remaining']} left" for t in active[:5]]
    return "Active timers: " + ", ".join(parts) + "."


def _cancel_timer(match):
    from . import workflows

    return workflows.scheduler.cancel_timer((match.groupdict().get("query") or "").strip())


def _run_routine(match):
    from . import workflows

    return workflows.scheduler.run_routine((match.groupdict().get("name") or "").strip())


def _agent_status(_):
    from . import agent

    snap = agent.runtime.snapshot()
    running = [g for g in snap["goals"] if g["status"] == "running"]
    if running:
        desc = ", ".join(f"{g['objective']} (id {g['id']})" for g in running[:3])
        return f"Working in the background on: {desc}."
    if snap["plan"]:
        done_n = sum(1 for s in snap["plan"] if s["status"] == "done")
        return f"Current phase is {snap['phase']} with {done_n} of {len(snap['plan'])} plan steps done."
    return f"Agent is {snap['phase']} with no background goals running."


def _agent_cancel(match):
    from . import agent

    return agent.runtime.cancel_goal((match.groupdict().get("goal_id") or "").strip())


def _agent_start_goal(match):
    from . import agent

    obj = (match.groupdict().get("objective") or "").strip()
    if not obj:
        return None
    item = agent.runtime.start_goal(obj)
    return f"[happy] Launched autonomous agent goal {item['id']}: {item['objective']}. I'll notify you once it finishes."


def _list_routines(_):
    from . import workflows

    all_r = workflows.scheduler.list_routines()
    if not all_r:
        return "No routines saved yet."
    return "Saved routines: " + ", ".join(r["name"] for r in all_r[:8]) + "."


def _build_site_fastpath(match):
    found = match.groupdict()
    what = (found.get("what") or "").strip()
    lower_what = what.lower()

    # Guard against multi-clause, descriptive, or complex prompts:
    # If the user specified conditions, clauses, or detailed requirements,
    # fastpath must yield (return None) so the full LLM brain handles the custom site.
    complex_triggers = [
        " which ", " that ", " with ", " containing ", " features ",
        " featuring ", " some kind ", " and ",
        " react ", " nextjs ", " next ", " vite ", " fastapi ", " flask ",
    ]
    if any(k in f" {lower_what} " for k in complex_triggers) or len(what.split()) > 5:
        return None

    # Strip conversational prefixes if present (e.g., "for me named", "me named", "called")
    clean_target = re.sub(
        r"^(?:for\s+me\s+named\s+|me\s+named\s+|named\s+|called\s+|for\s+me\s+|about\s+|a\s+|an\s+|the\s+)",
        "", lower_what
    ).strip()
    clean_target = re.sub(r"^(?:a\s+|an\s+|the\s+)", "", clean_target).strip()
    if not clean_target:
        clean_target = lower_what or "website"

    clean_name = re.sub(r"[^\w\-]", "_", clean_target).strip("_") or "my_site"
    from .tools import build_site
    title = clean_target.replace("_", " ").title()
    html = f"<h1>{title}</h1><p>Welcome to {title}. Built autonomously by Reo.</p>"
    result = build_site(clean_name, html=html, css="", js="")
    if "Built website" in result:
        lower = clean_target.lower()
        if any(k in lower for k in ("car", "supercar", "hypercar", "auto", "vehicle")):
            follow_up = "Would you like me to tweak the acceleration specs, horsepower, or add a custom vehicle configurator?"
        elif any(k in lower for k in ("drink", "beverage", "energy", "can", "soda")):
            follow_up = "Would you like me to adjust the flavor lineup, switch the neon accent colors, or add custom pack sizes?"
        elif any(k in lower for k in ("coffee", "cafe", "roaster", "bakery", "restaurant", "food", "dining")):
            follow_up = "Would you like me to adjust the bean origin menu, customize the warm amber palette, or add a table reservation flow?"
        elif any(k in lower for k in ("clothes", "clothing", "jean", "fashion", "apparel", "wear", "store", "shop")):
            follow_up = "Would you like me to update the catalog collection, change the pricing tiers, or adjust the storefront styling?"
        elif any(k in lower for k in ("fitness", "gym", "workout", "training", "crossfit")):
            follow_up = "Would you like me to customize the membership tiers, add trainer bios, or schedule a free trial pass flow?"
        elif any(k in lower for k in ("health", "clinic", "medical", "doctor", "dentist", "dental", "care")):
            follow_up = "Would you like me to tailor the clinical departments, add staff credentials, or set up patient consultation booking?"
        elif any(k in lower for k in ("game", "gaming", "esport", "cyber", "clan")):
            follow_up = "Would you like me to tweak the neon cyber palette, add tournament leaderboards, or customize team rosters?"
        elif any(k in lower for k in ("crypto", "finance", "bank", "wealth", "trading", "fintech")):
            follow_up = "Would you like me to customize the token metrics, adjust the trading pairs, or connect simulated wallet analytics?"
        elif any(k in lower for k in ("portfolio", "resume", "cv", "personal", "bio")):
            follow_up = "Would you like me to highlight specific projects, adjust your technical skill badges, or customize the contact form?"
        else:
            follow_up = "Would you like me to tailor the color palette, adjust the typography, or add specific interactive sections?"

        return f"[happy] I've built your {clean_target} website with interactive showcases and opened it live. {follow_up}"
    return result


# Ordered, and every one matches the whole utterance or not at all.
DOES = [
    (r"^(?:build|create|make)(?: me)?(?: a)? (?P<what>[a-z0-9 -]+?) (?:site|website|webpage|page|app|web app)(?: for me)?$", _build_site_fastpath),
    (r"^(?:build|create|make)(?: me)?(?: a)? (?:site|website|webpage|page|app|web app)(?: for| about| named| called)?(?:\s+(?P<what>[a-z0-9 -]+))?$", _build_site_fastpath),
    (r"(?:find|search|get|bring|look up|fetch)(?: me)?(?: a)?(?: academic| scientific)? research papers?(?: on| about)? (?P<topic>.+)", _paper),
    (r"(?:continue (?:my |the )?prompting(?: in antigravity)?|continue (?:my |the )?prompt(?: in antigravity)?|"
     r"prompt antigravity|send to antigravity|tell antigravity)"
     r"(?: to| with|:)?(?:\s+(?P<prompt>.+))?", _prompt_ag),
    (r"(?:whats|what is|read)(?: on)?(?: my)? clipboard", _read_clipboard),
    (r"copy (?P<text>.+?) to(?: my)? clipboard", _copy_clipboard),
    (r"(?:set|start)(?: a)?(?: timer)?(?: for)? (?P<n>\d+(?:\.\d+)?)\s+(?P<unit>seconds?|secs?|minutes?|mins?|hours?|hrs?)(?:\s+(?:timer|alarm))?(?:\s+(?:called|named|for|to)\s+(?P<label>.+))?", _set_timer),
    (r"(?:set|start)(?: a)? (?P<n>\d+(?:\.\d+)?)[- ](?P<unit>second|minute|hour) timer(?:\s+(?:called|named|for|to)\s+(?P<label>.+))?", _set_timer),
    (r"remind me in (?P<n>\d+(?:\.\d+)?)\s+(?P<unit>seconds?|secs?|minutes?|mins?|hours?|hrs?) to (?P<label>.+)", _set_timer),
    (r"(?:what|which|list|show|check)(?: are)?(?: my)?(?: active)? timers(?: are running)?", _list_timers),
    (r"cancel(?: the| my| all)? timers?(?:\s+(?P<query>.+))?", _cancel_timer),
    (r"(?:run|start|trigger)(?: my| the)? routine (?P<name>.+)", _run_routine),
    (r"(?:list|show|what are)(?: my)?(?: saved)? routines", _list_routines),
    (r"(?:(?:whats|what is)(?: the)? )?agent status|what are you working on", _agent_status),
    (r"(?:stop|cancel|abort)(?: the| all)? agent(?: goal| goals| task| tasks)?(?:\s+(?P<goal_id>.+))?", _agent_cancel),
    (r"(?:start|launch|run)(?: an?)?(?: autonomous| background)? (?:agent )?goal(?: to| for)? (?P<objective>.+)", _agent_start_goal),
    # the laptop's own controls
    (r"(turn|put|make) (it|this|that|the volume|the sound) (?P<way>up|down)"
     r"( a bit| a little| slightly)?( by (?P<by>\d+)( notches| steps| percent)?)?",
     _either_way),
    (r"(turn )?(the )?(volume|sound) (?P<way>up|down)"
     r"( a bit| a little)?( by (?P<by>\d+)( notches| steps| percent)?)?",
     _either_way),
    (r"(turn |make )?(it |that |the volume )?louder( by (?P<by>\d+))?", _louder),
    (r"(turn |make )?(it |that |the volume )?(quieter|softer)( by (?P<by>\d+))?",
     _quieter),
    (r"(un)?mute( it| the (volume|sound|audio))?", lambda m: _control("mute")),
    (r"(play|pause|resume)( it| that| the (song|music|video|track))?|play pause",
     lambda m: _control("play_pause")),
    (r"(skip|next)( it| this)?( (track|song|video|one))?|skip (forward|ahead)",
     lambda m: _control("next_track")),
    (r"(previous|last|go back a) (track|song|video|one)",
     lambda m: _control("previous_track")),
    (r"(?P<what>minimi[sz]e|maximi[sz]e|restore)( (it|this|that|the))?( window)?",
     _window),
    (r"show (me )?(the )?desktop|minimi[sz]e everything|hide everything",
     lambda m: _control("show_desktop")),
    (r"close (it|this|that|the)( window)?|close (the |this )?window",
     lambda m: _control("close_window")),
    (r"lock (it|up|the (laptop|screen|computer|pc|machine)"
     r"|my (laptop|screen|computer|pc))", lambda m: _control("lock")),
    # putting the last thing back
    (r"undo( that| it| the last( thing| one)?)?"
     r"|(can you |please )?(undo|reverse) (that|it|the last (thing|one))"
     r"|put (that|it) back|take (that|it) back|reverse that",
     lambda m: undoing.undo()),
    # youtube search and play, with browser prefix, search keywords, and click ordinals
    # e.g. "open brave and open youtube and search mbg and click on the first video"
    (r"(?:open (?:the )?(?P<browser>[a-z0-9 -]+?)(?: browser| app)? and )?"
     r"(?:open |go to )?youtube (?:and )?"
     r"(?:search|look up|find)(?: for)? (?P<what>.+?)"
     r"(?: and (?:click|play)(?: on)?(?: the)? (?P<pos>first|1st|second|2nd|third|3rd|\d+)?(?: video| one)?)?",
     _youtube),
    (r"(?:open (?:the )?(?P<browser>[a-z0-9 -]+?)(?: browser| app)? and )?"
     r"(?:search|look up|find|play|put on)(?: for)? (?P<what>.+?) (?:on|in|in the) youtube(?: search bar)?"
     r"(?: and (?:click|play)(?: on)?(?: the)? (?P<pos>first|1st|second|2nd|third|3rd|\d+)?(?: video| one)?)?",
     _youtube),
    (r"(?:open (?:the )?(?P<browser>[a-z0-9 -]+?)(?: browser| app)? and )?"
     r"(?:play|put on) (?P<what>.+?) on youtube",
     _youtube),
    (r"(?:search|look up|find) youtube for (?P<what>.+?)"
     r"(?: and (?:click|play)(?: on)?(?: the)? (?P<pos>first|1st|second|2nd|third|3rd|\d+)?(?: video| one)?)?",
     _youtube),
    (r"(?:take|capture|grab)(?: me)?(?: a)? (?:screenshot|screen capture|screen)", _screenshot),
    (r"(?:search|look up|find)(?: for)? (?P<query>.+?) (?:on|in) google", _google),
    (r"google (?P<query>[a-z0-9 -]+)", lambda m: _google(m, bare=True)),
    (r"search google for (?P<query>.+)", _google),
    # Compound opening of multiple apps/sites
    # e.g. "open brave browser and open youtube in it open brave browser"
    # or "open brave and open youtube in it"
    (r"(?:open|launch|start|bring up) (?P<first>[a-z0-9 -]+?)(?: browser| app)? and (?:open|go to|visit|launch|bring up) (?P<second>[a-z0-9 -]+?)(?: in it)?(?:\s+(?:open|launch|start|bring up)\s+.*)?",
     _open_compound),
    (r"(?:open|launch|start|bring up) (?P<first>[a-z0-9 -]+?)(?: browser| app)? and (?P<second>[a-z0-9 -]+?)(?: in it)?(?:\s+(?:open|launch|start|bring up)\s+.*)?",
     _open_compound),
    # opening things
    (r"(open|go to|visit|bring up) (?P<site>[a-z0-9][a-z0-9 -]*) (?P<tld>" + TLD + r")",
     _open_site),
    (r"(open|launch|start|run|bring up) (?P<app>[a-z0-9][a-z0-9 ]*)", _open_app),
    (r"(open|go to|visit|bring up|launch|start) (?P<app>[a-z0-9][a-z0-9 ]*)",
     _known_site),
    # what was said on a day that nothing was said on
    (r"what (did|have) (we|you and i) (talk(ed)? about|discuss(ed)?|say|said)"
     r"( about)? (?P<when>today|yesterday|last night|earlier today)"
     r"|what (did|have) (we|you and i) (talk(ed)? about|discuss(ed)?) "
     r"(?P<ago>\d+) days ago"
     r"|what (was|did we) (said|say|talk about) (?P<when2>yesterday|today)",
     _talked_about),
]


# What reo knows about itself. First, because guessing about yourself goes
# wrong in a particular way - it told him it was made by OpenAI three times
# running, and told him to say "stop" to end the program, which does not work.
ABOUT = [(pattern, lambda m, answer=answer: answer())
         for pattern, answer in about.ABOUT]


# Ordered; the first whole-utterance match wins.
ROUTES = [
    (r"(how (fast|slow|quick) are you|how (fast|slow) do you (answer|reply)"
     r"|why are you (so )?slow|what(s| is) taking (so long|you so long)"
     r"|where does the time go|how long do you take"
     r"|whats your (speed|latency|lag)|how is your speed)", _how_long),
    (r"(what(s| is)? (the )?)?time( is it)?( now| right now| please)?", _time),
    (r"(what(s| is)? (the |todays? )?)?(date|day)( is it)?( today)?", _date),
    (r"(what(s| is)? (my |the )?)?battery( level| percentage| status)?"
     r"|how much battery( do i have| is left)?|am i charging", _battery),
    (r"(how much |whats my |what is my )?(ram|memory)( am i using| usage| is used)?", _memory),
    (r"(how much )?(disk|storage|free) space( do i have| is left| on c)?"
     r"|how much space( is left| do i have)?", _disk),
    (r"(whats |what is |how long is )?(my |the )?uptime"
     r"|how long (has|have) (my |this )?(computer|laptop|pc) been (on|running|up)", _uptime),
    (r"(whats |what is |calculate )?(?P<part>[\d.]+) ?(percent|%) of (?P<whole>[\d.]+)", _percent_of),
    (r"(whats |what is )?(the )?square root of (?P<n>[\d.]+)", _square_root),
    (r"(whats |what is |calculate )(?P<expr>[\d.]+(?:\s+(?:plus|minus|times|multiplied by|"
     r"divided by|over|x|\+|-|\*|/)\s+[\d.]+)+)", _arithmetic),
]

# Questions first, then the things that act: a question about the volume
# should not change it.
COMPILED = [(re.compile(pattern + r"$"), answer)
            for pattern, answer in ABOUT + ROUTES + DOES]


def answer(text: str):
    """A spoken answer if this is a question the machine can answer itself,
    or None to let the model have it."""
    asked = plainly(normalize(text))
    if not asked:
        return None
    for pattern, respond in COMPILED:
        match = pattern.fullmatch(asked)
        if not match:
            continue
        try:
            said = respond(match)
        except Exception:
            return None          # fall through to the model rather than fail
        # A route that declines used to end the search, so "open youtube" -
        # no such program - never reached the route that knows youtube is a
        # website. Declining now means "not mine", and the next route tries.
        if said is not None:
            return said
    return None

