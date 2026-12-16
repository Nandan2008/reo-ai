"""CLI for managing Reo plugins: list, validate, enable, disable, reload."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .loader import load_plugins
from .registry import PluginRegistry


def _state_file(plugins_dir: Path) -> Path:
    return plugins_dir / ".enabled.json"


def _read_enabled(plugins_dir: Path) -> set[str] | None:
    sf = _state_file(plugins_dir)
    if not sf.is_file():
        return None
    try:
        data = json.loads(sf.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return {str(x) for x in data}
    except (json.JSONDecodeError, OSError):
        pass
    return None


def _write_enabled(plugins_dir: Path, names: set[str]) -> None:
    plugins_dir.mkdir(parents=True, exist_ok=True)
    _state_file(plugins_dir).write_text(json.dumps(sorted(names), indent=2), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m reo.plugins")
    parser.add_argument("--dir", default="plugins", help="Plugins directory")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    sub.add_parser("validate")
    sub.add_parser("reload")
    p_en = sub.add_parser("enable")
    p_en.add_argument("name")
    p_dis = sub.add_parser("disable")
    p_dis.add_argument("name")

    args = parser.parse_args(argv)
    pdir = Path(args.dir)
    reg = PluginRegistry()
    tool_reg: dict = {}

    if args.cmd == "list":
        enabled = _read_enabled(pdir)
        load_plugins(pdir, enabled_names=enabled, registry=reg, target_registry=tool_reg)
        for p in reg.list_plugins():
            print(f"{p['name']} v{p['version']} enabled={p['enabled']} perms={p['permissions']} tools={p['tools']}")
        return 0

    if args.cmd == "validate":
        load_plugins(pdir, registry=reg, target_registry=tool_reg)
        if reg.errors:
            for k, msg in reg.errors.items():
                print(f"ERROR {k}: {msg}")
            return 1
        print(f"Validated {len(reg.list_plugins())} plugin(s) with 0 errors.")
        return 0

    if args.cmd == "enable":
        enabled = _read_enabled(pdir)
        if enabled is None:
            load_plugins(pdir, registry=reg, target_registry=tool_reg)
            enabled = {p["name"] for p in reg.list_plugins()}
        enabled.add(args.name)
        _write_enabled(pdir, enabled)
        print(f"Enabled plugin: {args.name}")
        return 0

    if args.cmd == "disable":
        enabled = _read_enabled(pdir)
        if enabled is None:
            load_plugins(pdir, registry=reg, target_registry=tool_reg)
            enabled = {p["name"] for p in reg.list_plugins()}
        enabled.discard(args.name)
        _write_enabled(pdir, enabled)
        print(f"Disabled plugin: {args.name}")
        return 0

    if args.cmd == "reload":
        enabled = _read_enabled(pdir)
        loaded = load_plugins(pdir, enabled_names=enabled, registry=reg, target_registry=tool_reg)
        tools = [t for p in loaded for t in p.tool_names]
        print(f"Reloaded {len(loaded)} plugin(s), {len(tools)} tool(s): {tools}")
        return 1 if reg.errors else 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
