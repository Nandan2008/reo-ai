# Reo Drop-In Plugins

Drop any `<name>.py` file in this directory to register custom tools on startup or reload (`POST /api/plugins/reload`).

## Rules & Trust Model
- File stem and `PLUGIN["name"]` must match `^[a-z0-9_]{1,64}$`.
- Tool names must be namespaced as `<plugin_name>.<tool_name>`.
- Every plugin tool passes through Reo's `ConfirmationGate` (`destructive=True` requires explicit T3 approval).
- **Trust model:** `allow_inprocess=True` runs trusted plugins (`plugins.trusted`) in-process; untrusted plugins (or `allow_inprocess=False`) run isolated out-of-process via `SubprocessTransport` (JSON-RPC over stdio).
- Optional `@tool(..., verify=fn)` runs post-execution verification and raises `ToolError` on failure.
- CLI: `python -m reo.plugins list | validate | enable <name> | disable <name> | reload`.
