"""Vision tools: screen capture, OCR, screen search (ideas 18-25)."""

from __future__ import annotations

import asyncio
import base64

from pydantic import Field

from ..policy import Tier
from .registry import Args, tool


class ScreenshotArgs(Args):
    monitor: int = Field(0, ge=0, le=4, description="Monitor number (0 = primary)")
    region: list[int] | None = Field(None, description="[x, y, w, h] crop region")


@tool("screen_capture", "Take a screenshot as image data, for saving or sending. It does not say what is on "
      "the screen: use screen_describe for that.",
      ScreenshotArgs, Tier.T0, summary=lambda a: "Capture screen")
async def screen_capture(a: ScreenshotArgs) -> dict:
    from ..vision import capture_screen
    region_tuple = tuple(a.region) if a.region and len(a.region) == 4 else None
    img = await asyncio.to_thread(capture_screen, a.monitor, region_tuple)
    b64 = base64.b64encode(img).decode()
    return {"image_base64": b64, "size_bytes": len(img), "format": "png",
            "note": "This is only image data: nothing here says what is on the screen. To tell the user what is on "
                    "it, call screen_describe. Never guess."}


class OcrArgs(Args):
    text: str = Field("", description="Unused — runs on latest screenshot")


@tool("screen_ocr", "Run OCR on the latest screenshot and return text.",
      OcrArgs, Tier.T0, summary=lambda a: "OCR screen")
async def screen_ocr(a: OcrArgs) -> dict:
    from ..vision import capture_screen, ocr_local
    img = await asyncio.to_thread(capture_screen)
    text = await asyncio.to_thread(ocr_local, img)
    return {"text": text[:5000], "truncated": len(text) > 5000}


class ScreenSearchArgs(Args):
    query: str = Field(..., min_length=1, max_length=200)
    limit: int = Field(5, ge=1, le=20)


@tool("screen_search", "Search through screen capture history (OCR text).",
      ScreenSearchArgs, Tier.T0, taints=True, summary=lambda a: f"Search screens: {a.query[:40]}")
async def screen_search(a: ScreenSearchArgs) -> dict:
    from . import context
    hub = context._hub  # type: ignore[attr-defined]
    if not hasattr(hub, 'screen_history') or hub.screen_history is None:
        return {"results": [], "note": "Screen history not running"}
    results = hub.screen_history.search(a.query, limit=a.limit)
    return {"results": results, "count": len(results)}


class DescribeArgs(Args):
    question: str = Field("What is on the screen?", max_length=300)


def _read_screen() -> dict:
    """What is on screen, read on this computer: the window in front, the open windows, and the visible text.

    Private windows (password managers, private browsing) are blacked out before the text is read, and nothing
    leaves the computer here: the brain describes the screen from this text.
    """
    from ..private_windows import blackout_png
    from ..vision import capture_screen, ocr_local
    from . import desktop

    front = ""
    windows: list[str] = []
    try:
        rows = desktop._windows()
        rows = rows.get("windows", rows) if isinstance(rows, dict) else rows
        for w in rows:
            title = str(w.get("title") or "").strip()
            if not title:
                continue
            if w.get("focused") or w.get("foreground"):
                front = title
            if not w.get("minimized"):
                windows.append(title[:100])
    except Exception:  # noqa: BLE001 - the text alone is still useful
        pass
    if not front and windows:
        front = windows[0]
    png = capture_screen()
    try:
        import io

        from PIL import Image

        if Image.open(io.BytesIO(png)).convert("L").getextrema()[1] < 8:
            return {"screen": "black", "note": "The screen is locked, asleep or showing nothing, so there is nothing "
                                               "to read. Tell the user that."}
    except Exception:  # noqa: BLE001
        pass
    try:
        png = blackout_png(png)
    except Exception:  # noqa: BLE001
        pass
    text = ""
    for _ in range(2):  # Windows OCR now and then returns nothing the first time
        text = (ocr_local(png) or "").strip()
        if text:
            break
    return {"window_in_front": front[:160], "open_windows": windows[:15], "visible_text": text[:4000],
            "note": "Describe the screen to the user from this. Text is read left to right, top to bottom."}


@tool("screen_describe", "Look at the screen and say what is on it: the window in front, open windows and the "
      "text that can be read. Use for 'what's on my screen', 'what am I looking at', 'read this'.",
      DescribeArgs, Tier.T0, taints=True, summary=lambda a: "Look at the screen")
async def screen_describe(a: DescribeArgs) -> dict:
    return await asyncio.to_thread(_read_screen)
