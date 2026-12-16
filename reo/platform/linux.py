"""Linux experimental platform adapter."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path
from typing import Literal

from .base import AppPaths, Capability, Unsupported


class LinuxPlatform:
    name = "linux"

    def capabilities(self) -> frozenset[Capability]:
        caps = {Capability.LAUNCH_APP}
        if shutil.which("xdg-open"):
            caps.add(Capability.OPEN_PATH)
        if shutil.which("pactl") or shutil.which("wpctl"):
            caps.add(Capability.VOLUME)
        if shutil.which("notify-send"):
            caps.add(Capability.NOTIFY)
        if shutil.which("grim") or shutil.which("scrot"):
            caps.add(Capability.SCREENSHOT)
        if shutil.which("xdotool") or shutil.which("wmctrl"):
            caps.add(Capability.WINDOW_CONTROL)
        return frozenset(caps)

    def launch_app(self, target: str) -> None:
        subprocess.Popen([target])

    def list_installed_apps(self) -> list[dict[str, str]]:
        raise Unsupported("list_installed_apps not implemented on Linux adapter")

    def list_windows(self) -> list[dict]:
        raise Unsupported("list_windows requires xdotool/wmctrl runtime integration")

    def list_windows_detailed(self) -> list[dict]:
        raise Unsupported("list_windows_detailed requires xdotool/wmctrl runtime integration")

    def startup_items(self) -> list[dict]:
        raise Unsupported("startup_items not implemented on Linux adapter")

    def focus_window(self, window_id: int) -> None:
        raise Unsupported("focus_window requires xdotool/wmctrl runtime integration")

    def set_window_state(self, window_id: int, state: Literal["minimize", "maximize", "restore"]) -> None:
        raise Unsupported("set_window_state requires xdotool/wmctrl runtime integration")

    def close_window(self, window_id: int) -> None:
        raise Unsupported("close_window requires xdotool/wmctrl runtime integration")

    def active_window_rect(self) -> tuple[int, int, int, int] | None:
        return None

    def open_path(self, path: str) -> None:
        if not shutil.which("xdg-open"):
            raise Unsupported("xdg-open not found")
        subprocess.Popen(["xdg-open", path])

    def run_platform_script(self, script: str, timeout: int = 15, env: dict[str, str] | None = None) -> tuple[int, str, str]:
        raise Unsupported("Windows platform scripts are not supported on Linux")

    def get_volume(self) -> int:
        raise Unsupported("get_volume requires pactl/wpctl runtime parsing")

    def set_volume(self, level: int) -> None:
        clamped = max(0, min(100, int(level)))
        if shutil.which("pactl"):
            subprocess.run(["pactl", "set-sink-volume", "@DEFAULT_SINK@", f"{clamped}%"], check=False)
        elif shutil.which("wpctl"):
            subprocess.run(["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{clamped}%"], check=False)
        else:
            raise Unsupported("Neither pactl nor wpctl found")

    def media(self, action: Literal["play", "pause", "next", "prev"]) -> None:
        raise Unsupported(f"media({action!r}) not supported without playerctl")

    def notify(self, title: str, body: str) -> None:
        if not shutil.which("notify-send"):
            raise Unsupported("notify-send not found")
        subprocess.run(["notify-send", title, body], check=False)

    def paths(self) -> AppPaths:
        cfg = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "reo"
        data = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "reo"
        return AppPaths(config_dir=cfg, data_dir=data, log_dir=data / "logs")
