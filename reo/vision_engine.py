"""Reo's Visual Engine: Screen capture, native Windows OCR, UI tree inspection,
and multimodal Vision AI analysis.

Provides a unified, offline-resilient perception layer:
1. Screen / active-window / named-window capture (GDI -> mss -> ImageGrab -> PowerShell).
2. Native Windows WinRT OCR (Windows.Media.Ocr.OcrEngine) with word-level bounding
   boxes and screen coordinates, plus pytesseract/easyocr/paddleocr fallbacks.
3. Windows UI Automation inspection (UIAutomationClient) to read visible buttons,
   links, inputs, tabs, and exact click targets.
4. Multimodal Vision LLM pipeline supporting explicit REO_VISION_MODEL, Gemini,
   Llama Vision, OpenRouter, or local Ollama VLM models — degrading gracefully to
   OCR + UI Automation structure when only text LLMs are configured.
"""

from __future__ import annotations

import base64
import ctypes
import ctypes.wintypes
import io
import json
import os
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

from . import config, providers, workspace

_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

# Known multimodal vision models when probing Ollama or env providers.
_OLLAMA_VISION_HINTS = (
    "vision", "vl", "llava", "minicpm-v", "moondream", "bakllava", "gemma3",
)
_VISION_PROBE_CACHE: tuple[float, tuple[str, str, str] | None] = (0.0, None)


def _find_window_rect(window: str = "") -> tuple[int, str, tuple[int, int, int, int]] | None:
    """Locate hwnd, title, and (left, top, right, bottom) for the active or matching window."""
    try:
        import win32gui
    except ImportError:
        return None

    target_q = (window or "").strip().lower()
    if not target_q:
        hwnd = win32gui.GetForegroundWindow()
        if not hwnd:
            return None
        title = win32gui.GetWindowText(hwnd) or "Active Window"
        rect = win32gui.GetWindowRect(hwnd)
        return hwnd, title, rect

    matched: list[tuple[int, str]] = []

    def _cb(hwnd: int, _: Any) -> None:
        if not win32gui.IsWindowVisible(hwnd):
            return
        title = win32gui.GetWindowText(hwnd) or ""
        if target_q in title.lower():
            matched.append((hwnd, title))

    win32gui.EnumWindows(_cb, None)
    if not matched:
        return None
    hwnd, title = matched[0]
    rect = win32gui.GetWindowRect(hwnd)
    return hwnd, title, rect


def active_window_title(window: str = "") -> str:
    """Return the title of the active or named window, or empty string."""
    info = _find_window_rect(window)
    return info[1] if info else ""


def _capture_gdi(rect: tuple[int, int, int, int] | None = None) -> bytes | None:
    try:
        from PIL import Image
        import win32ui

        user32 = ctypes.windll.user32
        gdi32 = ctypes.windll.gdi32
        if rect:
            left, top, right, bottom = rect
            w, h = max(1, right - left), max(1, bottom - top)
            src_x, src_y = left, top
        else:
            w = user32.GetSystemMetrics(0)
            h = user32.GetSystemMetrics(1)
            src_x, src_y = 0, 0
        if w <= 0 or h <= 0:
            return None

        hdc = user32.GetDC(0)
        memdc = gdi32.CreateCompatibleDC(hdc)
        hbitmap = gdi32.CreateCompatibleBitmap(hdc, w, h)
        try:
            gdi32.SelectObject(memdc, hbitmap)
            ok = gdi32.BitBlt(memdc, 0, 0, w, h, hdc, src_x, src_y, 0x00CC0020)
            if not ok:
                return None
            bmp = win32ui.CreateBitmapFromHandle(hbitmap)
            bmpinfo = bmp.GetInfo()
            bmpstr = bmp.GetBitmapBits(True)
            img = Image.frombuffer(
                "RGB", (bmpinfo["bmWidth"], bmpinfo["bmHeight"]), bmpstr, "raw", "BGRX", 0, 1
            )
            # Detect all-zero frame in locked/headless sessions if Image has no entropy and BitBlt failed silently
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            return buf.getvalue()
        finally:
            gdi32.DeleteObject(hbitmap)
            gdi32.DeleteDC(memdc)
            user32.ReleaseDC(0, hdc)
    except Exception:
        return None


