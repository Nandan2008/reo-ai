"""Timers, reminders, and multi-step routines persisted across sessions.

Timers fire asynchronously from a lightweight daemon ticker and notify the user
via a callback (HUD + spoken alert) and/or a non-blocking Windows notification.
Routines map a short spoken name (e.g. 'morning mode') to an ordered list of
commands executed sequentially through Reo's fastpath/tool/brain pipeline.
"""
from __future__ import annotations

import json
import subprocess
import threading
import time
import uuid
from pathlib import Path
from typing import Callable

PATH = Path(__file__).resolve().parent.parent / "workflows.json"
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _format_duration(seconds: float) -> str:
    """Format remaining seconds concisely for speech and HUD display."""
    secs = max(0, int(round(seconds)))
    if secs < 60:
        return f"{secs}s"
    mins, rem = divmod(secs, 60)
    if mins < 60:
        return f"{mins}m {rem}s" if rem else f"{mins}m"
    hrs, mins = divmod(mins, 60)
    return f"{hrs}h {mins}m" if mins else f"{hrs}h"


def _notify_windows(title: str, body: str) -> None:
    """Display a non-blocking Windows balloon tip without external deps."""
    ps = (
        "Add-Type -AssemblyName System.Windows.Forms,System.Drawing; "
        "$n = New-Object System.Windows.Forms.NotifyIcon; "
        "$n.Icon = [System.Drawing.SystemIcons]::Information; "
        "$n.Visible = $true; "
        f"$n.ShowBalloonTip(5000, $env:REO_NOTIFY_TITLE, $env:REO_NOTIFY_BODY, "
        "[System.Windows.Forms.ToolTipIcon]::Info); "
        "Start-Sleep -Seconds 2; $n.Dispose()"
    )
    import os
    env = dict(os.environ, REO_NOTIFY_TITLE=title[:60], REO_NOTIFY_BODY=body[:220])
    try:
        subprocess.Popen(
            ["powershell", "-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden", "-Command", ps],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=_NO_WINDOW, env=env,
        )
    except Exception:
        pass


