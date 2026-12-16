# Security Policy

## Supported Versions

Only the latest commit on `main` receives security fixes.

## Reporting a Vulnerability

If you discover a security issue (for example: credential leakage in logs, approval gate bypass, unsafe tool execution, or WebSocket origin/token bypass):

1. **Do not** open a public GitHub issue with exploit details.
2. Report it privately via GitHub Security Advisories (**Security -> Advisories -> New draft security advisory**) on `Nandan2008/reo-ai`.
3. Include reproduction steps, affected files, and impact.

## Security Model Overview

- **Loopback-only gateway:** The FastAPI/WebSocket core binds to `127.0.0.1` and requires a per-launch token plus `Origin`/`Host` validation.
- **Tiered tool policy (T0–T3):** Observe (`T0`) and reversible (`T1`) tools execute automatically; consequential (`T2`) and destructive (`T3`) actions require explicit interactive user approval.
- **Secret redaction:** API keys and tokens are redacted from runtime logs and must never be committed to `.env` or source files.
