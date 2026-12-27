"""Fast-path intent matcher: skip the LLM for simple, unambiguous commands (FR-A7)."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from collections.abc import Callable
from typing import Any

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Match:
    tool: str
    args: dict[str, Any]
    spoken: str


_PATTERNS: list[tuple[re.Pattern[str], str, dict[str, Any] | None, str]] = []

# -- instant commands --------------------------------------------------------------------------------
# From Freefall's command grammar (github.com/walidboulanouar/freefall, MIT): everyday moves run in milliseconds
# with no model call, through the same validation, policy and approval as everything else. Checked first.
_INSTANT: list[tuple[re.Pattern[str], str, Callable[[tuple[str, ...]], dict[str, Any] | None], str]] = []


def _i(pattern: str, tool: str, build: Callable[[tuple[str, ...]], dict[str, Any] | None], spoken: str) -> None:
    _INSTANT.append((re.compile(pattern, re.IGNORECASE), tool, build, spoken))


def _keys(keys: str) -> Callable[[tuple[str, ...]], dict[str, Any]]:
    return lambda _g: {"keys": keys}


_AMOUNTS = {"a bit": 2, "a little": 2, "slightly": 2, "a lot": 15, "way": 15, "all the way": 50}


def _scroll(g: tuple[str, ...]) -> dict[str, Any]:
    direction = (g[0] or "down").lower()
    how = (g[1] or "").strip().lower()
    amount = int(how) if how.isdigit() else _AMOUNTS.get(how, 5)
    return {"direction": direction, "amount": max(1, min(amount, 50))}


_TLDS = ("com|net|org|io|dev|ai|app|co|in|uk|us|de|fr|es|it|nl|jp|me|tv|gg|xyz|edu|gov|info|biz|site|online|"
         "store|tech|ly|to|so|sh|page|blog|news|shop|cloud|live|music|video")
_SCROLL = r"^scroll(?:\s+(up|down|left|right))?(?:\s+(a bit|a little|slightly|a lot|way|all the way|\d{1,2}))?$"

_i(_SCROLL, "ui_scroll", _scroll, "")
_i(r"^(?:page\s+)(down|up)$", "ui_hotkey", lambda g: {"keys": "page" + g[0].lower()}, "")
_i(r"^(?:next|switch)\s+tab$", "ui_hotkey", _keys("ctrl+tab"), "")
_i(r"^(?:previous|prev|last)\s+tab$", "ui_hotkey", _keys("ctrl+shift+tab"), "")
_i(r"^(?:new|open\s+a\s+new)\s+tab$", "ui_hotkey", _keys("ctrl+t"), "")
_i(r"^(?:reopen|restore)\s+(?:the\s+)?(?:closed\s+|last\s+)?tab$", "ui_hotkey", _keys("ctrl+shift+t"), "")
_i(r"^close\s+(?:this\s+|the\s+)?tab$", "ui_hotkey", _keys("ctrl+w"), "Closed the tab.")
_i(r"^zoom\s+in$", "ui_hotkey", _keys("ctrl+plus"), "")
_i(r"^zoom\s+out$", "ui_hotkey", _keys("ctrl+minus"), "")
_i(r"^(?:reset\s+zoom|actual\s+size)$", "ui_hotkey", _keys("ctrl+0"), "")
_i(r"^(?:refresh|reload)(?:\s+(?:the\s+)?page)?$", "ui_hotkey", _keys("f5"), "")
_i(r"^go\s+back$", "ui_hotkey", _keys("alt+left"), "")
_i(r"^go\s+forward$", "ui_hotkey", _keys("alt+right"), "")
_i(r"^copy(?:\s+that|\s+this|\s+it)?$", "ui_hotkey", _keys("ctrl+c"), "Copied.")
_i(r"^cut(?:\s+that|\s+this|\s+it)?$", "ui_hotkey", _keys("ctrl+x"), "Cut.")
_i(r"^paste(?:\s+(?:it|that|here))?$", "ui_hotkey", _keys("ctrl+v"), "Pasted.")
_i(r"^undo(?:\s+that)?$", "ui_hotkey", _keys("ctrl+z"), "Undone.")
_i(r"^redo(?:\s+that)?$", "ui_hotkey", _keys("ctrl+y"), "Redone.")
_i(r"^select\s+all$", "ui_hotkey", _keys("ctrl+a"), "")
_i(r"^save(?:\s+(?:it|this|the\s+file))?$", "ui_hotkey", _keys("ctrl+s"), "Saved.")
_i(r"^(?:find|search)\s+on\s+(?:this\s+)?page$", "ui_hotkey", _keys("ctrl+f"), "")
_i(r"^show\s+(?:the\s+)?desktop$", "ui_hotkey", _keys("win+d"), "")
_i(r"^press\s+([a-z0-9+\- ]{1,30})$", "ui_hotkey", lambda g: {"keys": g[0].strip().replace(" ", "")}, "")
_i(r"^type\s+[\"\u201c](.+)[\"\u201d]$", "ui_type", lambda g: {"text": g[0]}, "")
_i(r"^type\s+(?!(?:a|an|the|my|me|out|up|in|into|it)\b)([^\"]{1,80})$", "ui_type", lambda g: {"text": g[0].strip()}, "")
_i(r"^(?:open|go\s+to|visit)\s+((?:https?://)?(?:[a-z0-9-]+\.)+(?:" + _TLDS + r")(?:/\S*)?)\.?$", "browser_open",
   lambda g: {"url": g[0] if g[0].lower().startswith("http") else "https://" + g[0]}, "Opening {0}.")


def _p(pattern: str, tool: str, args: dict[str, Any] | None, spoken: str) -> None:
    _PATTERNS.append((re.compile(pattern, re.IGNORECASE), tool, args, spoken))


# Volume
_p(r"^(?:set\s+)?volume\s+(?:to\s+)?(\d{1,3})(?:\s*%)?$", "volume_set",
   None, "Setting volume to {0}%.")
_p(r"^(?:turn\s+)?(?:volume\s+)?(?:up|louder)(?:\s+(\d{1,3}))?$", "volume_set",
   {"change": 10}, "Turning volume up.")
_p(r"^(?:turn\s+)?(?:volume\s+)?(?:down|quieter|softer)(?:\s+(\d{1,3}))?$", "volume_set",
   {"change": -10}, "Turning volume down.")
_p(r"^mute$", "volume_set", {"mute": True}, "Muted.")
_p(r"^unmute$", "volume_set", {"mute": False}, "Unmuted.")

# Media playback
_p(r"^(?:play|resume|unpause)$", "media_control", {"action": "play_pause"}, "Playing.")
_p(r"^pause$", "media_control", {"action": "play_pause"}, "Paused.")
_p(r"^(?:next\s+(?:track|song)|skip)$", "media_control", {"action": "next"}, "Skipping to next track.")
_p(r"^prev(?:ious)?\s+(?:track|song)$", "media_control", {"action": "previous"}, "Previous track.")
_p(r"^stop\s+(?:music|playback|playing)$", "media_control", {"action": "stop"}, "Stopped playback.")

# Weather (no location = auto-detect)
_p(r"^(?:what(?:'s| is) the )?weather(?:\s+report)?$", "weather_get", {}, "Checking the weather.")
_p(r"^weather\s+(?:in|for|at)\s+(.+)$", "weather_get", None, "Checking weather for {0}.")

# Time
_p(r"^what(?:'s| is) the time\??$", "shell_run", {"command": "Get-Date -Format 'hh:mm:ss tt'"}, "Checking the time.")
_p(r"^what time is it\??$", "shell_run", {"command": "Get-Date -Format 'hh:mm:ss tt'"}, "Checking the time.")

# System
_p(r"^(?:lock|lock\s+(?:the\s+)?(?:pc|computer|screen))$", "power_lock", {}, "Locking the screen.")
_p(r"^(?:sleep|go\s+to\s+sleep|sleep\s+(?:the\s+)?(?:pc|computer))$", "power_action", {"action": "sleep"},
   "Putting the computer to sleep.")

# Apps
_p(r"^open\s+(.+)$", "apps_open", None, "Opening {0}.")
_p(r"^(?:launch|start|run)\s+(.+)$", "apps_open", None, "Launching {0}.")
_p(r"^close\s+(.+)$", "window_close", None, "Closing {0}.")

# Screenshot
_p(r"^(?:take\s+a\s+)?screenshot$", "screen_capture", {}, "Taking a screenshot.")

# Clipboard
_p(r"^(?:what(?:'s| is) (?:in|on) (?:my )?clipboard|show clipboard)$",
   "clipboard_read", {}, "Reading clipboard.")

# Timers
_p(r"^(?:set\s+(?:a\s+)?)?timer\s+(?:for\s+)?(.+)$", "timer_set", None, "Setting timer for {0}.")
_p(r"^(?:start\s+)?stopwatch$", "stopwatch", {"action": "start"}, "Stopwatch started.")
_p(r"^stop\s+stopwatch$", "stopwatch", {"action": "stop"}, "Stopwatch stopped.")
_p(r"^lap$", "stopwatch", {"action": "lap"}, "Lap recorded.")


def _build_args(pattern_args: dict[str, Any] | None, tool: str, groups: tuple[str, ...]) -> dict[str, Any]:
    if pattern_args is not None and not groups:
        return dict(pattern_args)

    if tool == "volume_set":
        if pattern_args and "change" in pattern_args:
            delta = int(groups[0]) if (groups and groups[0]) else abs(int(pattern_args["change"]))
            sign = 1 if int(pattern_args["change"]) >= 0 else -1
            return {"change": sign * min(delta, 100)}
        if groups and groups[0]:
            val = int(groups[0])
            return {"percent": min(val, 100)}
        if pattern_args and "mute" in pattern_args:
            return dict(pattern_args)
        return {"change": -10}

    if tool == "weather_get" and groups and groups[0]:
        return {"location": groups[0].strip()}

    if tool in ("apps_open", "window_close") and groups and groups[0]:
        name = groups[0].strip()
        if tool == "apps_open":
            return {"name": name}
        return {"title_contains": name}

    if tool == "timer_set" and groups and groups[0]:
        return {"duration": groups[0].strip(), "label": "Timer"}

    return dict(pattern_args) if pattern_args else {}


def _build_spoken(template: str, groups: tuple[str, ...]) -> str:
    try:
        return template.format(*groups) if groups else template
    except (IndexError, KeyError):
        return template


# The last instant scroll, so "again" and "a little more" can repeat it (Freefall: within 15 seconds).
_last_scroll: tuple[float, dict[str, Any]] | None = None
REPEAT_WINDOW_S = 15.0


def match(text: str) -> Match | None:
    global _last_scroll
    import time

    text = text.strip().rstrip(".!")
    if not text or len(text) > 200:
        return None
    lowered = text.lower()
    if lowered in ("again", "more", "a little more", "a bit more", "keep going", "one more time") and _last_scroll:
        at, args = _last_scroll
        if time.monotonic() - at <= REPEAT_WINDOW_S:
            if "little" in lowered or "bit" in lowered:
                args = {**args, "amount": max(1, args["amount"] // 2)}
            _last_scroll = (time.monotonic(), args)
            return Match(tool="ui_scroll", args=dict(args), spoken="")
    for pattern, tool_name, build, spoken_template in _INSTANT:
        m = pattern.match(text)
        if m:
            args = build(m.groups())
            if args is None:
                continue
            if tool_name == "ui_scroll":
                _last_scroll = (time.monotonic(), dict(args))
            return Match(tool=tool_name, args=args, spoken=_build_spoken(spoken_template, m.groups()))
    for pattern, tool_name, args_template, spoken_template in _PATTERNS:
        m = pattern.match(text)
        if m:
            groups = m.groups()
            args = _build_args(args_template, tool_name, groups)
            spoken = _build_spoken(spoken_template, groups)
            log.debug("fast-path matched %r -> %s(%s)", text, tool_name, args)
            return Match(tool=tool_name, args=args, spoken=spoken)
    return None
