# Reo Cross-Platform Migration Tracker

Audit of Windows-specific APIs (`ctypes.windll`, `win32*`, `winsound`, `os.startfile`, `powershell`, `winreg`) in `reo/`, ordered by migration priority.

| Status | File | Line | Windows API | Target `Platform` Method | Capability Check? |
|---|---|---|---|---|---|
| [x] | `reo/core/tools/media.py` | 86-87 | `ctypes.windll.user32.keybd_event` | `Platform.media()` | Yes (`Capability.MEDIA_KEYS`) |
| [x] | `reo/core/tools/desktop.py` | 22-24, 126-232 | `win32gui`, `win32con`, `win32process`, `powershell.exe`, `ctypes.windll.user32` | `Platform.list_installed_apps` / `list_windows` / `focus_window` / `set_window_state` / `close_window` | Yes (`Capability.WINDOW_CONTROL`) |
| [x] | `reo/core/tools/screenshot_tools.py` | 55-57 | `win32gui` (`GetForegroundWindow`, `GetWindowRect`) | `Platform.active_window_rect()` | Yes (`Capability.SCREENSHOT`) |
| [ ] | `reo/core/tools/ambient_tools.py` | 37-69 | `win32gui`, `win32process` | `Platform.list_windows()` | Yes (`Capability.WINDOW_CONTROL`) |
| [ ] | `reo/core/tools/computer.py` | 221 | `ctypes.windll.user32.SendInput` | Guard behind `Capability` / `sys.platform` | Yes |
| [ ] | `reo/core/tools/privacy_tools.py` | 147-171 | `winreg` | Keep Windows-only behind capability check | Yes |
| [ ] | `reo/core/tools/quick_settings_tools.py` | 19-23 | `powershell` | Keep Windows-only (`platforms=("win32",)`) | Yes |
| [ ] | `reo/core/tools/search_tools.py` | 26, 62 | `powershell` | Fallback to `Path.rglob` off-Windows | No |
| [ ] | `reo/core/tools/settings_tools.py` | 19 | `powershell` | Keep Windows-only (`platforms=("win32",)`) | Yes |
| [ ] | `reo/vision_engine.py` | 43-105, 287, 444 | `win32gui`, `win32ui`, `ctypes.windll`, `powershell` | `Platform.screenshot()` + OCR fallback | Yes (`Capability.SCREENSHOT`) |
| [ ] | `reo/workspace.py` | 152 | `os.startfile` | `Platform.open_path()` | Yes (`Capability.OPEN_PATH`) |
| [ ] | `reo/apps.py` | 51-100 | `powershell` | `Platform.launch_app()` | Yes (`Capability.LAUNCH_APP`) |
| [ ] | `reo/keys.py` | 42-120 | `powershell` | `Platform.focus_window()` | Yes (`Capability.WINDOW_CONTROL`) |
| [ ] | `reo/pointer.py` | 24-25, 110 | `ctypes.windll.user32` / `gdi32` | Guard behind `Capability` | Yes |
| [ ] | `reo/shell.py` | 62, 82 | `powershell` | Shell adapter / `Unsupported` | Yes |
| [ ] | `reo/system.py` | 40 | `ctypes.windll.user32` | `Platform` helper | Yes |
| [ ] | `reo/core/ack.py` | 52-57, 129-133 | `win32com.client` (`SAPI.SpVoice`) | Keep Windows TTS behind `sys.platform == "win32"` | Yes |
