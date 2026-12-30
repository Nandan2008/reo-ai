"""The tools a small local model is shown.

Reo has over 200 tools. Their schemas come to about 84,000 characters, far more than the 8,192-token window of
a 3B model running in Ollama, so the request was cut off and the model never saw most of it. A local model gets
this short list instead, in a compact form. It is also exactly the list the Reo brain is trained on
(scripts/build_core_dataset.py), so what it learned and what it is offered match.
"""

from __future__ import annotations

import copy
from typing import Any

LOCAL_TOOLS: tuple[str, ...] = (
    # apps and windows
    "apps_open", "window_close", "window_focus", "windows_list",
    # typing and clicking in any app
    "ui_snapshot", "ui_type", "ui_click", "ui_hotkey", "ui_drag", "ui_draw", "paint_picture",
    # the web
    "browser_open", "browser_snapshot", "browser_click", "browser_type", "browser_read",
    "youtube_play", "music_play", "media_control",
    # files and building things
    "files_write", "files_read", "files_list", "files_open", "files_mkdir", "file_find", "project_create", "website_build",
    "shell_run",
    # the computer
    "volume_set", "brightness_set", "wifi_toggle", "bluetooth_toggle", "power_lock", "system_status",
    "screen_capture", "screen_describe",
    # everyday help
    "weather_get", "timer_set", "reminder_set", "memory_remember", "memory_recall", "deep_research",
)

_DROP = ("maxLength", "minLength", "maxItems", "minItems", "additionalProperties", "title", "examples")


def _first_sentence(text: str, limit: int = 140) -> str:
    text = " ".join(str(text).split())
    for stop in (". ", "; "):
        if stop in text:
            text = text.split(stop, 1)[0] + "."
            break
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def _compact(node: Any) -> Any:
    if isinstance(node, dict):
        options = node.get("anyOf")
        if isinstance(options, list) and len(options) == 2 and {"type": "null"} in options:
            # "X or nothing" is just X to a local model: the field is optional either way. Saves room in its window.
            node = {**{k: v for k, v in node.items() if k not in ("anyOf", "default")},
                    **next(o for o in options if o != {"type": "null"})}
        out = {}
        for key, value in node.items():
            if key in _DROP:
                continue
            if key == "description" and isinstance(value, str):
                out[key] = _first_sentence(value, 90)
            elif key == "properties" and isinstance(value, dict):
                out[key] = {name: _compact(prop) for name, prop in value.items()}  # property names stay as they are
            else:
                out[key] = _compact(value)
        return out
    if isinstance(node, list):
        return [_compact(v) for v in node]
    return node


def _name(schema: dict[str, Any]) -> str:
    return str(schema.get("name") or schema.get("function", {}).get("name") or "")


def compact_schema(schema: dict[str, Any]) -> dict[str, Any]:
    s = copy.deepcopy(schema)
    if "function" in s:
        s["function"] = compact_schema(s["function"])
        return s
    if "description" in s:
        s["description"] = _first_sentence(s["description"])
    if "parameters" in s:
        s["parameters"] = _compact(s["parameters"])
    return s


def for_local(schemas: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The short, compact tool list for a local model, in LOCAL_TOOLS order. Connected MCP tools are left out."""
    if not schemas:
        return schemas
    by_name = {_name(s): s for s in schemas}
    return [compact_schema(by_name[n]) for n in LOCAL_TOOLS if n in by_name]
