"""Discovery, validation, permission enforcement, and loading for drop-in plugins."""

from __future__ import annotations

import asyncio
import importlib.util
import inspect
import logging
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from ..core.errors import ToolError
from ..core.policy import Tier
from ..core.tools.registry import REGISTRY, Tool
from .api import Permission, PluginContext, PluginError, PluginToolSpec, PluginTransport, build_args_model, set_active_context
from .manifest import parse_manifest
from .registry import PLUGIN_REGISTRY, LoadedPlugin, PluginRegistry
from .subprocess_transport import SubprocessTransport

log = logging.getLogger(__name__)


def _run_verify(spec: PluginToolSpec, raw: dict[str, Any], result: Any) -> None:
    if spec.verify is None:
        return
    verdict = spec.verify(raw, result)
    if isinstance(verdict, tuple):
        ok, reason = verdict[0], str(verdict[1])
    else:
        ok, reason = bool(verdict), "Plugin post-execution verification failed"
    if not ok:
        raise ToolError(reason)


def _wrap_handler(spec: PluginToolSpec, transport: PluginTransport | None = None) -> Callable[[Any], Any]:
    async def handler(args: Any) -> Any:
        raw = args.model_dump() if hasattr(args, "model_dump") else dict(args)
        if transport is not None:
            result = await transport.call(spec.name, raw)
        elif inspect.iscoroutinefunction(spec.fn):
            result = await spec.fn(**raw)
        else:
            result = await asyncio.to_thread(spec.fn, **raw)
        _run_verify(spec, raw, result)
        return result

    return handler


def _build_tool(
    plugin_name: str,
    spec: PluginToolSpec,
    granted: frozenset[Permission],
    transport: PluginTransport | None = None,
) -> Tool:
    expected_prefix = f"{plugin_name}."
    if not spec.name.startswith(expected_prefix) or len(spec.name) <= len(expected_prefix):
        raise PluginError(f"Plugin tool {spec.name!r} must be namespaced as '{expected_prefix}<tool>'")
    for perm in spec.permissions:
        if perm not in granted:
            raise PluginError(f"Tool '{spec.name}' requests ungranted permission '{perm.value}'")

    tier = spec.tier
    if tier is None:
        tier = Tier.T3 if spec.destructive else Tier.T1

    args_model = build_args_model(spec.name, spec.fn)
    return Tool(
        name=spec.name,
        description=spec.description,
        args_model=args_model,
        tier=tier,
        handler=_wrap_handler(spec, transport=transport),
        summary=lambda a, s=spec.name: f"{s}",
        sensitive=spec.sensitive or spec.destructive,
    )


def load_plugin_file(
    path: Path,
    *,
    allowed_permissions: frozenset[Permission] | None = None,
    enabled_names: set[str] | None = None,
    registry: PluginRegistry | None = None,
    target_registry: dict[str, Tool] | None = None,
    speak_fn: Callable[[str], None] | None = None,
    allow_inprocess: bool = True,
    trusted: set[str] | None = None,
) -> LoadedPlugin | None:
    reg = PLUGIN_REGISTRY if registry is None else registry
    t_reg = REGISTRY if target_registry is None else target_registry
    stem = path.stem

    mod_name = f"reo_user_plugin_{stem}"
    spec = importlib.util.spec_from_file_location(mod_name, path)
    if spec is None or spec.loader is None:
        raise PluginError(f"Cannot create module spec for {path}")

    module = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = module
    try:
        spec.loader.exec_module(module)
        manifest = parse_manifest(getattr(module, "PLUGIN", None), filename_stem=stem)
        if manifest.name != stem:
            raise PluginError(f"Plugin name {manifest.name!r} must match filename stem {stem!r}")
        if enabled_names is not None and manifest.name not in enabled_names:
            return None

        if allowed_permissions is not None:
            disallowed = manifest.permissions - allowed_permissions
            if disallowed:
                names = ", ".join(sorted(p.value for p in disallowed))
                raise PluginError(f"Plugin '{manifest.name}' requests disallowed permissions: {names}")
            granted = manifest.permissions
        else:
            granted = manifest.permissions

        setup_fn = getattr(module, "setup", None)
        if not callable(setup_fn):
            raise PluginError(f"Plugin '{manifest.name}' must define callable setup(ctx)")

        ctx = PluginContext(manifest.name, granted, speak_fn=speak_fn, log_fn=log.info)
        set_active_context(ctx)
        try:
            setup_fn(ctx)
        finally:
            set_active_context(None)

        use_subprocess = (not allow_inprocess) or (trusted is not None and manifest.name not in trusted)
        transport = SubprocessTransport(path) if use_subprocess else None
        tools = [_build_tool(manifest.name, ts, granted, transport=transport) for ts in ctx.tools]
        for t in tools:
            if t.name in t_reg:
                raise PluginError(f"Tool name collision with existing tool: {t.name}")

        loaded = LoadedPlugin(
            manifest=manifest,
            path=str(path),
            context=ctx,
            tool_names=[t.name for t in tools],
            teardown=getattr(module, "teardown", None),
        )
        reg.add(loaded, tools, target_registry=t_reg)
        return loaded
    except Exception:
        sys.modules.pop(mod_name, None)
        raise


def load_plugins(
    plugins_dir: Path,
    *,
    allowed_permissions: frozenset[Permission] | None = None,
    enabled_names: set[str] | None = None,
    registry: PluginRegistry | None = None,
    target_registry: dict[str, Tool] | None = None,
    speak_fn: Callable[[str], None] | None = None,
    allow_inprocess: bool = True,
    trusted: set[str] | None = None,
) -> list[LoadedPlugin]:
    reg = PLUGIN_REGISTRY if registry is None else registry
    t_reg = REGISTRY if target_registry is None else target_registry
    reg.clear(target_registry=t_reg)
    if not plugins_dir.is_dir():
        return []

    loaded: list[LoadedPlugin] = []
    for path in sorted(plugins_dir.glob("*.py")):
        if path.name.startswith("_"):
            continue
        try:
            item = load_plugin_file(
                path,
                allowed_permissions=allowed_permissions,
                enabled_names=enabled_names,
                registry=reg,
                target_registry=t_reg,
                speak_fn=speak_fn,
                allow_inprocess=allow_inprocess,
                trusted=trusted,
            )
            if item is not None:
                loaded.append(item)
        except Exception as exc:
            log.warning("Failed to load plugin %s: %s", path.name, exc)
            reg.record_error(path.stem, str(exc))
    return loaded
