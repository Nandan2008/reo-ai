"""Black out password manager windows in screenshots before anything sees them.

From Freefall (github.com/walidboulanouar/freefall, MIT): screenshots go to a vision model, often a hosted one, and
a password manager open on screen would go with them. The visible part of these apps' windows is painted black.
"""

from __future__ import annotations

import io
import logging
import sys

log = logging.getLogger(__name__)

# Process names (lower case, no .exe) of password managers and the Windows credential dialogs.
PASSWORD_APPS = frozenset({
    "1password", "bitwarden", "keepass", "keepassxc", "keeper", "keeperpasswordmanager", "dashlane", "lastpass",
    "protonpass", "proton pass", "roboform", "enpass", "nordpass", "passwordboss", "sticky password", "zoho vault",
    "credentialuibroker", "consent",  # Windows credential prompt and the UAC prompt
})


def _rects_windows() -> list[tuple[int, int, int, int]]:
    import psutil
    import win32gui
    import win32process

    found: list[tuple[int, int, int, int]] = []
    names: dict[int, str] = {}

    def visit(hwnd: int, _: object) -> bool:
        try:
            if not win32gui.IsWindowVisible(hwnd) or win32gui.IsIconic(hwnd):
                return True
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            if pid not in names:
                try:
                    names[pid] = psutil.Process(pid).name().lower().removesuffix(".exe")
                except Exception:  # noqa: BLE001 - the process may be gone or protected
                    names[pid] = ""
            name = names[pid]
            if name in PASSWORD_APPS or any(name.startswith(p) for p in ("1password", "bitwarden", "keepass")):
                left, top, right, bottom = win32gui.GetWindowRect(hwnd)
                if right > left and bottom > top:
                    found.append((left, top, right, bottom))
        except Exception:  # noqa: BLE001 - windows come and go while we walk them
            pass
        return True

    win32gui.EnumWindows(visit, None)
    return found


def private_rects() -> list[tuple[int, int, int, int]]:
    """Screen rectangles (left, top, right, bottom) of visible password manager windows."""
    if sys.platform != "win32":
        return []
    try:
        return _rects_windows()
    except Exception:  # noqa: BLE001
        log.exception("could not list password manager windows")
        return []


def blackout_image(img, origin: tuple[int, int] = (0, 0), rects: list[tuple[int, int, int, int]] | None = None) -> int:
    """Paint the rectangles black on a PIL image whose top-left pixel is at screen point `origin`. Returns how many."""
    from PIL import ImageDraw

    rects = private_rects() if rects is None else rects
    if not rects:
        return 0
    draw = ImageDraw.Draw(img)
    ox, oy = origin
    for left, top, right, bottom in rects:
        draw.rectangle((left - ox, top - oy, right - ox, bottom - oy), fill=(0, 0, 0))
    return len(rects)


def blackout_png(png: bytes, origin: tuple[int, int] = (0, 0), rects: list[tuple[int, int, int, int]] | None = None) -> bytes:
    rects = private_rects() if rects is None else rects
    if not rects:
        return png
    from PIL import Image

    img = Image.open(io.BytesIO(png)).convert("RGB")
    blackout_image(img, origin, rects)
    out = io.BytesIO()
    img.save(out, format="PNG")
    return out.getvalue()
