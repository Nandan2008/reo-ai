"""Public plugin API for Reo drop-in plugins."""

from __future__ import annotations

import inspect
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, Protocol, get_type_hints

from pydantic import create_model

from ..core.policy import Tier
from ..core.tools.registry import Args


class Permission(StrEnum):
    TTS = "tts"
    NETWORK = "network"
    FILES = "files"
    SHELL = "shell"
    UI = "ui"
    MEMORY = "memory"


class PluginError(Exception):
    """Raised when a plugin manifest, permission, or tool definition is invalid."""


@dataclass(frozen=True)
class PluginToolSpec:
    name: str
    description: str
    fn: Callable[..., Any]
    permissions: tuple[Permission, ...] = ()
    destructive: bool = False
    sensitive: bool = False
    tier: Tier | None = None
    verify: Callable[[dict[str, Any], Any], bool | tuple[bool, str]] | None = None


class PluginTransport(Protocol):
    async def call(self, tool_name: str, args: dict[str, Any]) -> Any: ...


class PluginContext:
    """Context passed to a plugin's ``setup(ctx)`` and optional ``teardown(ctx)``."""

    def __init__(
        self,
        plugin_name: str,
        permissions: frozenset[Permission],
        speak_fn: Callable[[str], None] | None = None,
        log_fn: Callable[[str], None] | None = None,
    ) -> None:
        self.plugin_name = plugin_name
        self.permissions = permissions
        self._speak_fn = speak_fn
        self._log_fn = log_fn
        self.tools: list[PluginToolSpec] = []

    def speak(self, text: str) -> None:
        if Permission.TTS not in self.permissions:
            raise PluginError(f"Plugin '{self.plugin_name}' lacks TTS permission")
        if self._speak_fn:
            self._speak_fn(text)

    def log(self, message: str) -> None:
        if self._log_fn:
            self._log_fn(f"[plugin:{self.plugin_name}] {message}")

    def register(self, spec: PluginToolSpec) -> None:
        self.tools.append(spec)


_ACTIVE_CTX: PluginContext | None = None


def set_active_context(ctx: PluginContext | None) -> None:
    global _ACTIVE_CTX
    _ACTIVE_CTX = ctx


def tool(
    *,
    name: str,
    description: str,
    permissions: list[Permission] | tuple[Permission, ...] = (),
    destructive: bool = False,
    sensitive: bool = False,
    tier: Tier | None = None,
    verify: Callable[[dict[str, Any], Any], bool | tuple[bool, str]] | None = None,
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Decorator to declare a Reo plugin tool inside ``setup(ctx)``."""

    def decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
        spec = PluginToolSpec(
            name=name,
            description=description,
            fn=fn,
            permissions=tuple(permissions),
            destructive=destructive,
            sensitive=sensitive or destructive,
            tier=tier,
            verify=verify,
        )
        if _ACTIVE_CTX is not None:
            _ACTIVE_CTX.register(spec)
        setattr(fn, "_reo_plugin_tool", spec)
        return fn

    return decorator


def build_args_model(tool_name: str, fn: Callable[..., Any]) -> type[Args]:
    """Create a Pydantic ``Args`` model from a plugin tool function's signature."""
    sig = inspect.signature(fn)
    try:
        hints = get_type_hints(fn)
    except Exception:
        hints = {}
    fields: dict[str, Any] = {}
    for param_name, param in sig.parameters.items():
        if param_name == "ctx":
            continue
        ann = hints.get(param_name, str if param.annotation is inspect.Parameter.empty else param.annotation)
        default = ... if param.default is inspect.Parameter.empty else param.default
        fields[param_name] = (ann, default)
    safe_cls_name = f"PluginArgs_{tool_name.replace('.', '_')}"
    return create_model(safe_cls_name, __base__=Args, **fields)
