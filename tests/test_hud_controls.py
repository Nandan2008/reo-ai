"""Tests for the HUD's mic button (voice.listen) and the theme setting."""

from __future__ import annotations

import asyncio
import json
import secrets
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from pydantic import TypeAdapter

from reo.core import gateway, protocol
from reo.core.store import Store


class FakeWs:
    def __init__(self) -> None:
        self.sent: list[dict] = []

    async def send_text(self, text: str) -> None:
        self.sent.append(json.loads(text))


class FakeWake:
    def __init__(self, state: str, capture: bool, opens: bool) -> None:
        self.state, self.capture_enabled, self.opens = state, capture, opens
        self.calls: list[str] = []

    def trigger_listen(self, source: str) -> bool:
        self.calls.append(source)
        return self.opens


class VoiceListenTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.hub = gateway.Hub(secrets.token_urlsafe(16), store=Store(Path(self._tmp.name) / "t.db"))

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _press(self, wake: FakeWake) -> list[dict]:
        self.hub.wake = wake
        ws = FakeWs()
        asyncio.run(self.hub.handle(ws, protocol.VoiceListen(type="voice.listen")))
        return ws.sent

    def test_parses_as_a_client_message(self) -> None:
        self.assertIn("voice.listen", protocol.CLIENT_TYPES)
        parsed = TypeAdapter(protocol.ClientMessage).validate_python({"type": "voice.listen"})
        self.assertIsInstance(parsed, protocol.VoiceListen)

    def test_opens_a_listening_window_silently(self) -> None:
        wake = FakeWake("listening", True, opens=True)
        self.assertEqual(self._press(wake), [])
        self.assertEqual(wake.calls, ["button"])

    def test_explains_when_the_mic_is_off(self) -> None:
        sent = self._press(FakeWake("off", False, opens=False))
        self.assertEqual(len(sent), 1)
        self.assertEqual(sent[0]["type"], "notice")
        self.assertIn("microphone is off", sent[0]["message"])

    def test_says_when_already_listening(self) -> None:
        sent = self._press(FakeWake("listening", True, opens=False))
        self.assertEqual(sent[0]["message"], "Reo is already listening.")


class ThemeSettingTests(unittest.TestCase):
    def test_accepts_new_and_legacy_themes(self) -> None:
        for theme in ("auto", "ember", "paper", "ion", "holographic", "sovereign"):
            self.assertEqual(gateway.validate_settings_patch({"theme": theme}), {"theme": theme})

    def test_rejects_unknown_theme(self) -> None:
        with self.assertRaises(ValueError):
            gateway.validate_settings_patch({"theme": "neon"})

    def test_default_follows_windows(self) -> None:
        from reo.core import config
        defaults = getattr(config, "DEFAULT_SETTINGS", None)
        if defaults is None:
            self.skipTest("no DEFAULT_SETTINGS in config")
        self.assertEqual(defaults["theme"], "auto")


if __name__ == "__main__":
    unittest.main()


class ListeningLengthTests(unittest.TestCase):
    """Reo should listen until the speaker stops, not cut them off after a fixed ten seconds."""

    def close(self, now, **kw):
        from reo.core.wake import should_close_capture
        args = dict(opened=0.0, until=10.0, speaking=False, quiet_since=0.0, heard=False, pause=2.5)
        args.update(kw)
        return should_close_capture(now, **args)

    def test_keeps_listening_past_the_window_while_talking(self) -> None:
        self.assertFalse(self.close(25.0, speaking=True, heard=True))

    def test_a_short_breath_between_sentences_does_not_end_it(self) -> None:
        self.assertFalse(self.close(14.0, quiet_since=13.0, heard=True))  # quiet for 1 s, past the 10 s window

    def test_acts_once_the_speaker_pauses(self) -> None:
        self.assertTrue(self.close(16.0, quiet_since=13.0, heard=True))

    def test_waits_for_words_still_being_transcribed(self) -> None:
        self.assertFalse(self.close(5.0, quiet_since=2.0))  # quiet, but nothing heard and still inside the wait

    def test_gives_up_when_nothing_is_said(self) -> None:
        self.assertTrue(self.close(10.5, quiet_since=0.5))

    def test_safety_limit(self) -> None:
        from reo.core.wake import MAX_LISTEN_S
        self.assertTrue(self.close(MAX_LISTEN_S, speaking=True, heard=True))

    def test_fixed_window_option_still_works(self) -> None:
        self.assertFalse(self.close(12.0, pause=0, speaking=True))  # mid-sentence: allowed to finish
        self.assertTrue(self.close(12.0, pause=0, speaking=False))


class CallSoonTests(unittest.TestCase):
    def test_plain_functions_and_failures_do_not_break_the_loop(self) -> None:
        ran = []

        async def ok() -> None:
            ran.append("coroutine")

        async def boom() -> None:
            raise RuntimeError("expected in test")

        async def main() -> None:
            with self.assertLogs("reo.core.gateway", level="ERROR"):
                gateway.Hub._start_soon(lambda: ran.append("plain"))
                gateway.Hub._start_soon(ok)
                gateway.Hub._start_soon(boom)
                await asyncio.sleep(0.05)

        asyncio.run(main())
        self.assertEqual(ran, ["plain", "coroutine"])


class HandsFreeTests(unittest.TestCase):
    """Hands-free: Reo gets on with it, but still asks before the few things that can really hurt."""

    def decide(self, tool, tier, *, tainted=False, sensitive=True):
        from reo.core import policy
        return policy.decide(tool, tier, "", tainted=tainted, session_grants=set(), autonomy="autopilot",
                             sensitive=sensitive).action

    def test_writes_files_and_builds_projects_without_asking(self) -> None:
        from reo.core.policy import Tier
        self.assertEqual(self.decide("file_write", Tier.T2), "allow")
        self.assertEqual(self.decide("project_create", Tier.T2), "allow")
        self.assertEqual(self.decide("shell_run", Tier.T2), "allow")

    def test_still_asks_before_anything_irreversible(self) -> None:
        from reo.core.policy import Tier
        self.assertEqual(self.decide("file_delete", Tier.T3), "ask")

    def test_still_asks_before_speaking_for_the_user(self) -> None:
        from reo.core.policy import Tier
        self.assertEqual(self.decide("email_send", Tier.T2), "ask")
        self.assertEqual(self.decide("telegram_send", Tier.T1), "ask")

    def test_asks_before_running_code_after_reading_a_page(self) -> None:
        from reo.core.policy import Tier
        self.assertEqual(self.decide("shell_run", Tier.T2, tainted=True), "ask")
        self.assertEqual(self.decide("file_write", Tier.T2, tainted=True), "allow")

    def test_setting_is_accepted(self) -> None:
        self.assertEqual(gateway.validate_settings_patch({"autonomy": "autopilot"}), {"autonomy": "autopilot"})
        with self.assertRaises(ValueError):
            gateway.validate_settings_patch({"autonomy": "yolo"})
