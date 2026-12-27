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

    def test_a_spent_quota_does_not_trigger_a_retest(self) -> None:
        now = time.time()
        spent = [{"model": "a", "ok": True, "error": ""}, {"model": "b", "ok": False, "error": "rate_limit"}]
        self.assertFalse(selector.needs_retest(spent, now - 2 * selector.RETEST_TRANSIENT_S, now))


class BusyServerRetryTests(unittest.TestCase):
    def test_one_server_error_is_retried(self) -> None:
        answers = iter([Bench("m", False, False, 100, "server"), Bench("m", True, True, 900), Bench("m", True, True, 1100)])

        async def fake_probe(provider, model):
            return next(answers)

        with mock.patch.object(selector, "probe", fake_probe), mock.patch.object(selector, "RETRY_DELAY_S", 0):
            [result] = asyncio.run(selector.benchmark(object(), ["models/gemini-3.5-flash"]))
        self.assertTrue(result.tool_ok)
        self.assertEqual(result.latency_ms, 900)
        self.assertEqual(next(answers).latency_ms, 1100)  # no second sample was spent

    def test_a_working_model_costs_one_request(self) -> None:
        calls = []

        async def fake_probe(provider, model):
            calls.append(model)
            return Bench(model, True, True, 500)

        with mock.patch.object(selector, "probe", fake_probe):
            asyncio.run(selector.benchmark(object(), ["models/gemini-3.5-flash"]))
        self.assertEqual(len(calls), 1)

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


class PreferredLocalBrainTests(unittest.TestCase):
    """With no local model chosen in Settings, Reo should fall back on its own trained brain."""

    def setUp(self):
        import os
        self.saved = os.environ.pop("REO_OLLAMA_MODEL", None)

    def tearDown(self):
        import os
        os.environ.pop("REO_OLLAMA_MODEL", None)
        if self.saved is not None:
            os.environ["REO_OLLAMA_MODEL"] = self.saved

    def pick(self, models):
        from reo.core.providers.router import preferred_local
        return preferred_local(models)

    def test_reo_brain_wins_over_a_bigger_general_model(self):
        self.assertEqual(self.pick(["qwen2.5:7b", "reo-brain:latest"]), "reo-brain:latest")

    def test_the_brain_setup_downloads_is_recognised(self):
        self.assertEqual(self.pick(["llama3:latest", "nandan2008/reo-brain:3b"]), "nandan2008/reo-brain:3b")

    def test_env_choice_wins(self):
        import os
        os.environ["REO_OLLAMA_MODEL"] = "qwen2.5:7b"
        self.assertEqual(self.pick(["qwen2.5:7b", "reo-brain:latest"]), "qwen2.5:7b")

    def test_a_single_model_is_used(self):
        self.assertEqual(self.pick(["llama3:latest"]), "llama3:latest")

    def test_several_unknown_models_still_need_a_choice(self):
        self.assertIsNone(self.pick(["qwen2.5:7b", "llama3:latest"]))


class RouterStreamFailureTests(unittest.TestCase):
    """Runs must not hang on a stalled stream or end on an empty answer, and spent quotas stay benched."""

    def make_router(self, behaviours):
        import asyncio
        from types import SimpleNamespace
        from reo.core.providers import router as R
        from reo.core.providers.base import ProviderError

        class Fake:
            def __init__(self, how):
                self.how = how

            async def stream(self, model, system, messages, tools):
                kind = self.how
                if kind == "quota":
                    raise ProviderError("Gemini quota used up for now.", retryable=True, kind="rate_limit")
                if kind == "empty":
                    yield R.Completion(text="", tool_calls=[])
                    return
                if kind == "stall":
                    yield R.TextDelta("Working on it")
                    await asyncio.sleep(10)
                    return
                yield R.Completion(text=f"answer from {model}", tool_calls=[])

        rt = R.Router.__new__(R.Router)
        rt._model_cooldowns, rt._status = {}, {}
        rt._get_settings = lambda: {"privacy_mode": "cloud"}
        routes = [R.Route("p", name) for name in behaviours]
        rt.candidates = lambda role="smart": list(routes)
        rt.spec = lambda pid: SimpleNamespace(local=False, label="Test provider")

        async def run(role="smart"):
            order = iter([Fake(how) for how in behaviours.values()])  # routes are walked in this order
            rt._client = lambda spec: next(order)
            return [item async for item in R.Router.stream(rt, "", [], [], role)]
        return rt, run

    def test_an_empty_answer_moves_on_to_the_next_model(self):
        import asyncio
        from reo.core.providers.base import Completion
        rt, run = self.make_router({"blank": "empty", "good": "ok"})
        out = asyncio.run(run())
        self.assertEqual([o.text for o in out if isinstance(o, Completion)], ["answer from good"])

    def test_a_spent_quota_is_benched_for_an_hour_not_a_minute(self):
        import asyncio, time
        from reo.core.providers import router as R
        rt, run = self.make_router({"spent": "quota", "good": "ok"})
        asyncio.run(run())
        left = rt._model_cooldowns[("p", "spent")] - time.monotonic()
        self.assertGreater(left, R._MODEL_COOLDOWN_S * 10)

    def test_a_stream_that_stalls_partway_ends_with_an_error_instead_of_hanging(self):
        import asyncio
        from unittest import mock
        from reo.core.providers import router as R
        from reo.core.providers.base import ProviderError
        rt, run = self.make_router({"stuck": "stall"})
        with mock.patch.object(R, "STREAM_IDLE_TIMEOUT_S", 0.2):
            with self.assertRaises(ProviderError) as caught:
                asyncio.run(asyncio.wait_for(run(), timeout=5))
        self.assertIn("stopped responding", str(caught.exception))


class ShortlistSeatsTests(unittest.TestCase):
    """The lite models were the only Gemini ones still answering and were never tested."""

    MODELS = [f"models/gemini-{v}-pro" for v in ("2.5", "3.1", "3.2", "3.3")] + \
        [f"models/gemini-4-{n}" for n in ("argon", "carbon", "neon", "helium", "hydrogen")] + \
        [f"models/gemini-{v}-flash" for v in ("2.5", "3.5", "3.6", "3.7", "3.8")] + \
        ["models/gemini-3.5-flash-lite", "models/gemini-3.1-flash-lite", "models/gemini-2.5-flash-lite",
         "models/gemini-4-live", "models/gemini-3.8-live", "models/gemini-3.1-pro-preview-customtools"]

    def test_small_models_always_get_tested(self):
        picked = selector.shortlist(self.MODELS)
        self.assertLessEqual(len(picked), selector.MAX_CANDIDATES)
        self.assertIn("models/gemini-3.5-flash-lite", picked)
        self.assertIn("models/gemini-3.1-flash-lite", picked)

    def test_live_voice_models_are_not_chat_models(self):
        picked = selector.shortlist(self.MODELS)
        self.assertFalse([m for m in picked if "live" in m or "customtools" in m])
        self.assertTrue(selector.is_chat_candidate("models/gemini-3.5-flash"))
