"""Tests for Reo's Visual Engine (OCR, screen/image analysis, coordinate lookup, and REO vision wiring)."""

import io
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from PIL import Image, ImageDraw, ImageFont

from reo import config, tools, vision_engine
from reo.core import vision as reo_vision


def _make_text_png(text: str, size: tuple[int, int] = (760, 160)) -> bytes:
    img = Image.new("RGB", size, color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    font = ImageFont.load_default(size=34)
    draw.text((24, 48), text, fill=(0, 0, 0), font=font)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


class VisionEngineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="reo-vis-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        ws = mock.patch.object(config, "WORKSPACE", str(self.tmp))
        ws.start()
        self.addCleanup(ws.stop)

    @unittest.skipUnless(os.name == "nt", "Windows native WinRT OCR test")
    def test_winrt_ocr_reads_text_and_coordinates(self):
        png = _make_text_png("SUBMIT ORDER 2026")
        res = vision_engine.ocr_image_bytes(png, origin=(100, 50))
        self.assertEqual(res["engine"], "winrt")
        self.assertIn("SUBMIT", res["text"].upper())
        self.assertIn("ORDER", res["text"].upper())
        self.assertTrue(res["words"])
        first = res["words"][0]
        self.assertGreaterEqual(first["cx"], 100)
        self.assertGreaterEqual(first["cy"], 50)

    def test_analyze_image_uses_ocr_fallback_and_vlm_when_available(self):
        png = _make_text_png("ERROR CODE 503")
        img_path = self.tmp / "error.png"
        img_path.write_bytes(png)

        with mock.patch.object(vision_engine, "ask_vision_model", return_value=(None, "no multimodal vision model configured")):
            out = tools.run_tool("analyze_image", {"path": "error.png", "question": "What error is shown?"})
        self.assertIn("Image: error.png", out)
        if os.name == "nt":
            self.assertIn("503", out)

        with mock.patch.object(vision_engine, "ask_vision_model", return_value=("A white banner showing HTTP 503.", "gemini-2.0-flash")):
            out2 = tools.run_tool("analyze_image", {"path": str(img_path), "question": "Read this"})
        self.assertIn("Vision AI (gemini-2.0-flash):", out2)
        self.assertIn("HTTP 503", out2)

    def test_see_screen_fuses_vlm_ocr_and_ui_tree(self):
        png = _make_text_png("LAUNCH DASHBOARD")
        fake_ui = {
            "window_title": "Reo HUD",
            "elements": [{"type": "Button", "name": "Deploy Build", "cx": 420, "cy": 180}],
        }
        with mock.patch.object(vision_engine, "capture_screen_bytes", return_value=(png, {"window_title": "Reo HUD", "origin": (0, 0), "size": (760, 160), "error": ""})), \
             mock.patch.object(vision_engine, "inspect_ui_tree", return_value=fake_ui), \
             mock.patch.object(vision_engine, "ask_vision_model", return_value=("Dashboard with a Deploy button.", "test-vlm")):
            report = tools.run_tool("see_screen", {"question": "What can I click?", "save_screenshot": True})

        self.assertIn("Active window: Reo HUD | Capture: 760x160", report)
        self.assertIn("Saved screenshot: screenshot_", report)
        self.assertIn("Vision AI (test-vlm):", report)
        self.assertIn("[Button] Deploy Build @ (420, 180)", report)
        if os.name == "nt":
            self.assertIn("LAUNCH", report.upper())

    def test_find_on_screen_locates_uia_and_ocr_coordinates(self):
        png = _make_text_png("BUY NOW")
        fake_ui = {
            "window_title": "Browser",
            "elements": [{"type": "Button", "name": "Checkout Cart", "cx": 900, "cy": 60}],
        }
        with mock.patch.object(vision_engine, "inspect_ui_tree", return_value=fake_ui), \
             mock.patch.object(vision_engine, "capture_screen_bytes", return_value=(png, {"window_title": "Browser", "origin": (10, 20), "size": (760, 160), "error": ""})):
            hit_ui = tools.run_tool("find_on_screen", {"text": "Checkout Cart"})
            self.assertIn("x=900, y=60", hit_ui)

            if os.name == "nt":
                hit_ocr = tools.run_tool("find_on_screen", {"text": "BUY NOW"})
                self.assertIn("OCR", hit_ocr)
                self.assertIn("x=", hit_ocr)

    def test_resolve_vision_provider_priority(self):
        env_gemini = {"GEMINI_API_KEY": "gem-test"}
        vp = vision_engine.resolve_vision_provider(env_gemini)
        self.assertIsNotNone(vp)
        self.assertEqual(vp[0], "gem-test")
        self.assertIn("gemini", vp[2])

        env_explicit = {"REO_VISION_MODEL": "custom-vlm", "LLM_API_KEY": "k1", "LLM_BASE_URL": "https://example.test/v1"}
        vp2 = vision_engine.resolve_vision_provider(env_explicit)
        self.assertEqual(vp2, ("k1", "https://example.test/v1", "custom-vlm"))

    def test_reo_vision_module_wired_to_visual_engine(self):
        png = _make_text_png("REO CORE 2026")
        if os.name == "nt":
            ocr_text = reo_vision.ocr_local(png)
            self.assertIn("REO", ocr_text.upper())
        with mock.patch.object(vision_engine, "ask_vision_model", return_value=("Clean text banner", "mock-vlm")):
            desc = reo_vision.describe_screen(png)
        self.assertEqual(desc, "Clean text banner")

    def test_take_screenshot_creates_workspace_dir_and_saves_file(self):
        nested = self.tmp / "nested_desk"
        png = _make_text_png("SHOT")
        with mock.patch.object(config, "WORKSPACE", str(nested)), \
             mock.patch.object(vision_engine, "capture_screen_bytes", return_value=(png, {"size": (760, 160), "error": ""})):
            res = tools.run_tool("take_screenshot", {"label": "unit"})
        self.assertIn("Captured screenshot (unit)", res)
        self.assertTrue(list(nested.glob("screenshot_*_unit.png")))


if __name__ == "__main__":
    unittest.main()
