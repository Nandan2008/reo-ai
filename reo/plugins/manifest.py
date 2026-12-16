"""Manifest validation for Reo plugins."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from .api import Permission, PluginError

_NAME_RE = re.compile(r"^[a-z0-9_]{1,64}$")


@dataclass(frozen=True)
class PluginManifest:
    name: str
    version: str
    api: int
    permissions: frozenset[Permission]
    description: str = ""


def parse_manifest(raw: Any, *, filename_stem: str | None = None) -> PluginManifest:
    if not isinstance(raw, dict):
        raise PluginError("PLUGIN manifest must be a dict")

    name = raw.get("name")
    if not isinstance(name, str) or not _NAME_RE.match(name):
        raise PluginError(f"Invalid plugin name {name!r}: must match ^[a-z0-9_]{{1,64}}$")
    if filename_stem is not None and not _NAME_RE.match(filename_stem):
        raise PluginError(f"Invalid plugin filename {filename_stem!r}: must match ^[a-z0-9_]{{1,64}}$")

    version = raw.get("version")
    if not isinstance(version, str) or not version.strip():
        raise PluginError("Plugin manifest requires non-empty string 'version'")

    api = raw.get("api", 1)
    if api != 1:
        raise PluginError(f"Unsupported plugin API version {api!r}; expected 1")

    raw_perms = raw.get("permissions", [])
    if not isinstance(raw_perms, (list, tuple, set, frozenset)):
        raise PluginError("Plugin 'permissions' must be a list")
    perms: set[Permission] = set()
    for p in raw_perms:
        try:
            perms.add(p if isinstance(p, Permission) else Permission(str(p)))
        except ValueError as exc:
            raise PluginError(f"Unknown permission {p!r}") from exc

    desc = str(raw.get("description", ""))
    return PluginManifest(
        name=name,
        version=version.strip(),
        api=api,
        permissions=frozenset(perms),
        description=desc,
    )