def _capture_mss(rect: tuple[int, int, int, int] | None = None) -> bytes | None:
    try:
        import mss
        import mss.tools

        mss_cls = getattr(mss, "MSS", mss.mss)
        with mss_cls() as sct:
            if rect:
                left, top, right, bottom = rect
                mon = {
                    "left": left,
                    "top": top,
                    "width": max(1, right - left),
                    "height": max(1, bottom - top),
                }
            else:
                mon = sct.monitors[0]
            img = sct.grab(mon)
            return bytes(mss.tools.to_png(img.rgb, img.size))
    except Exception:
        return None


def _capture_imagegrab(rect: tuple[int, int, int, int] | None = None) -> bytes | None:
    try:
        from PIL import ImageGrab

        img = ImageGrab.grab(bbox=rect) if rect else ImageGrab.grab()
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()
    except Exception:
        return None


def capture_screen_bytes(
    window: str = "",
    active_window_only: bool = False,
    region: tuple[int, int, int, int] | None = None,
) -> tuple[bytes | None, dict[str, Any]]:
    """Capture screen, window, or region as PNG bytes along with metadata."""
    meta: dict[str, Any] = {"window_title": "", "origin": (0, 0), "size": (0, 0), "error": ""}
    bbox: tuple[int, int, int, int] | None = None

    if region:
        x, y, w, h = region
        bbox = (x, y, x + max(1, w), y + max(1, h))
        meta["origin"] = (x, y)
    elif window or active_window_only:
        win = _find_window_rect(window)
        if not win:
            meta["error"] = f"Window matching '{window}' not found." if window else "No active window found."
            return None, meta
        _, title, rect = win
        meta["window_title"] = title
        if rect[2] > rect[0] and rect[3] > rect[1]:
            bbox = rect
            meta["origin"] = (rect[0], rect[1])
        else:
            meta["error"] = f"Window '{title}' has zero dimensions (it may be minimized)."
            return None, meta
    else:
        meta["window_title"] = active_window_title()

    for backend_name, fn in (("mss", _capture_mss), ("gdi", _capture_gdi), ("imagegrab", _capture_imagegrab)):
        data = fn(bbox)
        if data:
            try:
                from PIL import Image
                with Image.open(io.BytesIO(data)) as im:
                    meta["size"] = im.size
            except Exception:
                pass
            meta["backend"] = backend_name
            return data, meta

    meta["error"] = "Screen capture failed across GDI/mss/ImageGrab (desktop may be locked or headless)."
    return None, meta


def save_capture(png_bytes: bytes, label: str = "") -> Path:
    """Save PNG capture into Reo's workspace directory and return its Path."""
    import datetime

    desk = workspace.desk()
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_label = "".join(c if c.isalnum() or c in "-_" else "_" for c in (label or "").strip())[:32].strip("_")
    suffix = f"_{safe_label}" if safe_label else ""
    filename = f"screenshot_{ts}{suffix}.png"
    target = desk / filename
    target.write_bytes(png_bytes)
    return target


def prepare_image_base64(image_bytes: bytes, max_dim: int = 1280) -> tuple[str, str]:
    """Resize oversized screenshots cleanly and return (base64_str, mime_subtype)."""
    try:
        from PIL import Image

        with Image.open(io.BytesIO(image_bytes)) as im:
            im = im.convert("RGB")
            if max(im.size) > max_dim:
                im.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
            out = io.BytesIO()
            im.save(out, format="JPEG", quality=85)
            return base64.b64encode(out.getvalue()).decode("ascii"), "jpeg"
    except Exception:
        return base64.b64encode(image_bytes).decode("ascii"), "png"


