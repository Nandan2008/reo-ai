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


class PauseInANoisyRoomTests(unittest.TestCase):
    """A fan or a noisy room must not keep Reo waiting after the speaker has stopped."""

    def ended_at(self, noise: float) -> int | None:
        import numpy as np
        from reo.core.wake import SpeechSegmenter
        seg = SpeechSegmenter()
        seg.END_FRAMES, seg.MAX_FRAMES = 8, 120  # as when taking a request
        rng = np.random.default_rng(1)
        for i in range(130):
            level = 8 if i < 30 else (2500 if i < 68 else noise)  # quiet room, 3 s of talking, then the room
            x = (rng.standard_normal(1280) * level).astype(np.int16)
            if seg.feed(x, float(np.sqrt(np.mean(x.astype(np.float32) ** 2)))) is not None:
                return i - 30
        return None

    def test_the_utterance_ends_when_the_speaker_stops(self) -> None:
        for noise in (8, 60, 150, 250):
            end = self.ended_at(noise)
            self.assertIsNotNone(end, noise)
            assert end is not None
            self.assertLess(end, 38 + 12, f"noise {noise}: still 'talking' long after the speaker stopped")

    def test_a_finished_request_is_never_dropped_for_a_preview(self) -> None:
        import queue
        from reo.core.wake import WakeListener
        w = WakeListener(lambda *a: None)
        w._utterances = queue.Queue(maxsize=3)
        for _ in range(3):
            w._utterances.put_nowait(("early", None, 0.0))
        w._queue("partial", None, 0.0)  # skipped: the transcriber is busy
        w._queue("final", "the request", 1.0)
        kinds = [item[0] for item in list(w._utterances.queue)]
        self.assertEqual(kinds.count("final"), 1)
        self.assertNotIn("partial", kinds)
        self.assertEqual(w._utterances.unfinished_tasks, 3)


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


class SpeakingTests(unittest.TestCase):
    """Reo must actually be heard: answers to spoken requests always, typed ones with "Speak replies"."""

    def reply(self, *, spoken, speak_all, has_tools=False, cancelled=False, text="Hello there."):
        from types import SimpleNamespace
        from reo.core.gateway import Hub
        said = []
        fake = SimpleNamespace(_speak_reply=spoken, _speak_all=speak_all, _reply_text="", _say=said.append)
        for m in ({"type": "assistant.start"}, {"type": "assistant.delta", "text": text},
                  {"type": "assistant.done", "has_tools": has_tools, "cancelled": cancelled}):
            Hub._track_reply(fake, m)
        return said

    def test_a_spoken_request_is_answered_aloud(self):
        self.assertEqual(self.reply(spoken=True, speak_all=False), ["Hello there."])

    def test_a_typed_request_is_silent_by_default(self):
        self.assertEqual(self.reply(spoken=False, speak_all=False), [])

    def test_speak_replies_reads_typed_answers_aloud_in_reos_voice(self):
        self.assertEqual(self.reply(spoken=False, speak_all=True), ["Hello there."])

    def test_with_speak_replies_on_a_spoken_answer_is_said_once_not_twice(self):
        self.assertEqual(self.reply(spoken=True, speak_all=True), ["Hello there."])

    def test_a_turn_that_only_calls_tools_is_not_read_out(self):
        self.assertEqual(self.reply(spoken=True, speak_all=True, has_tools=True), [])

    def test_markdown_is_stripped_before_speaking(self):
        self.assertEqual(self.reply(spoken=True, speak_all=False, text="**Done** `now`"), ["Done now"])


class EdgeVoiceAudioTests(unittest.TestCase):
    """Edge TTS sends MP3; Windows can only play WAV from memory, and ffmpeg is usually not installed."""

    def make_mp3(self, seconds=0.5, rate=24000):
        import io
        import av
        import numpy as np
        buf = io.BytesIO()
        with av.open(buf, "w", format="mp3") as out:
            stream = out.add_stream("libmp3lame", rate=rate, layout="mono")
            t = np.arange(int(seconds * rate)) / rate
            samples = (np.sin(2 * np.pi * 440 * t) * 0.3).astype("float32").reshape(1, -1)
            frame = av.AudioFrame.from_ndarray(samples, format="fltp", layout="mono")
            frame.sample_rate = rate
            for packet in stream.encode(frame):
                out.mux(packet)
            for packet in stream.encode(None):
                out.mux(packet)
        return buf.getvalue()

    def test_mp3_becomes_a_playable_wav_without_ffmpeg(self):
        import io
        import wave
        from reo.core import speech
        wav = speech.mp3_to_wav(self.make_mp3(0.5))
        self.assertEqual(wav[:4], b"RIFF")
        with wave.open(io.BytesIO(wav)) as w:
            self.assertEqual((w.getnchannels(), w.getsampwidth(), w.getframerate()), (1, 2, 24000))
            self.assertAlmostEqual(w.getnframes() / 24000, 0.5, delta=0.1)

    def test_empty_audio_is_an_error_so_the_fallback_voice_speaks(self):
        from reo.core import speech
        with self.assertRaises(Exception):
            speech.mp3_to_wav(b"")


class WifiToolTests(unittest.TestCase):
    def test_switching_wifi_runs_netsh_instead_of_crashing(self):
        from unittest import mock
        from reo.core.tools import settings_tools as st
        done = mock.Mock(returncode=0, stdout="", stderr="")
        with mock.patch.object(st.host, "IS_MAC", False), mock.patch.object(st.host, "IS_WINDOWS", True), \
                mock.patch.object(st.subprocess, "run", return_value=done) as run:
            self.assertEqual(st._wifi(st.WifiArgs(enable=True)), {"wifi": "enabled"})
        self.assertIn("admin=enabled", run.call_args[0][0])


class SpeechChunkTests(unittest.TestCase):
    def test_the_first_sentence_is_spoken_on_its_own_so_talking_starts_sooner(self):
        from reo.core.speech import speech_chunks
        chunks = speech_chunks("Done. I built the site with a hero, pricing and a contact form. Want me to open it?")
        self.assertEqual(chunks[0], "Done.")
        self.assertEqual(" ".join(chunks), "Done. I built the site with a hero, pricing and a contact form. Want me to open it?")

    def test_a_long_reply_is_a_few_chunks_not_one_per_sentence(self):
        from reo.core.speech import speech_chunks
        self.assertLessEqual(len(speech_chunks(" ".join(["This is one sentence."] * 30))), 4)
