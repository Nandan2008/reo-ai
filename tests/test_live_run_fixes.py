"""Fixes found by running real requests through Reo: user folders, multi-part requests, padded refs, volume."""

import os
import sys
import unittest
from pathlib import Path

from reo.core import fast_path, tools
from reo.core.policy import canonical, known_folder


class InstantCommandTests(unittest.TestCase):
    def test_multi_part_requests_go_to_the_brain(self):
        for text in ("open notepad and write a short poem about rain", "open paint and the app zorbix",
                     "open the report in word", "open youtube in a new tab", "close chrome and open edge"):
            self.assertIsNone(fast_path.match(text), text)

    def test_plain_app_names_stay_instant(self):
        for text, name in (("open notepad", "notepad"), ("open google chrome", "google chrome"),
                           ("run notepad++", "notepad++"), ("open visual studio code", "visual studio code")):
            m = fast_path.match(text)
            self.assertEqual((m.tool, m.args), ("apps_open", {"name": name}), text)

    def test_user_folders_open_as_folders(self):
        for text in ("open my downloads folder", "open downloads", "open the documents folder"):
            m = fast_path.match(text)
            self.assertEqual(m.tool, "files_open", text)

    def test_volume_with_the(self):
        m = fast_path.match("set the volume to 30")
        self.assertEqual((m.tool, m.args), ("volume_set", {"percent": 30}))

    def test_stopwatch_is_not_an_app(self):
        self.assertEqual(fast_path.match("start stopwatch").tool, "stopwatch")


class RefTests(unittest.TestCase):
    def test_padded_refs_mean_the_plain_ref(self):
        self.assertEqual(tools.REGISTRY["browser_click"].validate({"ref": "b07"}).ref, "b7")
        if "ui_type" in tools.REGISTRY:
            self.assertEqual(tools.REGISTRY["ui_type"].validate({"text": "hi", "ref": "e001"}).ref, "e1")
            self.assertIsNone(tools.REGISTRY["ui_type"].validate({"text": "hi"}).ref)


@unittest.skipUnless(sys.platform == "win32", "Windows user folders")
class UserFolderTests(unittest.TestCase):
    def test_desktop_means_the_real_desktop(self):
        desktop = known_folder("desktop")
        self.assertIsNotNone(desktop)
        home = Path(os.path.expanduser("~"))
        self.assertEqual(canonical("~/Desktop/a.txt"), (desktop / "a.txt").resolve())
        self.assertEqual(canonical(str(home / "Desktop" / "a.txt")), (desktop / "a.txt").resolve())
        self.assertEqual(canonical("Desktop"), desktop.resolve())

    def test_other_paths_are_unchanged(self):
        self.assertEqual(canonical(r"D:\Desktop\x"), Path(r"D:\Desktop\x").resolve())
        self.assertEqual(canonical("~/reo-workspace"), Path(os.path.expanduser("~/reo-workspace")).resolve())


class BigTestFixes(unittest.TestCase):
    """From running 54 varied requests through Reo."""

    def test_websites_open_in_the_browser(self):
        for text, url in (("open github", "https://github.com"), ("open youtube", "https://www.youtube.com"),
                          ("go to gmail", "https://mail.google.com")):
            m = fast_path.match(text)
            self.assertEqual((m.tool, m.args), ("browser_open", {"url": url}), text)

    def test_volume_up_and_down_with_the(self):
        for text, change in (("turn the volume up", 10), ("turn up the volume", 10), ("louder", 10),
                             ("turn the volume down by 20", -20)):
            m = fast_path.match(text)
            self.assertEqual((m.tool, m.args), ("volume_set", {"change": change}), text)

    def test_loose_app_names_need_to_be_close(self):
        from reo.core.tools import desktop

        apps = [{"name": "Git GUI", "path": "x"}, {"name": "Calculator", "path": "y"}]
        old = desktop._load_apps
        desktop._load_apps = lambda: apps
        try:
            self.assertEqual(desktop._match_apps("github"), [])
            self.assertEqual([a["name"] for a in desktop._match_apps("calculatr")], ["Calculator"])
        finally:
            desktop._load_apps = old


    def test_image_data_is_not_read_by_the_brain(self):
        from reo.core.orchestrator import _without_blobs

        out = _without_blobs({"image_base64": "A" * 5000, "rows": [{"png": "QUJD" * 1000}],
                              "text": "hello world " * 300, "size_bytes": 3})
        self.assertIn("not shown", out["image_base64"])
        self.assertIn("not shown", out["rows"][0]["png"])
        self.assertTrue(out["text"].startswith("hello world"))
        self.assertEqual(out["size_bytes"], 3)

    def test_saved_history_is_cleaned(self):
        import json

        from reo.core.orchestrator import _clean_saved

        self.assertEqual(_clean_saved({"role": "assistant", "content": "V" * 300})["content"], "(no answer)")
        tool = _clean_saved({"role": "tool", "tool_call_id": "1",
                             "content": json.dumps({"image_base64": "A" * 9000, "format": "png"})})
        self.assertIn("not shown", json.loads(tool["content"])["image_base64"])
        self.assertEqual(_clean_saved({"role": "assistant", "content": "Wow!!!! ok"})["content"], "Wow!!!! ok")

if __name__ == "__main__":
    unittest.main()
