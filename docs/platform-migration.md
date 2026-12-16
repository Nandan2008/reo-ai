# Reo Cross-Platform Migration Tracker

Audit of Windows-specific APIs (`ctypes.windll`, `win32*`, `winsound`, `os.startfile`, `powershell`, `winreg`) in `reo/`.

| Status | File | Line | Windows API | Target `Platform` Method | Capability Check? |
|---|---|---|---|---|---|
| [x] | `reo/core/tools/media.py` | 86-87 | `ctypes.windll.user32.keybd_event` | `Platform.media()` | Yes (`Capability.MEDIA_KEYS`) |
| [x] | `reo/core/tools/desktop.py` | 22-24, 126-232 | `win32gui`, `win32con`, `win32process`, `powershell.exe`, `ctypes.windll.user32` | `Platform.list_installed_apps` / `list_windows` / `focus_window` / `set_window_state` / `close_window` | Yes (`Capability.WINDOW_CONTROL`) |
| [x] | `reo/core/tools/screenshot_tools.py` | 55-57 | `win32gui` (`GetForegroundWindow`, `GetWindowRect`) | `Platform.active_window_rect()` | Yes (`Capability.SCREENSHOT`) |
| [x] | `reo/core/tools/ambient_tools.py` | 37-69 | `win32gui`, `win32process` | `Platform.list_windows_detailed()` | Yes (`Capability.WINDOW_CONTROL`) |
| [x] | `reo/core/tools/computer.py` | 221 | `ctypes.windll.user32.SendInput` | Guarded via `getattr(ctypes, "windll", None)` | Yes |
| [x] | `reo/core/tools/privacy_tools.py` | 147-171 | `winreg` | `Platform.startup_items()` | Yes |
| [x] | `reo/core/tools/quick_settings_tools.py` | 19-23 | `powershell` | `Platform.run_platform_script()` | Yes |
| [x] | `reo/core/tools/search_tools.py` | 26, 62 | `powershell` | `Platform.run_platform_script()` with empty fallback | No |
| [x] | `reo/core/tools/settings_tools.py` | 19 | `powershell` | `Platform.run_platform_script()` | Yes |
| [x] | `reo/vision_engine.py` | 43-105, 287, 444 | `win32gui`, `win32ui`, `ctypes.windll`, `powershell` | `Platform.active_window_rect` / `list_windows_detailed` / `run_platform_script` + `getattr(ctypes, "windll")` | Yes |
| [x] | `reo/workspace.py` | 152 | `os.startfile` | `Platform.open_path()` | Yes (`Capability.OPEN_PATH`) |
| [x] | `reo/apps.py` | 51-100 | `powershell` | `Platform.run_platform_script()` | Yes (`Capability.LAUNCH_APP`) |
| [x] | `reo/keys.py` | 42-120 | `powershell` | `Platform.run_platform_script()` | Yes (`Capability.WINDOW_CONTROL`) |
| [x] | `reo/pointer.py` | 24-25, 110 | `ctypes.windll.user32` / `gdi32` | Guarded via `getattr(ctypes, "windll", None)` | Yes |
| [x] | `reo/core/ack.py` | 52-57, 129-133 | `win32com.client` (`SAPI.SpVoice`) | Moved to `WindowsPlatform.sapi_tokens` / `sapi_speak` | Yes |

## Legacy Files Classification

All 6 legacy files were classified as **(a) imported by live runtime code and/or test suites**, so each was migrated to `reo/platform/` (preserving Windows behavior 1:1 while failing safely off-Windows) rather than deleted:
- `reo/vision_engine.py` — imported by `reo/core/vision.py`, `reo/tools.py`, `tests/test_vision_engine.py`: migrated window rect lookup, GDI guard, WinRT OCR, and UIA script execution to `get_platform()`.
- `reo/apps.py` — imported by `reo/fastpath.py`, `reo/tools.py`, `reo/workflows.py`, `tests/test_reo.py`: migrated `_powershell()` to `get_platform().run_platform_script()`.
- `reo/keys.py` — imported by `reo/tools.py`, `tests/test_reo.py`: migrated `_powershell()` to `get_platform().run_platform_script()`.
- `reo/pointer.py` — imported by `reo/fastpath.py`, `reo/tools.py`, `tests/test_reo.py`: guarded `ctypes.windll` via `getattr(ctypes, "windll", None)`.
- `reo/workspace.py` — imported by `reo/tools.py`, `reo/vision_engine.py`, `reo/webui.py`, `reo/core/tools/project_tools.py`, `tests/test_core_orchestrator_safety.py`: migrated `os.startfile` to `get_platform().open_path()` behind `Capability.OPEN_PATH`.
- `reo/core/ack.py` — imported by `reo/core/doctor.py`: moved `win32com.client` (`SAPI.SpVoice`) calls into `WindowsPlatform.sapi_tokens` / `sapi_speak`.
