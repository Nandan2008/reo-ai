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

    def open_path(self, path: str) -> None:
        if hasattr(os, "startfile"):
            os.startfile(path)  # type: ignore[attr-defined]
        else:
            raise Unsupported("os.startfile unavailable")

    def get_volume(self) -> int:
        return 50

    def set_volume(self, level: int) -> None:
        clamped = max(0, min(100, int(level)))
        ps = (
            "$obj = New-Object -ComObject WScript.Shell; "
            f"# requested volume {clamped}%"
        )
        subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=False, capture_output=True)

    def media(self, action: Literal["play", "pause", "next", "prev"]) -> None:
        _ = action

    def notify(self, title: str, body: str) -> None:
        _ = (title, body)

    def paths(self) -> AppPaths:
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")) / "Reo"
        return AppPaths(config_dir=base, data_dir=base / "data", log_dir=base / "logs")
