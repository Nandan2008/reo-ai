"""Registry tracking loaded Reo plugins and their registered tools."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ..core.tools.registry import REGISTRY, Tool
from .api import PluginContext
from .manifest import PluginManifest


@dataclass
class LoadedPlugin:
    manifest: PluginManifest
    path: str
    context: PluginContext
    tool_names: list[str] = field(default_factory=list)
    teardown: Any = None
    enabled: bool = True


class PluginRegistry:
    def __init__(self) -> None:
        self._plugins: dict[str, LoadedPlugin] = {}
        self._errors: dict[str, str] = {}

    def add(self, plugin: LoadedPlugin, tools: list[Tool], target_registry: dict[str, Tool] | None = None) -> None:
        reg = REGISTRY if target_registry is None else target_registry
        for t in tools:
            if t.name in reg:
                raise RuntimeError(f"Tool collision: {t.name}")
        for t in tools:
            reg[t.name] = t
        self._plugins[plugin.manifest.name] = plugin
        self._errors.pop(plugin.manifest.name, None)

    def record_error(self, key: str, message: str) -> None:
        self._errors[key] = message

    def unload(self, name: str, target_registry: dict[str, Tool] | None = None) -> bool:
        plugin = self._plugins.pop(name, None)
        if not plugin:
            return False
        reg = REGISTRY if target_registry is None else target_registry
        for tname in plugin.tool_names:
            reg.pop(tname, None)
        if callable(plugin.teardown):
            try:
                plugin.teardown(plugin.context)
            except Exception:
                pass
        return True

    def clear(self, target_registry: dict[str, Tool] | None = None) -> None:
        for name in list(self._plugins):
            self.unload(name, target_registry=target_registry)
        self._errors.clear()

    def list_plugins(self) -> list[dict[str, Any]]:
        return [
            {
                "name": p.manifest.name,
                "version": p.manifest.version,
                "description": p.manifest.description,
                "permissions": sorted(perm.value for perm in p.manifest.permissions),
                "tools": list(p.tool_names),
                "path": p.path,
                "enabled": p.enabled,
            }
            for p in self._plugins.values()
        ]

    @property
    def errors(self) -> dict[str, str]:
        return dict(self._errors)


PLUGIN_REGISTRY = PluginRegistry()
