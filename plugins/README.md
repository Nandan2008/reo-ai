# Reo Drop-In Plugins

Drop any `<name>.py` file in this directory to register custom tools on startup or reload (`POST /api/plugins/reload`).

## Rules
- File stem and `PLUGIN["name"]` must match `^[a-z0-9_]{1,64}$`.
- Tool names must be namespaced as `<plugin_name>.<tool_name>`.
- Every plugin tool passes through Reo's `ConfirmationGate` (`destructive=True` requires explicit T3 approval).
- One broken plugin is logged and skipped without blocking startup.
