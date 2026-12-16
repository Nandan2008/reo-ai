"""macOS experimental platform adapter."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Literal

from .base import AppPaths, Capability, Unsupported


class MacOSPlatform:
    name = "macos"

    def capabilities(self) -> frozenset[Capability]:
        caps = {Capability.LAUNCH_APP, Capability.OPEN_PATH, Capability.VOLUME, Capability.NOTIFY}
        if shutil.which("screencapture"):
            caps.add(Capability.SCREENSHOT)
        return frozenset(caps)

    def launch_app(self, target: str) -> None:
        subprocess.Popen(["open", "-a", target])

    def list_installed_apps(self) -> list[dict[str, str]]:
        raise Unsupported("list_installed_apps not implemented on macOS adapter")

    def list_windows(self) -> list[dict]:
        raise Unsupported("list_windows not implemented on macOS adapter")

    def list_windows_detailed(self) -> list[dict]:
        raise Unsupported("list_windows_detailed not implemented on macOS adapter")

    def startup_items(self) -> list[dict]:
        raise Unsupported("startup_items not implemented on macOS adapter")

    def focus_window(self, window_id: int) -> None:
        raise Unsupported("focus_window not implemented on macOS adapter")

    def set_window_state(self, window_id: int, state: Literal["minimize", "maximize", "restore"]) -> None:
        raise Unsupported("set_window_state not implemented on macOS adapter")

    def close_window(self, window_id: int) -> None:
        raise Unsupported("close_window not implemented on macOS adapter")

    def active_window_rect(self) -> tuple[int, int, int, int] | None:
        return None

    def open_path(self, path: str) -> None:
        subprocess.Popen(["open", path])

    def run_platform_script(self, script: str, timeout: int = 15, env: dict[str, str] | None = None) -> tuple[int, str, str]:
        raise Unsupported("Windows platform scripts are not supported on macOS")

    def get_volume(self) -> int:
        res = subprocess.run(
            ["osascript", "-e", "output volume of (get volume settings)"],
            capture_output=True, text=True, check=False,
        )
        try:
            return int(res.stdout.strip())
        except ValueError as exc:
            raise Unsupported("Unable to read macOS output volume") from exc

    def set_volume(self, level: int) -> None:
        clamped = max(0, min(100, int(level)))
        subprocess.run(["osascript", "-e", f"set volume output volume {clamped}"], check=False)

    def media(self, action: Literal["play", "pause", "next", "prev"]) -> None:
        raise Unsupported(f"media({action!r}) not implemented on macOS")

    def notify(self, title: str, body: str) -> None:
        subprocess.run(
            ["osascript", "-e", f'display notification "{body}" with title "{title}"'],
            check=False,
        )

    def paths(self) -> AppPaths:
        base = Path.home() / "Library" / "Application Support" / "Reo"
        return AppPaths(config_dir=base, data_dir=base / "data", log_dir=Path.home() / "Library" / "Logs" / "Reo")
