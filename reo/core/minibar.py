"""The mini bar: two small always-on-top windows that show Reo at work while its main window is out of sight.

  bar    bottom centre, just above the taskbar: what Reo is hearing, then what it is doing.
  toast  top right: the answer when a request finishes ("Your website is ready" with Show folder).

Both load the same page as the main window with ?mini=bar / ?mini=toast, and ask to be shown or hidden through
`MiniApi`. They never take the keyboard focus, never appear in the taskbar, and are only shown while the main
window is not in front (there the main window already shows everything).
"""

from __future__ import annotations

import ctypes
import logging
import os
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

log = logging.getLogger(__name__)

# Logical pixels (pywebview scales them for the display).
SIZES = {"bar": (660, 84), "toast": (400, 210)}  # the pill or card, plus 10px all round for its shadow
MARGIN = 4


def _sites_dir() -> Path:
    from .tools.site_builder import sites_folder

    return sites_folder().resolve()


def geometry(kind: str, work: tuple[int, int, int, int], scale: float = 1.0) -> tuple[int, int, int, int]:
    """(x, y, width, height) for a window on a work area (left, top, right, bottom) in physical pixels."""
    left, top, right, bottom = (round(v / scale) for v in work)
    w, h = SIZES[kind]
    if kind == "bar":
        return left + (right - left - w) // 2, bottom - h - MARGIN, w, h
    return right - w - MARGIN, top + MARGIN, w, h


def work_area() -> tuple[tuple[int, int, int, int], float]:
    """The primary display's work area (the screen less the taskbar) and its scale."""
    if sys.platform != "win32":
        return (0, 0, 1440, 900), 1.0
    try:
        import ctypes

        import win32api

        mon = win32api.MonitorFromPoint((0, 0), 1)
        work = tuple(win32api.GetMonitorInfo(mon)["Work"])
        scale = 1.0
        try:
            if ctypes.windll.user32.IsProcessDPIAware():  # only then are the numbers in physical pixels
                scale = ctypes.windll.shcore.GetScaleFactorForDevice(0) / 100.0
        except (AttributeError, OSError):
            pass
        return work, scale or 1.0  # type: ignore[return-value]
    except Exception:  # noqa: BLE001 - a sensible default rather than no bar
        return (0, 0, 1920, 1040), 1.0


# Win32 through ctypes, never pywin32: ctypes lets go of Python's lock while Windows works. These calls send messages
# to Reo's window thread, which itself needs that lock to run its callbacks, so holding it here deadlocks the app.
_HWNDS: dict[str, int] = {}


def _user32() -> Any:
    import ctypes

    return ctypes.windll.user32


def _hwnd(title: str) -> int:
    """This process's window with this title (another copy of Reo has windows with the same titles)."""
    if sys.platform != "win32":
        return 0
    import ctypes
    from ctypes import wintypes

    u = _user32()
    cached = _HWNDS.get(title, 0)
    if cached and u.IsWindow(cached):
        return cached
    found: list[int] = []
    me = os.getpid()
    buf = ctypes.create_unicode_buffer(256)
    pid = wintypes.DWORD()

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def visit(hwnd: int, _: int) -> bool:
        u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value == me:  # our own windows only; their text is read without sending a message
            u.InternalGetWindowText(hwnd, buf, 256)
            if buf.value == title:
                found.append(hwnd)
                return False
        return True

    u.EnumWindows(visit, 0)
    if found:
        _HWNDS[title] = found[0]
    return found[0] if found else 0


GWL_EXSTYLE, WS_EX_TOOLWINDOW, WS_EX_NOACTIVATE, WS_EX_APPWINDOW = -20, 0x80, 0x08000000, 0x40000


def tool_window(title: str) -> None:
    """Keep the window out of the taskbar and Alt+Tab, and never let it take the focus."""
    hwnd = _hwnd(title)
    if not hwnd:
        return
    u = _user32()
    style = u.GetWindowLongW(hwnd, GWL_EXSTYLE)
    u.SetWindowLongW(hwnd, GWL_EXSTYLE, (style | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE) & ~WS_EX_APPWINDOW)
    glass(hwnd)


