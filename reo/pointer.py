"""The mouse, and an honest account of what reo can see while using it.

reo has no eyes. There is no vision model on this account - the provider was
asked and offered none - so it cannot look at the screen and find a button.
What it can do is move the pointer where it is told and click there, which is
useful when you know the coordinates and useless when you do not.

That limit is the reason play_youtube exists in tools.py: "open the channel
and click the first video" is not a clicking problem once you can work out the
video's address, and guessing at pixels would have been the worse answer.
"""
import ctypes
import math
import threading
import time

from . import config


def _show_ripple(x: int, y: int, size: int = 64) -> None:
    """A visual cyan halo/ring overlay on screen so the user can see what Reo is doing."""
    def run():
        try:
            windll = getattr(ctypes, "windll", None)
            if windll is None:
                return
            user32 = windll.user32
            gdi32 = windll.gdi32
            WS_EX_TOPMOST = 0x8
            WS_EX_TRANSPARENT = 0x20
            WS_EX_LAYERED = 0x80000
            WS_EX_TOOLWINDOW = 0x80
            WS_EX_NOACTIVATE = 0x08000000
            WS_POPUP = 0x80000000

            half = size // 2
            hwnd = user32.CreateWindowExW(
                WS_EX_TOPMOST | WS_EX_TRANSPARENT | WS_EX_LAYERED | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE,
                "STATIC", "", WS_POPUP,
                int(x) - half, int(y) - half, size, size,
                0, 0, 0, 0
            )
            if not hwnd:
                return
            user32.SetLayeredWindowAttributes(hwnd, 0x000000, 255, 1)
            user32.ShowWindow(hwnd, 8)

            for radius in range(max(4, half // 4), half - 2, max(2, half // 5)):
                hdc = user32.GetDC(hwnd)
                if not hdc:
                    break
                black_brush = gdi32.GetStockObject(4)
                rect = (ctypes.c_long * 4)(0, 0, size, size)
                user32.FillRect(hdc, rect, black_brush)

                pen = gdi32.CreatePen(0, 3, 0xE6D219)  # Reo cyan (BGR)
                old_pen = gdi32.SelectObject(hdc, pen)
                null_brush = gdi32.GetStockObject(5)
                old_brush = gdi32.SelectObject(hdc, null_brush)
                gdi32.Ellipse(hdc, half - radius, half - radius, half + radius, half + radius)
                gdi32.Ellipse(hdc, half - 2, half - 2, half + 2, half + 2)
                gdi32.SelectObject(hdc, old_brush)
                gdi32.SelectObject(hdc, old_pen)
                gdi32.DeleteObject(pen)
                user32.ReleaseDC(hwnd, hdc)
                time.sleep(0.02)

            time.sleep(0.04)
            user32.DestroyWindow(hwnd)
        except Exception:
            pass

    threading.Thread(target=run, daemon=True, name="visual-cursor").start()


def show_indicator(x: int, y: int) -> None:
    """Show the visual cursor indicator at (x, y)."""
    _show_ripple(x, y)


def _glide(pointer, target_x: int, target_y: int) -> None:
    """Smoothly glide the cursor from current location to target so the user can follow it."""
    try:
        cur = getattr(pointer, "position", None)
        if not cur:
            pointer.position = (target_x, target_y)
            return
        x0, y0 = cur
        dx, dy = target_x - x0, target_y - y0
        dist = math.hypot(dx, dy)
        if dist < 8:
            pointer.position = (target_x, target_y)
            return
        steps = min(18, max(5, int(dist / 45)))
        for i in range(1, steps):
            t = i / steps
            ease = t * t * (3.0 - 2.0 * t)
            pointer.position = (int(x0 + dx * ease), int(y0 + dy * ease))
            time.sleep(0.008)
    except Exception:
        pass
    pointer.position = (target_x, target_y)


def screen() -> tuple[int, int]:
    """Logical screen size, with Windows' display scaling taken into account.

    Without SetProcessDPIAware a 2560-wide display reports 1707 at 150%
    scaling, and every coordinate reo was given would land short and to the
    left of what the user meant.
    """
    try:
        windll = getattr(ctypes, "windll", None)
        if windll is None:
            return 0, 0
        user32 = windll.user32
        user32.SetProcessDPIAware()
        return user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)
    except Exception:
        return 0, 0


def _controller():
    from pynput.mouse import Controller
    return Controller()


def _check(x: int, y: int) -> str:
    """Refuse a coordinate that is not on the screen rather than clamping it.

    Clamping turns a misheard number into a click somewhere plausible, which
    is worse than not clicking: the corners hold Close and Start.
    """
    width, height = screen()
    if width and not (0 <= x < width and 0 <= y < height):
        return f"({x}, {y}) is off the screen, which is {width} by {height}."
    return ""


def allowed() -> str:
    if not config.ALLOW_MOUSE:
        return "Mouse control is off. Set REO_ALLOW_MOUSE=1 in .env to turn it on."
    return ""


def where() -> str:
    refused = allowed()
    if refused:
        return refused
    width, height = screen()
    try:
        pos = _controller().position
        x, y = (0, 0) if pos is None else pos
    except Exception as e:
        return f"Could not determine pointer position: {e}"
    return f"The pointer is at ({x}, {y}) on a {width} by {height} screen."


def move(x: int, y: int) -> str:
    refused = allowed() or _check(int(x), int(y))
    if refused:
        return refused
    tx, ty = int(x), int(y)
    p = _controller()
    _glide(p, tx, ty)
    _show_ripple(tx, ty)
    return f"Pointer moved to ({tx}, {ty})."


def click(x=None, y=None, button: str = "left", double: bool = False) -> str:
    from pynput.mouse import Button

    refused = allowed()
    if refused:
        return refused
    pointer = _controller()
    if x is not None and y is not None:
        refused = _check(int(x), int(y))
        if refused:
            return refused
        tx, ty = int(x), int(y)
        _glide(pointer, tx, ty)
        _show_ripple(tx, ty)
    else:
        cur = getattr(pointer, "position", None)
        if cur:
            _show_ripple(int(cur[0]), int(cur[1]))
    which = {"left": Button.left, "right": Button.right, "middle": Button.middle}
    if button not in which:
        return f"No such mouse button: {button}."
    pointer.click(which[button], 2 if double else 1)
    at = getattr(pointer, "position", None) or (x, y)
    return f"{'Double-clicked' if double else 'Clicked'} {button} at {at}."


def scroll(amount: int = -3) -> str:
    """Negative scrolls down, the way a wheel turns towards you."""
    refused = allowed()
    if refused:
        return refused
    _controller().scroll(0, int(amount))
    return f"Scrolled {'down' if int(amount) < 0 else 'up'} {abs(int(amount))}."
