"""The mini bar: where its windows go, what they may open, and the Send button."""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from reo.core import minibar, protocol
from reo.core.gateway import validate_settings_patch


class FakeWindow:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def show(self) -> None:
        self.calls.append(("show",))

    def hide(self) -> None:
        self.calls.append(("hide",))

    def move(self, x: int, y: int) -> None:
        self.calls.append(("move", x, y))

    def resize(self, w: int, h: int) -> None:
        self.calls.append(("resize", w, h))


def api(kind: str = "bar", enabled: bool = True) -> tuple[minibar.MiniApi, FakeWindow]:
    win = FakeWindow()
    a = minibar.MiniApi(kind, {kind: win}, "Reo", lambda: None, lambda: enabled)
    a._box = (100, 900, *minibar.SIZES[kind])
    return a, win


class PlacementTests(unittest.TestCase):
    def test_the_bar_sits_centred_just_above_the_taskbar(self):
        x, y, w, h = minibar.geometry("bar", (0, 0, 1707, 1019))
        self.assertEqual(x, (1707 - w) // 2)
        self.assertEqual(y + h, 1019 - minibar.MARGIN)

    def test_the_card_sits_top_right(self):
        x, y, w, _ = minibar.geometry("toast", (0, 0, 1707, 1019))
        self.assertEqual(x + w, 1707 - minibar.MARGIN)
        self.assertEqual(y, minibar.MARGIN)

    def test_a_scaled_display_is_converted_to_the_windows_units(self):
        x, y, w, h = minibar.geometry("bar", (0, 0, 2560, 1528), scale=1.5)
        self.assertEqual(y + h, round(1528 / 1.5) - minibar.MARGIN)


class ShowTests(unittest.TestCase):
    def test_it_stays_hidden_while_reos_window_is_in_front(self):
        a, win = api()
        with mock.patch.object(minibar, "in_front", return_value=True):
            self.assertFalse(a.show())
        self.assertNotIn(("show",), win.calls)

    def test_it_stays_hidden_when_the_setting_is_off(self):
        a, win = api(enabled=False)
        with mock.patch.object(minibar, "in_front", return_value=False):
            self.assertFalse(a.show())
        self.assertNotIn(("show",), win.calls)

    def test_it_moves_into_place_then_shows_once(self):
        a, win = api()
        with mock.patch.object(minibar, "in_front", return_value=False), \
                mock.patch.object(minibar, "give_back_focus") as back, \
                mock.patch.object(minibar, "_foreground", return_value=42):
            self.assertTrue(a.show())
            self.assertTrue(a.show())
        self.assertEqual([c for c in win.calls if c[0] == "show"], [("show",)])
        self.assertEqual(win.calls[0], ("move", 100, 900))
        back.assert_called_once_with(42)  # the keyboard goes back to the app the user was in

    def test_not_away_when_the_setting_is_off(self):
        a, _ = api(enabled=False)
        with mock.patch.object(minibar, "away", return_value=True):
            self.assertEqual(a.status(), {"away": False})

    def test_the_bar_keeps_its_size_and_the_card_fits_its_text(self):
        bar, bwin = api("bar")
        bar.fit(660, 30, 660)
        self.assertEqual(bwin.calls, [])
        card, cwin = api("toast")
        card.fit(400, 150, 400)
        self.assertIn(("resize", 400, 150), cwin.calls)


class FolderTests(unittest.TestCase):
    def test_only_folders_inside_reo_sites_open(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "Reo Sites"
            site = root / "enzo-ferrari"
            site.mkdir(parents=True)
            (site / "index.html").write_text("<html></html>")
            a, _ = api("toast")
            with mock.patch.object(minibar, "_sites_dir", return_value=root.resolve()), \
                    mock.patch("os.startfile", create=True) as start:
                self.assertTrue(a.show_folder(str(site / "index.html")))
                self.assertFalse(a.show_folder(tmp))
                self.assertFalse(a.show_folder(str(root / ".." / ".." )))
                self.assertFalse(a.show_folder("C:\\Windows\\System32\\cmd.exe"))
            self.assertEqual(start.call_count, 1)


class OpenSiteTests(unittest.TestCase):
    def test_opens_only_pages_inside_reo_sites(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "Reo Sites"
            site = root / "taj-mahal"
            site.mkdir(parents=True)
            page = site / "index.html"
            page.write_text("<html></html>")
            (site / "run.bat").write_text("echo hi")
            with mock.patch.object(minibar, "_sites_dir", return_value=root.resolve()), \
                    mock.patch("os.startfile", create=True) as start, mock.patch.object(minibar.sys, "platform", "win32"):
                self.assertTrue(minibar.open_site(str(page)))
                self.assertTrue(minibar.open_site(str(page), reveal=True))
                self.assertFalse(minibar.open_site(str(site / "run.bat")))  # never a program, even in Reo Sites
                self.assertFalse(minibar.open_site(str(Path(tmp) / "elsewhere.html")))
            self.assertEqual([c.args[0] for c in start.call_args_list], [str(page.resolve()), str(site.resolve())])

    def test_the_card_message_is_accepted(self):
        m = protocol.client_adapter.validate_python({"type": "site.open", "path": "C:/x/index.html", "reveal": True})
        self.assertIsInstance(m, protocol.SiteOpen)


class SendNowTests(unittest.TestCase):
    def test_the_send_button_message_is_accepted(self):
        m = protocol.client_adapter.validate_python({"type": "voice.stop"})
        self.assertIsInstance(m, protocol.VoiceStop)

    def test_send_finishes_only_a_request_being_heard(self):
        from reo.core.wake import WakeListener
        w = WakeListener(lambda *a: None)
        self.assertFalse(w.finish_now())  # not listening: nothing to send
        w._capture_until = 1e12
        self.assertTrue(w.finish_now())
        self.assertTrue(w._send_now)
        w._open_capture(0.0)
        self.assertFalse(w._send_now)  # a new request starts fresh

    def test_the_setting_is_a_switch(self):
        self.assertEqual(validate_settings_patch({"voice": {"mini_bar": False}}), {"voice": {"mini_bar": False}})
        with self.assertRaises(ValueError):
            validate_settings_patch({"voice": {"mini_bar": "yes"}})


if __name__ == "__main__":
    unittest.main()


class PreviewRouteTests(unittest.TestCase):
    def setUp(self) -> None:
        import secrets
        from fastapi.testclient import TestClient
        from reo.core import gateway
        from reo.core.store import Store
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name) / "Reo Sites"
        (self.root / "taj-mahal").mkdir(parents=True)
        (self.root / "taj-mahal" / ".reo-preview.jpg").write_bytes(b"\xff\xd8jpeg")
        self.hub = gateway.Hub(secrets.token_urlsafe(16), store=Store(Path(self._tmp.name) / "t.db"))
        self.client = TestClient(gateway.create_app(self.hub, 47821))
        self.patch = mock.patch("reo.core.tools.site_builder.sites_folder", return_value=self.root)
        self.patch.start()

    def tearDown(self) -> None:
        self.patch.stop()
        self.hub.store.close()
        self._tmp.cleanup()

    def get(self, name: str, token: str | None = None):
        headers = {"host": "127.0.0.1:47821"}
        if token is not None:
            headers["authorization"] = f"Bearer {token}"
        return self.client.get(f"/api/site-preview/{name}", headers=headers)

    def test_the_picture_needs_the_token(self):
        self.assertEqual(self.get("taj-mahal").status_code, 403)
        ok = self.get("taj-mahal", self.hub.token)
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok.content, b"\xff\xd8jpeg")

    def test_only_a_plain_folder_name(self):
        self.assertEqual(self.get("..%2F..%2Fsecret", self.hub.token).status_code, 404)
        self.assertEqual(self.get("nothing-here", self.hub.token).status_code, 404)