class _Margins(ctypes.Structure if sys.platform == "win32" else object):  # type: ignore[misc]
    _fields_ = [("left", ctypes.c_int), ("right", ctypes.c_int), ("top", ctypes.c_int), ("bottom", ctypes.c_int)] \
        if sys.platform == "win32" else []


def glass(hwnd: int) -> None:
    """Make the window see-through where the page draws nothing, so only the pill and the card show. Windows draws
    no frame, border, rounding or tint of its own: the page draws all of it."""
    dwm = ctypes.windll.dwmapi

    def attr(name: int, value: int) -> None:
        v = ctypes.c_int(value)
        dwm.DwmSetWindowAttribute(hwnd, name, ctypes.byref(v), ctypes.sizeof(v))

    try:
        dwm.DwmExtendFrameIntoClientArea(hwnd, ctypes.byref(_Margins(-1, -1, -1, -1)))
        attr(38, 1)  # DWMWA_SYSTEMBACKDROP_TYPE: none (no grey glass)
        attr(33, 1)  # DWMWA_WINDOW_CORNER_PREFERENCE: do not round (the pill is drawn by the page)
        attr(34, -2)  # DWMWA_BORDER_COLOR: none (DWMWA_COLOR_NONE, 0xFFFFFFFE)
    except (AttributeError, OSError):
        pass


def give_back_focus(hwnd: int) -> None:
    """Showing a window makes it the active one; hand the keyboard straight back to the app the user was in."""
    if sys.platform != "win32" or not hwnd:
        return
    u = _user32()
    if u.IsWindow(hwnd) and u.GetForegroundWindow() != hwnd:
        u.SetForegroundWindow(hwnd)  # allowed: this process holds the foreground right now


def in_front(title: str) -> bool:
    """Is the window with this title visible and the one the user is using?"""
    if sys.platform != "win32":
        return False
    hwnd = _hwnd(title)
    u = _user32()
    return bool(hwnd) and bool(u.IsWindowVisible(hwnd)) and not u.IsIconic(hwnd) and u.GetForegroundWindow() == hwnd


def away(title: str) -> bool:
    """Is Reo's window open but the user working in another app (or has minimised it)? Then the bar stands in
    for it. A window closed to the tray is not "away": Reo was put away on purpose."""
    if sys.platform != "win32":
        return False
    hwnd = _hwnd(title)
    u = _user32()
    return bool(hwnd) and bool(u.IsWindowVisible(hwnd)) and (bool(u.IsIconic(hwnd)) or u.GetForegroundWindow() != hwnd)


def _foreground() -> int:
    return int(_user32().GetForegroundWindow() or 0) if sys.platform == "win32" else 0


