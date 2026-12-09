"""reo's window, as a web page in a native frame.

Tkinter has no alpha, no gradients and no blur, so the reactor was concentric
circles pretending to glow. A WebView does have those, and the assistants that
look good use exactly this trick - a local HTML page hosted in a desktop window.

Same interface as the Tk Display, so main() does not care which is in use.
"""
import json
import os
import queue
import re
import threading
import time
import webbrowser
from pathlib import Path

import webview

from . import config, providers, workspace
from .stats import session as stats

PAGE = Path(__file__).resolve().parent / "hud" / "index.html"
_window = None          # kept out of the exposed object on purpose


_CONFIG_ENV_MAP = {
    "ALLOW_SHELL": "REO_ALLOW_SHELL",
    "ALLOW_MOUSE": "REO_ALLOW_MOUSE",
    "AUTO_UNMUTE": "REO_AUTO_UNMUTE",
}


def _persist_env_flag(env_key: str, val_str: str) -> None:
    """Update or append an env key in .env cleanly without altering other keys."""
    env_path = Path(__file__).resolve().parent.parent / ".env"
    if not env_path.exists():
        return
    try:
        lines = env_path.read_text(encoding="utf-8", errors="ignore").splitlines()
        pattern = re.compile(rf"^\s*{re.escape(env_key)}\s*=")
        updated = False
        new_lines = []
        for line in lines:
            if pattern.match(line):
                new_lines.append(f"{env_key}={val_str}")
                updated = True
            else:
                new_lines.append(line)
        if not updated:
            new_lines.append(f"{env_key}={val_str}")
        env_path.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
    except OSError:
        pass


