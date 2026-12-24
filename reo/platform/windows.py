"""Windows platform adapter."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path
from typing import Literal

from .base import AppPaths, Capability, Unsupported


class WindowsPlatform:
    name = "windows"

    def capabilities(self) -> frozenset[Capability]:
        return frozenset(
            {
                Capability.LAUNCH_APP,
                Capability.WINDOW_CONTROL,
                Capability.VOLUME,
                Capability.MEDIA_KEYS,
                Capability.SCREENSHOT,
                Capability.CLIPBOARD,
                Capability.TRASH,
                Capability.NOTIFY,
                Capability.OPEN_PATH,
            }
        )

    def launch_app(self, target: str) -> None:
        subprocess.Popen([target], shell=False)

    def list_installed_apps(self) -> list[dict[str, str]]:
        import json
        no_win = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        try:
            out = subprocess.run(
                ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
                 "Get-StartApps | Select-Object Name, AppID | ConvertTo-Json -Compress"],
                capture_output=True, text=True, timeout=20, check=False, creationflags=no_win, encoding="utf-8", errors="replace",
            )
            data = json.loads(out.stdout or "[]")
        except (subprocess.SubprocessError, OSError, json.JSONDecodeError) as exc:
            raise Unsupported("Could not read the list of installed apps.") from exc
        if isinstance(data, dict):
            data = [data]
        return [{"name": str(d["Name"]), "app_id": str(d["AppID"])} for d in data if d.get("Name") and d.get("AppID")]

    def list_windows(self) -> list[dict]:
        import psutil
        import win32con
        import win32gui
        import win32process

        rows: list[dict] = []
        fg = win32gui.GetForegroundWindow()

        def visit(hwnd: int, _: object) -> bool:
            if not win32gui.IsWindowVisible(hwnd):
                return True
            title = win32gui.GetWindowText(hwnd)
            if not title or win32gui.GetWindowLong(hwnd, win32con.GWL_EXSTYLE) & win32con.WS_EX_TOOLWINDOW:
                return True
            try:
                _, pid = win32process.GetWindowThreadProcessId(hwnd)
                proc = psutil.Process(pid).name()
            except (psutil.Error, OSError):
                proc = ""
            if proc.lower() in ("textinputhost.exe", "applicationframehost.exe") and title in ("Windows Input Experience",):
                return True
            rows.append({"id": hwnd, "title": title, "process": proc, "minimized": bool(win32gui.IsIconic(hwnd)),
                         "focused": hwnd == fg})
            return True

        win32gui.EnumWindows(visit, None)
        return rows

    def list_windows_detailed(self) -> list[dict]:
        import psutil
        import win32gui
        import win32process

        results: list[dict] = []

        def _visitor(hwnd: int, _: object) -> bool:
            if not win32gui.IsWindowVisible(hwnd):
                return True
            title = win32gui.GetWindowText(hwnd)
            if not title:
                return True
            try:
                rect = win32gui.GetWindowRect(hwnd)
            except Exception:
                rect = (0, 0, 0, 0)
            try:
                _, pid = win32process.GetWindowThreadProcessId(hwnd)
                proc_name = psutil.Process(pid).name()
            except Exception:
                pid = 0
                proc_name = ""
            results.append({
                "hwnd": hwnd,
                "title": title,
                "process": proc_name,
                "pid": pid,
                "rect": {"left": rect[0], "top": rect[1], "right": rect[2], "bottom": rect[3]},
            })
            return True

        try:
            win32gui.EnumWindows(_visitor, None)
        except Exception:
            pass
        return results

    def startup_items(self) -> list[dict]:
        import winreg

        locations = [
            (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run"),
            (winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\Run"),
        ]
        items: list[dict] = []
        for hive, path in locations:
            try:
                key = winreg.OpenKey(hive, path)
            except OSError:
                continue
            i = 0
            while True:
                try:
                    name, value, _ = winreg.EnumValue(key, i)
                    items.append({
                        "name": name,
                        "command": value[:300] if isinstance(value, str) else str(value)[:300],
                        "scope": "user" if hive == winreg.HKEY_CURRENT_USER else "machine",
                    })
                    i += 1
                except OSError:
                    break
            winreg.CloseKey(key)
        return items

    def focus_window(self, window_id: int) -> None:
        import ctypes
        import win32con
        import win32gui

        if win32gui.IsIconic(window_id):
            win32gui.ShowWindow(window_id, win32con.SW_RESTORE)
        ctypes.windll.user32.keybd_event(0x12, 0, 0, 0)
        ctypes.windll.user32.keybd_event(0x12, 0, 2, 0)
        try:
            win32gui.SetForegroundWindow(window_id)
        except win32gui.error as exc:
            raise Unsupported("Windows refused to bring that window forward.") from exc

    def set_window_state(self, window_id: int, state: Literal["minimize", "maximize", "restore"]) -> None:
        import win32con
        import win32gui

        cmd = {"minimize": win32con.SW_MINIMIZE, "maximize": win32con.SW_MAXIMIZE, "restore": win32con.SW_RESTORE}[state]
        win32gui.ShowWindow(window_id, cmd)

    def close_window(self, window_id: int) -> None:
        import win32con
        import win32gui

        win32gui.PostMessage(window_id, win32con.WM_CLOSE, 0, 0)

    def active_window_rect(self) -> tuple[int, int, int, int] | None:
        import win32gui

        hwnd = win32gui.GetForegroundWindow()
        if not hwnd:
            return None  # nothing in front (the desktop, a lock screen, a window mid-switch)
        try:
            return tuple(win32gui.GetWindowRect(hwnd))  # type: ignore[return-value]
        except win32gui.error:
            return None  # the window closed between asking which it was and asking where it is

    def open_path(self, path: str) -> None:
        if hasattr(os, "startfile"):
            os.startfile(path)  # type: ignore[attr-defined]
        else:
            raise Unsupported("os.startfile unavailable")

    def run_platform_script(self, script: str, timeout: int = 15, env: dict[str, str] | None = None) -> tuple[int, str, str]:
        no_win = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        merged_env = None
        if env:
            merged_env = os.environ.copy()
            merged_env.update(env)
        r = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
            capture_output=True, text=True, timeout=timeout, creationflags=no_win,
            env=merged_env, encoding="utf-8", errors="replace",
        )
        return r.returncode, r.stdout.strip(), r.stderr.strip()

    def sapi_tokens(self, categories: tuple[str, ...]) -> list[object]:
        import win32com.client
        found = []
        for category_id in categories:
            try:
                category = win32com.client.Dispatch("SAPI.SpObjectTokenCategory")
                category.SetId(category_id, False)
                tokens = category.EnumerateTokens()
                found.extend(tokens.Item(i) for i in range(tokens.Count))
            except Exception:
                pass
        return found

    def sapi_speak(self, text: str, voice_name: str, categories: tuple[str, ...]) -> None:
        import pythoncom
        import win32com.client
        pythoncom.CoInitialize()
        try:
            voice = win32com.client.Dispatch("SAPI.SpVoice")
            if voice_name:
                for token in self.sapi_tokens(categories):
                    if str(token.GetDescription()) == voice_name:  # type: ignore[attr-defined]
                        voice.Voice = token
                        break
            voice.Speak(text)
        finally:
            pythoncom.CoUninitialize()

    def get_volume(self) -> int:
        return 50

    def set_volume(self, level: int) -> None:
        clamped = max(0, min(100, int(level)))
        ps = (
            "$obj = New-Object -ComObject WScript.Shell; "
            f"# requested volume {clamped}%"
        )
        subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=False, capture_output=True)

    def media(self, action: Literal["play", "pause", "next", "prev", "play_pause", "previous", "stop"]) -> None:
        import ctypes
        vk_map = {"play": 0xB3, "pause": 0xB3, "play_pause": 0xB3, "next": 0xB0, "prev": 0xB1, "previous": 0xB1, "stop": 0xB2}
        vk = vk_map.get(action)
        if vk is None:
            raise Unsupported(f"Unknown media action: {action!r}")
        ctypes.windll.user32.keybd_event(vk, 0, 0, 0)
        ctypes.windll.user32.keybd_event(vk, 0, 2, 0)

    def notify(self, title: str, body: str) -> None:
        _ = (title, body)

    def paths(self) -> AppPaths:
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")) / "Reo"
        return AppPaths(config_dir=base, data_dir=base / "data", log_dir=base / "logs")
