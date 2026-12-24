"""Model test behaviour: only chat models are probed, and a busy moment is not held against a model all day."""

from __future__ import annotations

import asyncio
import time
import unittest
from unittest import mock

from reo.core.providers import selector
from reo.core.providers.selector import Bench


class ShortlistTests(unittest.TestCase):
    def test_skips_googles_non_chat_models(self) -> None:
        for model in ("models/deep-research-max-preview-04-2026", "models/lyria-4", "models/nano-banana-pro-preview",
                      "models/genie-4", "models/antigravity-preview-09-2026", "models/veo-4"):
            self.assertFalse(selector.is_chat_candidate(model), model)

    def test_keeps_chat_models(self) -> None:
        for model in ("models/gemini-3.5-flash", "models/gemini-3.1-pro-preview", "models/gemini-flash-latest"):
            self.assertTrue(selector.is_chat_candidate(model), model)


class RetestTests(unittest.TestCase):
    def test_clean_results_last_a_day(self) -> None:
        now = time.time()
        ok = [{"model": "a", "ok": True, "error": ""}, {"model": "b", "ok": False, "error": "bad_request"}]
        self.assertFalse(selector.needs_retest(ok, now - 3600, now))
        self.assertTrue(selector.needs_retest(ok, now - selector.BENCH_TTL_S, now))

    def test_passing_failures_are_retested_soon(self) -> None:
        now = time.time()
        busy = [{"model": "a", "ok": True, "error": ""}, {"model": "b", "ok": False, "error": "server"}]
        self.assertFalse(selector.needs_retest(busy, now - 60, now))  # not straight away
        self.assertTrue(selector.needs_retest(busy, now - selector.RETEST_TRANSIENT_S, now))


class BusyServerRetryTests(unittest.TestCase):
    def test_one_server_error_is_retried(self) -> None:
        answers = iter([Bench("m", False, False, 100, "server"), Bench("m", True, True, 900), Bench("m", True, True, 1100)])

        async def fake_probe(provider, model):
            return next(answers)

        with mock.patch.object(selector, "probe", fake_probe), mock.patch.object(selector, "RETRY_DELAY_S", 0):
            [result] = asyncio.run(selector.benchmark(object(), ["models/gemini-3.5-flash"]))
        self.assertTrue(result.tool_ok)
        self.assertEqual(result.latency_ms, 1000)

    def test_a_rejected_model_is_not_retried(self) -> None:
        calls = []

        async def fake_probe(provider, model):
            calls.append(model)
            return Bench(model, False, False, 100, "bad_request")

        with mock.patch.object(selector, "probe", fake_probe):
            asyncio.run(selector.benchmark(object(), ["models/gemini-3.5-flash"]))
        self.assertEqual(len(calls), 1)


if __name__ == "__main__":
    unittest.main()


class QualityOrderTests(unittest.TestCase):
    def test_gemini_is_not_read_as_mini(self) -> None:
        q = selector.quality
        self.assertGreater(q("models/gemini-3.1-pro-preview"), q("models/gemini-3.5-flash"))
        self.assertGreater(q("models/gemini-3.5-flash"), q("models/gemini-3.5-flash-lite"))
        self.assertGreater(q("models/gemini-3.5-flash"), q("models/gemma-4-26b-a4b-it"))

    def test_big_jobs_go_to_the_capable_model_even_if_it_tested_slow(self) -> None:
        results = [Bench("models/gemini-3.5-flash", True, True, 19000), Bench("models/gemini-3.5-flash-lite", True, True, 1200)]
        smart, fast = selector.choose(results)
        self.assertEqual(smart, "models/gemini-3.5-flash")
        self.assertEqual(fast, "models/gemini-3.5-flash-lite")


class UndoableOverwriteTests(unittest.TestCase):
    def test_replacing_a_file_is_reversible_and_site_scripts_are_ordinary(self) -> None:
        import tempfile
        from pathlib import Path
        from reo.core.policy import Tier
        from reo.core.tools import files
        with tempfile.TemporaryDirectory() as d:
            page = Path(d) / "index.html"
            page.write_text("old", encoding="utf-8")
            tier, why = files._classify_write(files.WriteArgs(path=str(page), content="new", overwrite=True))
            self.assertEqual(tier, Tier.T2)
            self.assertIn("Recycle Bin", why)
            tier, _ = files._classify_write(files.WriteArgs(path=str(Path(d) / "script.js"), content="x"))
            self.assertEqual(tier, Tier.T2)
            tier, _ = files._classify_write(files.WriteArgs(path=str(Path(d) / "run.bat"), content="x"))
            self.assertEqual(tier, Tier.T3)
