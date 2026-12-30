"""Mouse dragging and drawing: drag one control onto another, draw shapes in any canvas, paint pictures in Paint.

Positions inside a drawing are percentages of the drawing area (0,0 is the top left, 100,100 the bottom
right), so the model never has to know screen pixels. Every stroke is kept inside the area, so a drawing
cannot wander onto the toolbar and click things.
"""

from __future__ import annotations

import math
import random
import subprocess
import time
from typing import Any, Literal

from pydantic import Field, field_validator

from .. import host
from ..policy import Tier
from . import computer
from .registry import Args, ToolError, tool

Point = tuple[float, float]


# -- mouse ------------------------------------------------------------------------------------------

_MOVE, _LEFTDOWN, _LEFTUP, _ABSOLUTE, _VIRTUALDESK = 0x0001, 0x0002, 0x0004, 0x8000, 0x4000


def _send_mouse(x: int, y: int, flags: int) -> None:
    """A real mouse event at screen pixel (x, y). Apps like Paint ignore a cursor that only jumps."""
    import ctypes

    user32 = ctypes.windll.user32
    left, top = user32.GetSystemMetrics(76), user32.GetSystemMetrics(77)  # the virtual desktop
    width, height = max(1, user32.GetSystemMetrics(78) - 1), max(1, user32.GetSystemMetrics(79) - 1)
    inp = computer._INPUT()
    inp.type = 0  # INPUT_MOUSE
    inp.u.mi = computer._MOUSEINPUT(round((x - left) * 65535 / width), round((y - top) * 65535 / height), 0,
                                    flags | _MOVE | _ABSOLUTE | _VIRTUALDESK, 0, None)
    user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(inp))