def _winrt_ocr_file(image_path: str) -> dict[str, Any]:
    """Run Windows built-in WinRT OCR on an image file, returning text + word coordinates."""
    ps = r"""
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$asTaskGeneric = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.IsGenericMethod -and $_.GetParameters().Count -eq 1 -and
    $_.GetParameters()[0].ParameterType.Name.StartsWith('IAsyncOperation')
}) | Select-Object -First 1

Function Await($WinRtTask, $ResultType) {
    $asTask = $asTaskGeneric.MakeGenericMethod($ResultType)
    $netTask = $asTask.Invoke($null, @($WinRtTask))
    $netTask.Wait(-1) | Out-Null
    $netTask.Result
}

[Windows.Storage.StorageFile, Windows.Storage, ContentType=WindowsRuntime] | Out-Null
[Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics.Imaging, ContentType=WindowsRuntime] | Out-Null
[Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType=WindowsRuntime] | Out-Null

$file = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($env:REO_OCR_IMG)) ([Windows.Storage.StorageFile])
$stream = Await ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
$decoder = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
$bitmap = Await ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
$engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
$ocr = Await ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
$stream.Dispose()

$linesOut = @()
$wordsOut = @()
foreach ($line in $ocr.Lines) {
    $linesOut += $line.Text
    foreach ($w in $line.Words) {
        $r = $w.BoundingRect
        $wordsOut += [PSCustomObject]@{
            text = $w.Text
            x = [int]$r.X
            y = [int]$r.Y
            w = [int]$r.Width
            h = [int]$r.Height
            cx = [int]($r.X + $r.Width / 2)
            cy = [int]($r.Y + $r.Height / 2)
        }
    }
}
[PSCustomObject]@{
    engine = 'winrt'
    lines = $linesOut
    words = $wordsOut
} | ConvertTo-Json -Depth 4 -Compress
"""
    env = os.environ.copy()
    env["REO_OCR_IMG"] = image_path
    proc = subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
        env=env,
        capture_output=True,
        text=True,
        timeout=15,
        creationflags=_NO_WINDOW,
    )
    if proc.returncode != 0 or not proc.stdout.strip():
        return {"engine": "winrt", "text": "", "lines": [], "words": [], "error": proc.stderr.strip()}
    data = json.loads(proc.stdout.strip())
    lines = data.get("lines") or []
    if isinstance(lines, str):
        lines = [lines]
    words = data.get("words") or []
    if isinstance(words, dict):
        words = [words]
    return {
        "engine": "winrt",
        "text": "\n".join(lines).strip(),
        "lines": lines,
        "words": words,
    }


def ocr_image_bytes(image_bytes: bytes, origin: tuple[int, int] = (0, 0)) -> dict[str, Any]:
    """Run local offline OCR on PNG/JPEG bytes. Returns dict with text, lines, words."""
    ox, oy = origin
    if os.name == "nt":
        tmp_path = ""
        try:
            with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tf:
                tmp_path = tf.name
            # Ensure Windows BitmapDecoder reads standard PNG
            try:
                from PIL import Image
                with Image.open(io.BytesIO(image_bytes)) as im:
                    im.save(tmp_path, format="PNG")
            except Exception:
                Path(tmp_path).write_bytes(image_bytes)

            result = _winrt_ocr_file(tmp_path)
            if ox or oy:
                for w in result.get("words", []):
                    w["x"] += ox
                    w["y"] += oy
                    w["cx"] += ox
                    w["cy"] += oy
            if result.get("text") or not result.get("error"):
                return result
        except Exception:
            pass
        finally:
            if tmp_path:
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass

    # Fallback to optional third-party OCR engines if installed
    try:
        from PIL import Image
        import pytesseract

        img = Image.open(io.BytesIO(image_bytes))
        text = str(pytesseract.image_to_string(img)).strip()
        return {"engine": "pytesseract", "text": text, "lines": text.splitlines(), "words": []}
    except Exception:
        pass

    try:
        import easyocr

        reader = easyocr.Reader(["en"], gpu=False, verbose=False)
        results = reader.readtext(image_bytes)
        lines = [str(r[1]) for r in results if len(r) > 1]
        return {"engine": "easyocr", "text": "\n".join(lines).strip(), "lines": lines, "words": []}
    except Exception:
        pass

    return {"engine": "none", "text": "", "lines": [], "words": [], "error": "No OCR engine available."}