class Bridge:
    """What the page may ask for. The page pulls; python never pushes.

    WebView2 only allows calls from its own UI thread, and evaluate_js from a
    worker filled the console with COM errors. Letting the page poll turns that
    round: every call arrives on the thread WebView2 wants.
    """

    def __init__(self):
        # Deliberately no window attribute: pywebview walks every attribute of
        # the object it exposes, and a window here sent it recursing through
        # the native widget tree until the stack ran out.
        self._pending = queue.Queue()
        self._commands = queue.Queue()
        self._subtitle = ""

    # --- called from the page ---------------------------------------------

    def send_command(self, text: str) -> bool:
        """Receive a user prompt from the HUD command bar."""
        if text and text.strip():
            self._commands.put(text.strip())
            return True
        return False

    def unmute(self) -> bool:
        """Unmute recording endpoint if muted in Windows."""
        try:
            from .listen import ensure_unmuted
            return ensure_unmuted(force=True)
        except Exception:
            return False

    def get_jarvis_tools(self):
        """Expose all 231 JARVIS tools to the frontend."""
        try:
            from .jarvis_bridge import get_jarvis_tools
            return get_jarvis_tools()
        except Exception as e:
            return []

    def execute_tool(self, name: str, args: dict):
        """Execute a tool directly from the HUD UI."""
        try:
            from .tools import run_tool
            return run_tool(name, args or {})
        except Exception as e:
            return f"Error: {e}"

    def get_audit_log(self):
        """Return real-time tool execution audit log."""
        try:
            from .tools import get_recent_audit_log
            return get_recent_audit_log(50)
        except Exception:
            return []

    def list_generated_sites(self):
        """Return all websites generated in workspace directory."""
        sites = []
        try:
            wdir = workspace.desk()
            if wdir.exists():
                for p in sorted(wdir.iterdir(), key=lambda x: x.stat().st_mtime, reverse=True):
                    if p.is_dir():
                        index = p / "index.html"
                        if index.exists():
                            mtime = time.strftime("%Y-%m-%d %H:%M", time.localtime(index.stat().st_mtime))
                            size_kb = round(index.stat().st_size / 1024.0, 1)
                            sites.append({
                                "name": p.name,
                                "path": str(index),
                                "modified": mtime,
                                "size_kb": size_kb,
                            })
        except Exception as e:
            print(f"  [webui] list_generated_sites error: {e}")
        return sites

    def get_site_html(self, name: str) -> str:
        """Read and return index.html content of a generated site for live preview."""
        try:
            safe_name = Path(name).name
            site_html = workspace.desk() / safe_name / "index.html"
            if site_html.exists():
                return site_html.read_text(encoding="utf-8", errors="replace")
        except Exception as e:
            return f"<h1>Error loading site: {e}</h1>"
        return "<h1>Site not found</h1>"

    def open_site(self, name: str) -> bool:
        """Open a generated site in the default web browser."""
        try:
            safe_name = Path(name).name
            site_html = workspace.desk() / safe_name / "index.html"
            if site_html.exists():
                webbrowser.open(site_html.as_uri())
                return True
        except Exception:
            pass
        return False

    def get_hud_state(self):
        """Return live runtime flags, remembered facts, active timers, and saved routines."""
        from . import workflows
        from .memory import memory

        with memory._lock:
            facts = [f["text"] for f in memory.facts]
        return {
            "config": {
                "ALLOW_SHELL": bool(config.ALLOW_SHELL),
                "ALLOW_MOUSE": bool(config.ALLOW_MOUSE),
                "AUTO_UNMUTE": bool(config.AUTO_UNMUTE),
                "MODE": str(config.MODE),
                "TTS_BACKEND": str(config.TTS_BACKEND),
            },
            "memory": list(reversed(facts)),
            "timers": workflows.scheduler.list_timers(),
            "routines": workflows.scheduler.list_routines(),
        }

    def set_runtime_config(self, key: str, value: bool):
        """Toggle runtime safety/behavior flags live and persist to .env."""
        env_key = _CONFIG_ENV_MAP.get(key)
        if not env_key:
            return {"ok": False, "error": f"Unsupported setting: {key}"}
        enabled = bool(value)
        setattr(config, key, enabled)
        os.environ[env_key] = "1" if enabled else "0"
        _persist_env_flag(env_key, "1" if enabled else "0")
        if key in ("ALLOW_SHELL", "ALLOW_MOUSE"):
            try:
                from . import brain
                brain.refresh_tools()
            except Exception:
                pass
        return {"ok": True, "key": key, "value": enabled}

    def delete_memory(self, text: str) -> bool:
        """Forget a remembered fact shown in the HUD."""
        from .memory import memory
        res = memory.forget(text)
        return res.startswith("Forgot:")

    def add_timer(self, minutes: float, label: str = "") -> dict:
        """Create a timer directly from the HUD."""
        from . import workflows
        secs = max(5.0, float(minutes) * 60.0)
        return workflows.scheduler.set_timer(secs, label=label or "HUD Timer")

    def cancel_timer(self, timer_id: str) -> str:
        """Cancel an active timer from the HUD."""
        from . import workflows
        return workflows.scheduler.cancel_timer(timer_id)

    def run_routine(self, name: str) -> str:
        """Run a saved routine from the HUD."""
        from . import workflows
        return workflows.scheduler.run_routine(name)

    def save_routine(self, name: str, steps: list[str]) -> str:
        """Save or update a named multi-step routine from the HUD."""
        from . import workflows
        return workflows.scheduler.save_routine(name, steps)

    def delete_routine(self, name: str) -> str:
        """Delete a saved routine from the HUD."""
        from . import workflows
        return workflows.scheduler.delete_routine(name)

    def get_agent_state(self) -> dict:
        """Return live agentic phase, plan steps, reflections, trace, and background goals."""
        from . import agent
        return agent.runtime.snapshot()

    def start_agent_goal(self, objective: str) -> dict:
        """Launch a multi-step autonomous background goal from the HUD."""
        from . import agent
        return agent.runtime.start_goal(objective)

    def cancel_agent_goal(self, goal_id: str = "") -> str:
        """Cancel running autonomous background goal(s)."""
        from . import agent
        return agent.runtime.cancel_goal(goal_id)

    def poll(self):
        """Everything the page wants, and never an exception.

        This is the page's only way in, and it asks four times a second. If
        anything in here raises, the call fails on the JavaScript side and
        the window stops updating - it does not recover, because the page has
        no way to tell a broken bridge from a slow one. stats.rows() has
        already frozen here once, on a lock that was not reentrant, and every
        panel in the window went empty.

        So each part is fetched separately and a part that fails is simply
        missing from this tick. The events are drained first and handed over
        whatever else happens: losing those loses what reo said.
        """
        from . import agent

        events = []
        try:
            while True:
                events.append(self._pending.get_nowait())
        except queue.Empty:
            pass

        answer = {"events": events, "session": [], "device": [],
                  "subtitle": self._subtitle, "agent": {}}
        for part, fetch in (("session", stats.rows), ("device", _device), ("agent", agent.runtime.snapshot)):
            try:
                answer[part] = fetch()
            except Exception as e:
                print(f"  [ui] could not read {part}: {type(e).__name__}: {e}")
        return answer

    def toggle_fullscreen(self):
        if _window is not None:
            _window.toggle_fullscreen()

    def quit(self):
        if _window is not None:
            _window.destroy()