class WorkflowScheduler:
    """Thread-safe timer, reminder, and routine manager backed by JSON on disk."""

    def __init__(self, path: Path | str = PATH):
        self.path = Path(path)
        self._lock = threading.RLock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._on_trigger: Callable[[dict], None] | None = None
        data = self._load()
        self._timers: list[dict] = data.get("timers", [])
        self._routines: dict[str, list[str]] = data.get("routines", {})

    def _load(self) -> dict:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {"timers": [], "routines": {}}
        if not isinstance(raw, dict):
            return {"timers": [], "routines": {}}
        now = time.time()
        timers = [
            t for t in raw.get("timers", [])
            if isinstance(t, dict) and t.get("fire_at", 0) > now
        ]
        routines = {
            str(k).strip().lower(): [str(s).strip() for s in v if str(s).strip()]
            for k, v in (raw.get("routines") or {}).items()
            if isinstance(k, str) and isinstance(v, list) and v
        }
        return {"timers": timers, "routines": routines}

    def _save(self) -> None:
        try:
            payload = {"timers": self._timers, "routines": self._routines}
            self.path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        except OSError as e:
            print(f"  [workflows] could not save: {e}")

    def start(self, on_trigger: Callable[[dict], None] | None = None) -> None:
        """Start background timer polling thread if not already running."""
        with self._lock:
            if on_trigger is not None:
                self._on_trigger = on_trigger
            if self._thread is not None and self._thread.is_alive():
                return
            self._stop.clear()
            self._thread = threading.Thread(
                target=self._run_loop, daemon=True, name="reo-workflows"
            )
            self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=1.5)

    def _run_loop(self) -> None:
        while not self._stop.is_set():
            self.check_due()
            self._stop.wait(0.5)

    def check_due(self) -> list[dict]:
        """Pop any expired timers and invoke notifications/callbacks."""
        now = time.time()
        fired: list[dict] = []
        with self._lock:
            remaining = []
            for t in self._timers:
                if t.get("fire_at", 0) <= now:
                    fired.append(t)
                else:
                    remaining.append(t)
            if fired:
                self._timers = remaining
                self._save()
            cb = self._on_trigger

        for t in fired:
            label = t.get("label") or "Timer"
            msg = f"Reminder: {label}" if label != "Timer" else "Your timer is up."
            print(f"  [workflows] {msg}")
            if cb is not None:
                try:
                    cb(t)
                except Exception as e:
                    print(f"  [workflows] trigger callback error: {e}")
            else:
                _notify_windows("Reo Reminder", msg)
        return fired

    # --- Timers & Reminders -------------------------------------------------

    def set_timer(self, seconds: float, label: str = "") -> dict:
        secs = max(1.0, float(seconds))
        clean_label = " ".join((label or "").split()).strip() or "Timer"
        item = {
            "id": uuid.uuid4().hex[:6],
            "label": clean_label,
            "seconds": round(secs, 1),
            "fire_at": time.time() + secs,
        }
        with self._lock:
            self._timers.append(item)
            self._timers.sort(key=lambda t: t["fire_at"])
            self._save()
        return item

    def list_timers(self) -> list[dict]:
        now = time.time()
        with self._lock:
            self._timers = [t for t in self._timers if t.get("fire_at", 0) > now]
            return [
                {
                    "id": t["id"],
                    "label": t["label"],
                    "remaining_seconds": max(0, round(t["fire_at"] - now)),
                    "remaining": _format_duration(t["fire_at"] - now),
                }
                for t in self._timers
            ]

    def cancel_timer(self, query: str = "") -> str:
        q = (query or "").strip().lower()
        with self._lock:
            if not self._timers:
                return "There are no active timers."
            if not q or q == "all":
                count = len(self._timers)
                self._timers.clear()
                self._save()
                return f"Cancelled {count} timer{'s' if count != 1 else ''}."
            for i, t in enumerate(self._timers):
                if q == t["id"].lower() or q in t["label"].lower():
                    removed = self._timers.pop(i)
                    self._save()
                    return f"Cancelled '{removed['label']}'."
            return f"No timer matching '{query}'."

    # --- Named Routines (Macros) --------------------------------------------

    def save_routine(self, name: str, steps: list[str]) -> str:
        key = " ".join((name or "").lower().split()).strip()
        clean_steps = [" ".join(str(s).split()).strip() for s in (steps or []) if str(s).strip()]
        if not key:
            return "Provide a routine name."
        if not clean_steps:
            return "Provide at least one step for the routine."
        with self._lock:
            self._routines[key] = clean_steps
            self._save()
        return f"Saved routine '{key}' with {len(clean_steps)} step(s)."

    def list_routines(self) -> list[dict]:
        with self._lock:
            return [
                {"name": name, "steps": list(steps)}
                for name, steps in sorted(self._routines.items())
            ]

    def delete_routine(self, name: str) -> str:
        key = " ".join((name or "").lower().split()).strip()
        with self._lock:
            if key not in self._routines:
                return f"No routine named '{name}'."
            del self._routines[key]
            self._save()
        return f"Deleted routine '{key}'."

    def run_routine(self, name: str, executor: Callable[[str], str] | None = None) -> str:
        key = " ".join((name or "").lower().split()).strip()
        with self._lock:
            steps = list(self._routines.get(key, []))
        if not steps:
            return f"No routine named '{name}'."

        if executor is None:
            from . import fastpath
            def executor(cmd: str) -> str:
                quick = fastpath.answer(cmd)
                if quick is not None:
                    return quick
                from .apps import open_app
                return open_app(cmd)

        outcomes = []
        for step in steps:
            try:
                res = str(executor(step))
            except Exception as e:
                res = f"Error: {e}"
            outcomes.append(f"{step} -> {res}")
        return f"Ran routine '{key}' ({len(steps)} steps): " + "; ".join(outcomes[:4])


scheduler = WorkflowScheduler()