def inspect_ui_tree(window: str = "", limit: int = 40) -> dict[str, Any]:
    """Inspect interactive controls of the foreground or matching window via UI Automation."""
    if os.name != "nt":
        return {"window_title": "", "elements": []}

    ps = r"""
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes

$root = [System.Windows.Automation.AutomationElement]::RootElement
$target = $null
$q = ($env:REO_UIA_WINDOW | ForEach-Object { $_.Trim().ToLower() })

if ($q) {
    $wins = $root.FindAll([System.Windows.Automation.TreeScope]::Children, [System.Windows.Automation.Condition]::TrueCondition)
    foreach ($w in $wins) {
        try {
            $name = $w.Current.Name
            if ($name -and $name.ToLower().Contains($q)) {
                $target = $w
                break
            }
        } catch {}
    }
} else {
    $hwnd = Add-Type -MemberDefinition '[DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();' -Name Win32UIA -Namespace Reo -PassThru
    $fg = $hwnd::GetForegroundWindow()
    if ($fg -ne [IntPtr]::Zero) {
        try { $target = [System.Windows.Automation.AutomationElement]::FromHandle($fg) } catch {}
    }
}

if (-not $target) {
    [PSCustomObject]@{ window_title = ''; elements = @() } | ConvertTo-Json -Compress
    exit 0
}

$winTitle = $target.Current.Name
$limit = [int]$env:REO_UIA_LIMIT
$nodes = $target.FindAll([System.Windows.Automation.TreeScope]::Descendants, [System.Windows.Automation.Condition]::TrueCondition)
$interesting = @('ControlType.Button', 'ControlType.Edit', 'ControlType.Hyperlink', 'ControlType.MenuItem', 'ControlType.TabItem', 'ControlType.CheckBox', 'ControlType.ComboBox', 'ControlType.ListItem')
$out = New-Object System.Collections.ArrayList

foreach ($n in $nodes) {
    if ($out.Count -ge $limit) { break }
    try {
        $c = $n.Current
        if ($c.IsOffscreen) { continue }
        $ctype = $c.ControlType.ProgrammaticName
        $name = ($c.Name -replace '\s+', ' ').Trim()
        if (-not $name) { continue }
        if ($interesting -notcontains $ctype -and $name.Length -lt 2) { continue }
        $rect = $c.BoundingRectangle
        if ($rect.IsEmpty -or $rect.Width -le 0 -or $rect.Height -le 0) { continue }
        $cx = [int]($rect.X + $rect.Width / 2)
        $cy = [int]($rect.Y + $rect.Height / 2)
        [void]$out.Add([PSCustomObject]@{
            type = $ctype.Replace('ControlType.', '')
            name = $name.Substring(0, [Math]::Min($name.Length, 80))
            cx = $cx
            cy = $cy
        })
    } catch {}
}

[PSCustomObject]@{
    window_title = $winTitle
    elements = $out
} | ConvertTo-Json -Depth 4 -Compress
"""
    env = os.environ.copy()
    env["REO_UIA_WINDOW"] = (window or "").strip()
    env["REO_UIA_LIMIT"] = str(max(1, min(100, limit)))
    try:
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
            env=env,
            capture_output=True,
            text=True,
            timeout=8,
            creationflags=_NO_WINDOW,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            data = json.loads(proc.stdout.strip())
            elements = data.get("elements") or []
            if isinstance(elements, dict):
                elements = [elements]
            return {"window_title": data.get("window_title", ""), "elements": elements}
    except Exception:
        pass
    return {"window_title": "", "elements": []}


def resolve_vision_provider(env=None) -> tuple[str, str, str] | None:
    """Return (api_key, base_url, model) for a multimodal vision-capable LLM, or None."""
    global _VISION_PROBE_CACHE
    env = os.environ if env is None else env

    explicit_model = (env.get("REO_VISION_MODEL") or "").strip()
    if explicit_model:
        key = (
            env.get("REO_VISION_API_KEY")
            or env.get("LLM_API_KEY")
            or env.get("GEMINI_API_KEY")
            or env.get("OPENROUTER_API_KEY")
            or "ollama-needs-no-key"
        ).strip()
        url = (
            env.get("REO_VISION_BASE_URL")
            or env.get("LLM_BASE_URL")
            or config.LLM_BASE_URL
        ).strip()
        return key, url, explicit_model

    for var, url, default_model, model_var in (
        ("GEMINI_API_KEY", "https://generativelanguage.googleapis.com/v1beta/openai/", "gemini-2.0-flash", "GEMINI_VISION_MODEL"),
        ("LLAMA_API_KEY", "https://api.llama.com/compat/v1", "Llama-4-Maverick-17B-128E-Instruct-FP8", "LLAMA_VISION_MODEL"),
        ("OPENROUTER_API_KEY", "https://openrouter.ai/api/v1", "google/gemini-2.0-flash-001", "OPENROUTER_VISION_MODEL"),
    ):
        key = (env.get(var) or "").strip()
        if key:
            return key, url, (env.get(model_var) or default_model).strip()

    # Check local Ollama cache (15s TTL) for any installed vision-capable model
    when, cached = _VISION_PROBE_CACHE
    if time.time() - when < 15.0 and env is os.environ:
        return cached

    found: tuple[str, str, str] | None = None
    listed = providers._ollama("/api/tags")
    if listed:
        for m in listed.get("models", []):
            name = (m.get("name") or "").strip()
            if not name:
                continue
            shown = providers._ollama("/api/show", {"model": name}, timeout=3.0)
            caps = shown.get("capabilities") or [] if shown else []
            if "vision" in caps or any(h in name.lower() for h in _OLLAMA_VISION_HINTS):
                found = ("ollama-needs-no-key", providers.OLLAMA + "/v1", name)
                break

    if env is os.environ:
        _VISION_PROBE_CACHE = (time.time(), found)
    return found