class Display:
    def __init__(self, title="REO", subtitle=""):
        self.closed = False
        self.bridge = Bridge()
        self.bridge._subtitle = subtitle
        self.window = webview.create_window(
            title, str(PAGE), width=1280, height=780,
            background_color="#04070b", fullscreen=True, js_api=self.bridge,
        )
        global _window
        _window = self.window
        self.window.events.closed += self._on_closed

    # ---- called from the voice thread -------------------------------------

    def set_state(self, name: str) -> None:
        self.bridge._pending.put(["state", name])

    def line(self, who: str, text: str) -> None:
        self.bridge._pending.put(["line", who, text])

    def take_command(self) -> str | None:
        """Consume the next command typed or clicked in the HUD."""
        try:
            return self.bridge._commands.get_nowait()
        except queue.Empty:
            return None

    def run(self, worker) -> None:
        threading.Thread(target=worker, daemon=True).start()
        # http_server serves the page from 127.0.0.1 instead of file://.
        # Over file:// WebView2 never injected window.pywebview, so the page
        # rendered but could never ask python for anything.
        webview.start(http_server=True)   # blocks until the window closes
        self.closed = True

    def _on_closed(self) -> None:
        self.closed = True


_last_device_time = 0.0
_cached_device_rows = []


def _device():
    """CPU, memory and power, with a percentage for the bar."""
    global _last_device_time, _cached_device_rows
    now = time.time()
    # Cache hardware statistics for 1.0 second to avoid continuous WMI/kernel polling overhead
    if now - _last_device_time < 1.0 and _cached_device_rows:
        try:
            from . import listen
            mic_level = getattr(listen, "LATEST_MIC_LEVEL", 0.0)
            for row in _cached_device_rows:
                if row[0] == "MIC" and len(row) > 2:
                    row[2] = min(100, int(mic_level * 2500))
        except Exception:
            pass
        return _cached_device_rows

    try:
        import psutil
        battery = psutil.sensors_battery()
        cpu = psutil.cpu_percent()
        memory = psutil.virtual_memory().percent
        disk = psutil.disk_usage("C:\\").percent
        rows = [["CPU", f"{cpu:.0f}%", cpu], ["MEM", f"{memory:.0f}%", memory], ["DISK", f"{disk:.0f}%", disk]]
        if battery:
            rows.append(["PWR", f"{battery.percent:.0f}%", battery.percent])
        else:
            rows.append(["PWR", "AC"])
        # The provider that last answered, not whatever .env says: reo falls
        # over to a second key when the first hits its limit, and the panel
        # should name whoever is actually speaking.
        rows.append(["MODEL", providers.active_label()])
        keys = providers.pool()
        if len(keys) > 1:
            rows.append(["KEYS", f"{keys.free()}/{len(keys)}"])
        try:
            from . import listen
            mic_name = getattr(listen, "ACTIVE_MIC_NAME", "") or "Default Mic"
            short_name = mic_name[:14] + "..." if len(mic_name) > 14 else mic_name
            mic_level = getattr(listen, "LATEST_MIC_LEVEL", 0.0)
            rows.append(["MIC", short_name, min(100, int(mic_level * 2500))])
        except Exception:
            pass
        _cached_device_rows = rows
        _last_device_time = now
        return rows
    except Exception:
        return [["CPU", "--"], ["MEM", "--"], ["PWR", "--"]]