def _stroke(points: list[tuple[int, int]]) -> None:
    """Press at the first point, move through the rest, release. Small steps, so apps see a smooth line."""
    if len(points) < 2:
        return
    x0, y0 = points[0]
    _send_mouse(x0, y0, 0)
    time.sleep(0.04)
    _send_mouse(x0, y0, _LEFTDOWN)
    time.sleep(0.04)
    last = (x0, y0)
    try:
        for x, y in points[1:]:
            steps = max(1, int(math.dist(last, (x, y)) // 5))
            for i in range(1, steps + 1):
                _send_mouse(round(last[0] + (x - last[0]) * i / steps), round(last[1] + (y - last[1]) * i / steps), 0)
                time.sleep(0.004)
            last = (x, y)
    finally:
        time.sleep(0.03)
        _send_mouse(last[0], last[1], _LEFTUP)
        time.sleep(0.05)


def _centre(ctl: Any) -> tuple[int, int]:
    r = ctl.BoundingRectangle
    if r.width() <= 0 or r.height() <= 0:
        raise ToolError("That control is not on screen. Take a new ui_snapshot.")
    return (r.left + r.right) // 2, (r.top + r.bottom) // 2


# -- shapes -----------------------------------------------------------------------------------------

class Shape(Args):
    kind: Literal["line", "rect", "circle"] = Field(..., description="line: points; rect: x,y,w,h; circle: x,y,r")
    points: list[list[float]] | None = Field(None, description="For line: [[x,y], ...], each 0-100")
    x: float | None = Field(None, description="rect: left edge; circle: centre")
    y: float | None = Field(None, description="rect: top edge; circle: centre")
    w: float | None = None
    h: float | None = None
    r: float | None = Field(None, description="circle radius, as a share of the area's width")
    colour: str | None = Field(None, max_length=30, description="A colour name such as Red, Blue, Green")
    fill: bool = Field(False, description="Fill the closed shape with its colour (Paint only)")

    @field_validator("points")
    @classmethod
    def _pairs(cls, v: list[list[float]] | None) -> list[list[float]] | None:
        if v is not None and (len(v) < 2 or len(v) > 400 or any(len(p) != 2 for p in v)):
            raise ValueError("points must be 2 to 400 [x, y] pairs")
        return v


def _outline(s: Shape, aspect: float) -> list[Point]:
    """The shape as a path of percentage points. Circles stay round on a wide area."""
    if s.kind == "line":
        if not s.points:
            raise ToolError("A line needs points.")
        return [(p[0], p[1]) for p in s.points]
    if s.kind == "rect":
        if None in (s.x, s.y, s.w, s.h):
            raise ToolError("A rect needs x, y, w and h.")
        x, y, w, h = s.x, s.y, s.w, s.h
        return [(x, y), (x + w, y), (x + w, y + h), (x, y + h), (x, y)]
    if None in (s.x, s.y, s.r):
        raise ToolError("A circle needs x, y and r.")
    n = 48
    return [(s.x + s.r * math.cos(2 * math.pi * i / n), s.y + s.r * aspect * math.sin(2 * math.pi * i / n))
            for i in range(n + 1)]


def _inside(s: Shape, aspect: float) -> Point:
    """A point inside the shape, for the fill bucket."""
    if s.kind == "rect":
        return (s.x + s.w / 2, s.y + s.h / 2)  # type: ignore[operator]
    if s.kind == "circle":
        return (s.x, s.y)  # type: ignore[return-value]
    pts = s.points or []
    return (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))


class _Area:
    """The drawing area on screen, with percentages mapped to pixels and kept a little inside its edges."""

    def __init__(self, left: int, top: int, width: int, height: int) -> None:
        self.left, self.top, self.width, self.height = left, top, width, height

    @property
    def aspect(self) -> float:  # how much taller a percent of width is than a percent of height
        return self.width / self.height if self.height else 1.0

    def px(self, p: Point) -> tuple[int, int]:
        x = min(98.5, max(1.5, p[0]))
        y = min(98.5, max(1.5, p[1]))
        return round(self.left + self.width * x / 100), round(self.top + self.height * y / 100)


# -- Paint ------------------------------------------------------------------------------------------

def _paint_windows() -> list[Any]:
    return [w for w in computer._uia.GetRootControl().GetChildren() if w.ClassName == "MSPaintApp"]


def _paint_window() -> Any:
    """The Paint window in front, else any Paint window."""
    fg = computer._uia.GetForegroundControl()
    top = fg.GetTopLevelControl() if fg else None
    if top is not None and top.ClassName == "MSPaintApp":
        return top
    found = _paint_windows()
    return found[0] if found else None


def _canvas_of(window: Any) -> Any | None:
    """Paint's canvas, or the biggest document/pane in another app's window."""
    if window.ClassName == "MSPaintApp":
        cv = window.Control(AutomationId="image", searchDepth=10)
        if cv.Exists(1):
            return cv
    best, area = None, 0
    for ctl, _ in computer._uia.WalkControl(window, includeTop=False, maxDepth=10):
        if ctl.ControlTypeName in ("DocumentControl", "PaneControl", "ImageControl", "GroupControl"):
            r = ctl.BoundingRectangle
            name = (ctl.Name or "").lower()
            if "canvas" in name:
                return ctl
            if r.width() * r.height() > area and r.width() > 200 and r.height() > 200:
                best, area = ctl, r.width() * r.height()
    return best


def _paint_area(canvas: Any) -> _Area:
    r = canvas.BoundingRectangle
    if r.width() < 100 or r.height() < 100:
        raise ToolError("The drawing area is too small or hidden. Maximise the window and try again.")
    # Keep off the scroll bars and the canvas edge: the inner 90 percent.
    return _Area(r.left + r.width() // 20, r.top + r.height() // 20, r.width() * 9 // 10, r.height() * 9 // 10)


_PAINT_COLOURS = {
    "black": "Black", "grey": "Grey", "gray": "Grey", "dark red": "Dark red", "maroon": "Dark red", "red": "Red",
    "orange": "Orange", "yellow": "Yellow", "green": "Green", "turquoise": "Turquoise", "cyan": "Turquoise",
    "blue": "Indigo", "indigo": "Indigo", "navy": "Indigo", "purple": "Purple", "violet": "Purple",
    "white": "White", "light grey": "Light grey", "brown": "Brown", "pink": "Rose", "rose": "Rose",
    "gold": "Gold", "light yellow": "Light yellow", "lime": "Lime", "light green": "Lime",
    "light blue": "Light turquoise", "sky blue": "Light turquoise", "light turquoise": "Light turquoise",
    "blue-grey": "Blue-grey", "lavender": "Lavender",
}


def _paint_pick(window: Any, name: str, group: str) -> bool:
    try:
        box = window.GroupControl(Name=group, searchDepth=8)
        if not box.Exists(0.5):
            return False
        if group == "Colours":
            item = box.ListItemControl(Name=name, searchDepth=4)
        elif group == "Brushes":
            item = box.ButtonControl(AutomationId="PrimaryButton", searchDepth=4)
        else:
            item = box.ButtonControl(Name=name, searchDepth=4)
        if not item.Exists(0.5):
            return False
        try:
            item.GetSelectionItemPattern().Select()  # a palette colour: selecting it needs no mouse
        except Exception:  # noqa: BLE001 - not a list item: press it
            try:
                item.GetInvokePattern().Invoke()
            except Exception:  # noqa: BLE001
                item.Click(simulateMove=False, waitTime=0.1)
        time.sleep(0.08)
        return True
    except Exception:  # noqa: BLE001 - a missing palette is not worth failing the drawing for
        return False


def _draw(window: Any, area: _Area, shapes: list[Shape]) -> dict[str, Any]:
    paint = window.ClassName == "MSPaintApp"
    try:
        window.SetActive()
        window.SetFocus()
    except Exception:  # noqa: BLE001
        pass
    time.sleep(0.3)
    if paint:
        _paint_pick(window, "", "Brushes")
    colour_now, drawn, skipped = None, 0, []
    for s in shapes:
        colour = _PAINT_COLOURS.get((s.colour or "black").strip().lower())
        if paint and colour and colour != colour_now and _paint_pick(window, colour, "Colours"):
            colour_now = colour
        elif s.colour and not colour:
            skipped.append(f"colour {s.colour}")
        path = [area.px(p) for p in _outline(s, area.aspect)]
        _stroke(path)
        drawn += 1
        closed = s.kind != "line" or bool(s.points and math.dist(s.points[0], s.points[-1]) < 0.5)
        if s.fill and paint and closed:
            if _paint_pick(window, "Fill", "Tools"):
                x, y = area.px(_inside(s, area.aspect))
                _send_mouse(x, y, 0); _send_mouse(x, y, _LEFTDOWN); _send_mouse(x, y, _LEFTUP)
                time.sleep(0.15)
                _paint_pick(window, "", "Brushes")
    out: dict[str, Any] = {"drew": drawn, "window": (window.Name or "")[:80]}
    if skipped:
        out["unknown_colours"] = sorted(set(skipped))
    return out


# -- pictures ---------------------------------------------------------------------------------------

def _S(kind: str, colour: str = "black", fill: bool = False, **kw: Any) -> Shape:
    return Shape(kind=kind, colour=colour, fill=fill, **kw)


def _house(dx: float = 0, dy: float = 0, k: float = 1.0) -> list[Shape]:
    def P(x: float, y: float) -> list[float]:
        return [dx + x * k, dy + y * k]
    return [
        _S("rect", "brown", x=dx + 30 * k, y=dy + 45 * k, w=40 * k, h=35 * k),
        _S("line", "red", True, points=[P(26, 45), P(50, 22), P(74, 45), P(26, 45)]),
        _S("rect", "brown", True, x=dx + 45 * k, y=dy + 62 * k, w=10 * k, h=18 * k),
        _S("rect", "light blue", True, x=dx + 34 * k, y=dy + 51 * k, w=8 * k, h=8 * k),
        _S("rect", "light blue", True, x=dx + 58 * k, y=dy + 51 * k, w=8 * k, h=8 * k),
    ]


def _sun(x: float = 82, y: float = 18, r: float = 6) -> list[Shape]:
    rays = []
    for i in range(8):
        a = 2 * math.pi * i / 8
        rays.append(_S("line", "orange", points=[[x + (r + 2) * math.cos(a), y + (r + 2) * 1.6 * math.sin(a)],
                                                  [x + (r + 6) * math.cos(a), y + (r + 6) * 1.6 * math.sin(a)]]))
    return [_S("circle", "gold", True, x=x, y=y, r=r), *rays]


def _tree(x: float = 14, ground: float = 80) -> list[Shape]:
    return [_S("rect", "brown", True, x=x - 2, y=ground - 22, w=4, h=22),
            _S("circle", "green", True, x=x, y=ground - 32, r=8)]


def _flower(x: float = 50, y: float = 40, k: float = 1.0) -> list[Shape]:
    petals = [_S("circle", "rose", True, x=x + 7 * k * math.cos(a), y=y + 11 * k * math.sin(a), r=4 * k)
              for a in (2 * math.pi * i / 6 for i in range(6))]
    return [_S("line", "green", points=[[x, y + 8 * k], [x, y + 45 * k]]),
            _S("line", "green", True, points=[[x, y + 30 * k], [x + 10 * k, y + 24 * k], [x + 4 * k, y + 34 * k],
                                              [x, y + 30 * k]]),
            *petals, _S("circle", "yellow", True, x=x, y=y, r=4 * k)]


def _smiley() -> list[Shape]:
    smile = [[50 + 15 * math.cos(a), 52 + 22 * math.sin(a)] for a in (math.pi * (0.15 + 0.7 * i / 20) for i in range(21))]
    return [_S("circle", "gold", True, x=50, y=50, r=22), _S("circle", "black", True, x=42, y=40, r=2.5),
            _S("circle", "black", True, x=58, y=40, r=2.5), _S("line", "black", points=smile)]


def _star(x: float = 50, y: float = 50, r: float = 25, colour: str = "gold") -> list[Shape]:
    pts = []
    for i in range(11):
        a = -math.pi / 2 + math.pi * i / 5
        rr = r if i % 2 == 0 else r * 0.42
        pts.append([x + rr * math.cos(a), y + rr * 1.6 * math.sin(a)])
    return [_S("line", colour, True, points=pts)]


def _heart() -> list[Shape]:
    pts = []
    for i in range(61):
        t = 2 * math.pi * i / 60
        hx = 16 * math.sin(t) ** 3
        hy = -(13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))
        pts.append([50 + hx * 1.6, 48 + hy * 2.4])
    return [_S("line", "red", True, points=pts)]


def _car() -> list[Shape]:
    return [_S("line", "red", True, points=[[18, 62], [18, 50], [32, 48], [40, 36], [62, 36], [70, 48], [84, 50],
                                            [84, 62], [18, 62]]),
            _S("line", "light blue", True, points=[[43, 39], [53, 39], [53, 47], [37, 47], [43, 39]]),
            _S("line", "light blue", True, points=[[56, 39], [61, 39], [66, 47], [56, 47], [56, 39]]),
            _S("circle", "black", True, x=33, y=64, r=6), _S("circle", "black", True, x=69, y=64, r=6),
            _S("line", "grey", points=[[5, 74], [95, 74]])]


def _boat() -> list[Shape]:
    waves = [[5 + i * 2.25, 78 + 2 * math.sin(i * 0.9)] for i in range(41)]
    return [_S("line", "brown", True, points=[[25, 62], [75, 62], [66, 74], [34, 74], [25, 62]]),
            _S("line", "black", points=[[50, 62], [50, 22]]),
            _S("line", "white", points=[[51, 24], [70, 56], [51, 56], [51, 24]]),
            _S("line", "red", True, points=[[51, 24], [70, 56], [51, 56], [51, 24]]),
            _S("line", "blue", points=waves)]


def _mountains() -> list[Shape]:
    return [_S("line", "grey", True, points=[[5, 80], [30, 30], [50, 62], [68, 22], [95, 80], [5, 80]]),
            *_sun(85, 16, 5)]


def _scene() -> list[Shape]:
    grass = [[2, 82], [98, 82]]
    return [*_house(dx=8, dy=2, k=0.95), *_tree(14, 82), *_tree(90, 82), *_sun(80, 15, 5),
            _S("line", "green", points=grass)]


PICTURES: dict[str, Any] = {
    "house": lambda: [*_house(), _S("line", "green", points=[[5, 80], [95, 80]])],
    "home": lambda: [*_house(), _S("line", "green", points=[[5, 80], [95, 80]])],
    "sun": lambda: _sun(50, 45, 14),
    "tree": lambda: [_S("rect", "brown", True, x=46, y=55, w=8, h=32), _S("circle", "green", True, x=50, y=38, r=18)],
    "flower": lambda: _flower(),
    "smiley": _smiley, "smile": _smiley, "smiley face": _smiley, "happy face": _smiley, "face": _smiley,
    "star": lambda: _star(),
    "heart": _heart, "love": _heart,
    "car": _car,
    "boat": _boat, "ship": _boat,
    "mountain": _mountains, "mountains": _mountains,
    "scene": _scene, "landscape": _scene, "village": _scene, "garden": lambda: [*_flower(30, 40, 0.8),
                                                                                   *_flower(65, 35, 0.9), *_sun()],
}
_SOMETHING = ("scene", "house", "flower", "smiley", "car", "boat", "mountains", "heart", "star")


def picture_for(subject: str | None) -> tuple[str, list[Shape]] | None:
    """The built-in picture for a subject ("a red car", "something"), or None if there is none."""
    words = " ".join((subject or "").lower().replace("-", " ").split())
    for filler in ("a ", "an ", "the ", "some ", "me ", "picture of ", "drawing of ", "painting of ", "nice ",
                   "beautiful ", "simple ", "little ", "cute ", "big ", "small "):
        while words.startswith(filler):
            words = words[len(filler):]
    if words in ("", "something", "anything", "picture", "a picture", "drawing", "painting", "whatever",
                 "something nice", "whatever you like", "what you want", "something cool", "art"):
        name = random.choice(_SOMETHING)
        return name, PICTURES[name]()
    for name in sorted(PICTURES, key=len, reverse=True):
        if name in words.split() or words == name or words.endswith(" " + name) or words.startswith(name + " "):
            return name, PICTURES[name]()
    return None


DESIGN_PROMPT = """You design simple pictures for a drawing robot. Reply with JSON only: a list of 4 to 40 shapes.
Positions are percent of the canvas: x from 0 (left) to 100 (right), y from 0 (top) to 100 (bottom).
Shapes:
  {"kind": "rect", "x": left, "y": top, "w": width, "h": height, "colour": "...", "fill": true}
  {"kind": "circle", "x": centre x, "y": centre y, "r": radius as percent of width, "colour": "...", "fill": true}
  {"kind": "line", "points": [[x, y], [x, y], ...], "colour": "..."}  (repeat the first point last to close it;
   a closed line can have "fill": true)
Colours: black, grey, red, dark red, orange, yellow, gold, green, lime, turquoise, light blue, blue, purple,
pink, brown, white, lavender.
Draw big shapes first and small details last. Keep everything between 5 and 95. Make it recognisable."""


def parse_design(text: str) -> list[Shape] | None:
    """The shapes in a model's design reply, skipping any it got wrong, or None if nothing usable."""
    import json
    import re as _re

    m = _re.search(r"\[.*\]", text or "", _re.S)
    if not m:
        return None
    try:
        raw = json.loads(m.group(0))
    except ValueError:
        return None
    shapes = []
    for item in raw if isinstance(raw, list) else []:
        try:
            shape = Shape.model_validate(item)
            _outline(shape, 1.6)  # refuses a rect or circle with missing numbers
            shapes.append(shape)
        except Exception:  # noqa: BLE001 - one bad shape should not lose the picture
            continue
    return shapes[:60] if len(shapes) >= 2 else None


def cannot_paint(subject: str) -> str:
    """What to tell the user when there is no ready picture of the subject."""
    return (f"I can't paint {subject.strip() or 'that'} yet. I can paint a house, sun, tree, flower, smiley, star, "
            "heart, car, boat, mountains or a whole scene. Which one would you like?")


# -- tools ------------------------------------------------------------------------------------------

class DragArgs(Args):
    from_ref: str = Field(..., pattern=r"^e\d{1,4}$", description="Control to drag, from the latest ui_snapshot")
    to_ref: str = Field(..., pattern=r"^e\d{1,4}$", description="Control to drop it on")


def _drag(a: DragArgs) -> dict[str, Any]:
    if not host.IS_WINDOWS:
        raise host.unsupported("Dragging with the mouse")
    src, dst = computer._resolve(a.from_ref), computer._resolve(a.to_ref)
    if isinstance(src, dict) or isinstance(dst, dict):
        raise ToolError("Dragging needs controls from a Windows ui_snapshot.")
    _stroke([_centre(src), _centre(dst)])
    return {"dragged": (src.Name or "")[:80], "onto": (dst.Name or "")[:80]}


@tool("ui_drag", "Drag one control from the latest ui_snapshot onto another (drag and drop) with the mouse.",
      DragArgs, Tier.T2, summary=lambda a: f"Drag {a.from_ref} onto {a.to_ref}", platforms=("win32",))
async def ui_drag(a: DragArgs) -> dict:
    return await computer._run(_drag, a)


class DrawArgs(Args):
    shapes: list[Shape] = Field(..., min_length=1, max_length=60,
                                description="Shapes to draw. Positions are percent of the drawing area: "
                                            "0,0 top left, 100,100 bottom right")
    ref: str | None = Field(None, pattern=r"^e\d{1,4}$",
                            description="Area to draw in, from ui_snapshot; omit to find the canvas by itself")


def _draw_tool(a: DrawArgs) -> dict[str, Any]:
    if not host.IS_WINDOWS:
        raise host.unsupported("Drawing with the mouse")
    if a.ref:
        ctl = computer._resolve(a.ref)
        window = ctl.GetTopLevelControl() or ctl
        canvas = ctl
    else:
        fg = computer._uia.GetForegroundControl()
        window = _paint_window() or (fg.GetTopLevelControl() if fg else None)
        if window is None:
            raise ToolError("No window to draw in. Open Paint first.")
        canvas = _canvas_of(window)
        if canvas is None:
            raise ToolError(f"Could not find a drawing area in {window.Name!r}. Open Paint first.")
    return _draw(window, _paint_area(canvas), a.shapes)


@tool("ui_draw", "Draw lines, rectangles and circles with the mouse in Paint or another drawing app's canvas. "
      "Positions are percent of the canvas (0-100). Colours by name; fill works in Paint.",
      DrawArgs, Tier.T2, summary=lambda a: f"Draw {len(a.shapes)} shape{'s' * (len(a.shapes) != 1)}",
      platforms=("win32",))
async def ui_draw(a: DrawArgs) -> dict:
    return await computer._run(_draw_tool, a)


class PaintArgs(Args):
    subject: str = Field("something", max_length=80,
                         description="What to paint: house, sun, tree, flower, smiley, star, heart, car, boat, "
                                     "mountains, scene, or something")
    shapes: list[Shape] | None = Field(None, max_length=60,
                                       description="For any other subject: the picture as shapes (see ui_draw)")


def _paint(a: PaintArgs) -> dict[str, Any]:
    if not host.IS_WINDOWS:
        raise host.unsupported("Painting")
    found = picture_for(a.subject)
    if found is None and a.shapes:
        found = (a.subject, a.shapes)
    if found is None:
        raise ToolError(f"Reo has no ready picture of {a.subject!r}. Ready pictures: "
                        f"{', '.join(sorted(set(PICTURES) - {'home', 'smile', 'love', 'ship', 'face'}))}. "
                        "Or compose it from lines, rects and circles with ui_draw.")
    name, shapes = found
    # Always a new Paint window, so a picture never lands on top of something the user is working on.
    before = {w.NativeWindowHandle for w in _paint_windows()}
    subprocess.Popen(["mspaint.exe"])  # noqa: S603,S607 - a fixed Windows program
    window = None
    for _ in range(60):
        time.sleep(0.25)
        fresh = [w for w in _paint_windows() if w.NativeWindowHandle not in before]
        if fresh:
            window = fresh[0]
            break
    if window is None:
        raise ToolError("Paint did not open.")
    time.sleep(1.5)  # let its canvas appear
    try:
        if window.GetWindowPattern().WindowVisualState != 1:
            window.Maximize()
            time.sleep(0.6)
    except Exception:  # noqa: BLE001
        pass
    canvas = _canvas_of(window)
    if canvas is None:
        raise ToolError("Could not find Paint's canvas.")
    result = _draw(window, _paint_area(canvas), shapes)
    return {"painted": name, **result}


@tool("paint_picture", "Open Paint and paint a picture with the mouse: a house, sun, tree, flower, smiley, star, "
      "heart, car, boat, mountains or a whole scene. Use subject 'something' to let Reo choose.",
      PaintArgs, Tier.T2, summary=lambda a: f"Paint {a.subject} in Paint", platforms=("win32",))
async def paint_picture(a: PaintArgs) -> dict:
    return await computer._run(_paint, a)