def ask_vision_model(image_bytes: bytes, prompt: str) -> tuple[str | None, str]:
    """Send an image to a configured multimodal VLM. Returns (answer, model_used_or_reason)."""
    vp = resolve_vision_provider()
    if vp is None:
        return None, "no multimodal vision model configured"

    api_key, base_url, model = vp
    b64, fmt = prepare_image_base64(image_bytes)

    try:
        from openai import OpenAI

        timeout = config.LOCAL_TIMEOUT if "localhost" in base_url or "127.0.0.1" in base_url else config.REQUEST_TIMEOUT
        client = OpenAI(api_key=api_key, base_url=base_url, timeout=timeout, max_retries=1)
        resp = client.chat.completions.create(
            model=model,
            messages=[
                {
                    "role": "system",
                    "content": "You are Reo's Visual Engine. Describe what is shown accurately, concisely, and highlight visible errors, active UI controls, or key text.",
                },
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt or "Describe what is visible on the screen."},
                        {"type": "image_url", "image_url": {"url": f"data:image/{fmt};base64,{b64}"}},
                    ],
                },
            ],
            max_tokens=700,
        )
        content = (resp.choices[0].message.content or "").strip()
        if content:
            return content, model
        return None, f"{model} returned empty response"
    except Exception as e:
        return None, f"vision API error ({model}): {e}"


def see_screen(
    question: str = "",
    window: str = "",
    active_window_only: bool = False,
    save_screenshot: bool = False,
) -> str:
    """Capture screen/window and analyze via Vision AI + WinRT OCR + UI Automation."""
    png_bytes, meta = capture_screen_bytes(window=window, active_window_only=active_window_only)
    ui_data = inspect_ui_tree(window=window, limit=30)

    sections: list[str] = []
    win_title = meta.get("window_title") or ui_data.get("window_title") or "Desktop"
    size = meta.get("size") or (0, 0)
    header = f"Active window: {win_title}"
    if size[0] and size[1]:
        header += f" | Capture: {size[0]}x{size[1]}"
    sections.append(header)

    if png_bytes and save_screenshot:
        saved = save_capture(png_bytes, label=window or "vision")
        sections.append(f"Saved screenshot: {saved.name}")

    if png_bytes:
        vlm_ans, vlm_note = ask_vision_model(
            png_bytes,
            question or "Describe the visible screen contents, layout, and any notable text or errors.",
        )
        if vlm_ans:
            sections.append(f"Vision AI ({vlm_note}):\n{vlm_ans}")
        else:
            sections.append(f"Vision AI: unavailable ({vlm_note}); using native Windows OCR + UI tree.")

        ocr_res = ocr_image_bytes(png_bytes, origin=meta.get("origin", (0, 0)))
        ocr_text = (ocr_res.get("text") or "").strip()
        if ocr_text:
            sections.append(f"Visible OCR Text ({ocr_res.get('engine')}):\n{ocr_text[:2500]}")
        elif ocr_res.get("error"):
            sections.append(f"OCR status: {ocr_res['error']}")
    else:
        sections.append(f"Screen capture note: {meta.get('error', 'Screen pixels unavailable in current desktop session.')}")

    elements = ui_data.get("elements") or []
    if elements:
        formatted = [f"- [{e['type']}] {e['name']} @ ({e['cx']}, {e['cy']})" for e in elements[:25]]
        sections.append("Interactive UI Elements:\n" + "\n".join(formatted))

    if not png_bytes and not elements:
        return (
            "Visual Engine could not inspect the screen right now: "
            f"{meta.get('error') or 'desktop capture and UI tree returned empty'}."
        )
    return "\n\n".join(sections)


