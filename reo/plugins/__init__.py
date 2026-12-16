"""Drop-in plugin system for Reo."""

from .api import Permission, PluginContext, PluginError, tool
from .loader import load_plugin_file, load_plugins
from .manifest import PluginManifest, parse_manifest
from .registry import PLUGIN_REGISTRY, LoadedPlugin, PluginRegistry

__all__ = [
    "PLUGIN_REGISTRY",
    "LoadedPlugin",
    "Permission",
    "PluginContext",
    "PluginError",
    "PluginManifest",
    "PluginRegistry",
    "load_plugin_file",
    "load_plugins",
    "parse_manifest",
    "tool",
]
