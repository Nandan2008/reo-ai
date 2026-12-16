"""Cross-platform OS abstraction protocol, capability flags, and data types."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Literal, Protocol, runtime_checkable


class Capability(StrEnum):
    LAUNCH_APP = "launch_app"
    WINDOW_CONTROL = "window_control"
    VOLUME = "volume"
    MEDIA_KEYS = "media_keys"
    SCREENSHOT = "screenshot"
    CLIPBOARD = "clipboard"
    TRASH = "trash"
    NOTIFY = "notify"
    OPEN_PATH = "open_path"


class Unsupported(RuntimeError):
    """Raised when a requested OS capability is unavailable on this platform."""


@dataclass(frozen=True)
class AppPaths:
    config_dir: Path
    data_dir: Path
    log_dir: Path


@runtime_checkable
class Platform(Protocol):
    name: str

    def capabilities(self) -> frozenset[Capability]: ...
    def launch_app(self, target: str) -> None: ...
    def list_installed_apps(self) -> list[dict[str, str]]: ...
    def list_windows(self) -> list[dict]: ...
    def focus_window(self, window_id: int) -> None: ...
    def set_window_state(self, window_id: int, state: Literal["minimize", "maximize", "restore"]) -> None: ...
    def close_window(self, window_id: int) -> None: ...
    def active_window_rect(self) -> tuple[int, int, int, int] | None: ...
    def open_path(self, path: str) -> None: ...
    def get_volume(self) -> int: ...
    def set_volume(self, level: int) -> None: ...
    def media(self, action: Literal["play", "pause", "next", "prev"]) -> None: ...
    def notify(self, title: str, body: str) -> None: ...
    def paths(self) -> AppPaths: ...