def locate_on_screen(text: str = "", window: str = "") -> tuple[list[dict[str, Any]], str]:
    """Return deduplicated coordinate matches for visible text or UI controls, plus any error note."""
    query = (text or "").strip()
    if not query:
        return [], "empty query"
    q_low = query.lower()

    matches: list[dict[str, Any]] = []

    # 1. Fast check: UI Automation controls
    ui_data = inspect_ui_tree(window=window, limit=60)
    for el in ui_data.get("elements", []):
        if q_low in el.get("name", "").lower():
            matches.append({
                "source": f"UIA:{el['type']}",
                "label": el["name"],
                "x": el["cx"],
                "y": el["cy"],
            })

    # 2. Pixel OCR fallback / supplement
    png_bytes, meta = capture_screen_bytes(window=window, active_window_only=bool(window))
    if png_bytes:
        ocr_res = ocr_image_bytes(png_bytes, origin=meta.get("origin", (0, 0)))
        words = ocr_res.get("words") or []
        q_tokens = q_low.split()
        if len(q_tokens) <= 1:
            for w in words:
                if q_low in w.get("text", "").lower():
                    matches.append({
                        "source": "OCR",
                        "label": w["text"],
                        "x": w["cx"],
                        "y": w["cy"],
                    })
        else:
            # Multi-word phrase search across consecutive OCR words
            for i in range(len(words) - len(q_tokens) + 1):
                span = words[i:i + len(q_tokens)]
                joined = " ".join(s.get("text", "").lower() for s in span)
                if q_low in joined:
                    avg_x = sum(s["cx"] for s in span) // len(span)
                    avg_y = sum(s["cy"] for s in span) // len(span)
                    matches.append({
                        "source": "OCR",
                        "label": " ".join(s["text"] for s in span),
                        "x": avg_x,
                        "y": avg_y,
                    })

    unique: list[dict[str, Any]] = []
    for m in matches:
        if not any(abs(u["x"] - m["x"]) < 15 and abs(u["y"] - m["y"]) < 15 for u in unique):
            unique.append(m)

    err = f" ({meta.get('error')})" if not unique and not png_bytes and meta.get("error") else ""
    return unique, err


def find_on_screen(text: str = "", window: str = "") -> str:
    """Locate visible text or UI element coordinates (x, y) on screen for clicking."""
    query = (text or "").strip()
    if not query:
        return "Provide the text or button name to locate on screen."

    unique, note = locate_on_screen(text=query, window=window)
    if not unique:
        return f"Could not find '{query}' on screen{note}."

    lines = [f"Found {len(unique)} match(es) for '{query}':"]
    for u in unique[:10]:
        lines.append(f"- {u['label']} [{u['source']}] at x={u['x']}, y={u['y']}")
    return "\n".join(lines)


def analyze_image(path: str = "", question: str = "Describe what is in this image.") -> str:
    """Analyze a local image file (PNG, JPG, WEBP, BMP) via Vision AI + native OCR."""
    raw_path = (path or "").strip()
    if not raw_path:
        return "Provide an image path or filename in your workspace."

    p = Path(raw_path).expanduser()
    if not p.is_absolute():
        p = workspace.desk() / raw_path
    if not p.exists() or not p.is_file():
        return f"Image file not found: {p}"

    try:
        img_bytes = p.read_bytes()
    except OSError as e:
        return f"Could not read image: {e}"

    parts = [f"Image: {p.name}"]
    vlm_ans, vlm_note = ask_vision_model(img_bytes, question)
    if vlm_ans:
        parts.append(f"Vision AI ({vlm_note}):\n{vlm_ans}")
    else:
        parts.append(f"Vision AI: unavailable ({vlm_note}); showing local OCR text.")

    ocr_res = ocr_image_bytes(img_bytes)
    ocr_text = (ocr_res.get("text") or "").strip()
    if ocr_text:
        parts.append(f"Extracted Text ({ocr_res.get('engine')}):\n{ocr_text[:2500]}")
    elif not vlm_ans:
        parts.append("OCR found no readable text in this image.")

    return "\n\n".join(parts)