class MiniApi:
    """What the mini pages may ask of the host. Names with a leading underscore are not exposed to the page."""

    def __init__(self, kind: str, windows: dict[str, Any], main_title: str, open_main: Callable[[], None],
                 enabled: Callable[[], bool]):
        self._kind = kind
        self._windows = windows
        self._main_title = main_title
        self._open_main = open_main
        self._enabled = enabled
        self._shown = False
        self._box = (0, 0, *SIZES[kind])  # where the window was made: x, y, width, height
        self._height = SIZES[kind][1]

    def show(self) -> bool:
        """Show this window, unless the main window is in front (it shows the same thing) or the bar is off."""
        win = self._windows.get(self._kind)
        if win is None or not self._enabled() or in_front(self._main_title):
            self.hide()  # Reo's own window came to the front: it shows the same thing
            return False
        if not self._shown:
            try:
                before = _foreground()
                x, y, _, h = self._box
                win.move(x, y + h - self._height if self._kind == "bar" else y)
                win.show()
                give_back_focus(before)
                self._shown = True
            except Exception:  # noqa: BLE001
                log.exception("showing the mini %s failed", self._kind)
                return False
        return True

    def status(self) -> dict[str, bool]:
        """Polled by the bar: is Reo's window open but out of sight?"""
        return {"away": self._enabled() and away(self._main_title)}

    def fit(self, css_w: float, css_h: float, inner_w: float) -> bool:
        """The page reports its card's height; the window takes it, so no empty window shows around the card.
        The bar keeps its place just above the taskbar."""
        win = self._windows.get(self._kind)
        h = max(40, min(400, round(float(css_h))))
        if win is None or self._kind == "bar" or h == self._height:  # the bar has one fixed size
            return True
        self._height = h
        x, y, w, _ = self._box
        try:
            win.resize(w, h)
            if self._kind == "bar" and self._shown:  # keep its bottom edge; a hidden window waits off-screen
                win.move(x, y + self._box[3] - h)
        except Exception:  # noqa: BLE001
            log.exception("sizing the mini %s failed", self._kind)
        return True

    def hide(self) -> bool:
        win = self._windows.get(self._kind)
        if win is not None:  # always: a window can be on screen before the page first asks
            try:
                win.hide()
            except Exception:  # noqa: BLE001
                log.exception("hiding the mini %s failed", self._kind)
            self._shown = False
        return True

    def open_reo(self) -> bool:
        """Bring the main window forward (and put the mini windows away)."""
        for name in self._windows:
            api = self._windows[name].__dict__.get("_reo_api")
            if api is not None:
                api.hide()
        self._open_main()
        return True

    def show_folder(self, path: str) -> bool:
        """Open the folder of a page Reo made. Only folders inside Reo Sites."""
        return open_site(path, reveal=True)


def open_site(path: str, reveal: bool = False) -> bool:
    """Open a page Reo made (or, with reveal, its folder) in the user's own apps. Only inside Reo Sites: anything
    else is refused, so a crafted path can never launch a program."""
    try:
        target = Path(path).resolve()
        folder = target if target.is_dir() else target.parent
        root = _sites_dir()
        if folder != root and root not in folder.parents:
            return False
        if not reveal and not (target.is_file() and target.suffix.lower() in (".html", ".htm")):
            return False
        if sys.platform == "win32":
            os.startfile(str(folder if reveal else target))  # noqa: S606 - inside Reo Sites, checked above
        return True
    except (OSError, ValueError):
        return False


def create(webview: Any, url: str, main_title: str, open_main: Callable[[], None],
           enabled: Callable[[], bool]) -> dict[str, Any]:
    """Create both mini windows, hidden. Call before webview.start()."""
    windows: dict[str, Any] = {}
    work, scale = work_area()
    sep = "&" if "?" in url.split("#")[0] else "?"
    base, _, frag = url.partition("#")
    for kind in ("bar", "toast"):
        x, y, w, h = geometry(kind, work, scale)
        api = MiniApi(kind, windows, main_title, open_main, enabled)
        api._box = (x, y, w, h)
        # Glass needs a see-through window, and pywebview only makes one that is not created hidden (it shows it
        # once the page starts loading). So it is made off-screen, the page hides it at once, and show() moves it
        # into place.
        win = webview.create_window(
            f"{main_title} {kind}", f"{base}{sep}mini={kind}#{frag}", js_api=api, width=w, height=h,
            x=work[0] - 4000, y=y, min_size=(120, 40), frameless=True, easy_drag=False, resizable=False, on_top=True,
            transparent=True, focus=False, shadow=False,
        )
        win.__dict__["_reo_api"] = api
        title = f"{main_title} {kind}"

        def loaded(t: str = title, wnd: Any = win, size: tuple[int, int] = (w, h)) -> None:
            tool_window(t)
            try:
                wnd.resize(*size)  # pywebview takes a title bar's height off a frameless window when it makes it
            except Exception:  # noqa: BLE001
                log.exception("sizing the mini window failed")

        win.events.loaded += loaded
        windows[kind] = win
    return windows
