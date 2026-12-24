import subprocess
import tempfile
import unittest
from pathlib import Path

from reo import brain_setup, providers


def ollama_with(*names):
    """A fake local Ollama that has these models."""
    def ask(path, body=None, timeout=1.5):
        if path == "/api/tags":
            return {"models": [{"name": n} for n in names]}
        if path == "/api/show":
            return {"capabilities": ["completion", "tools"]}
        return None
    return ask


def no_ollama(path, body=None, timeout=1.5):
    return None


class PickTests(unittest.TestCase):
    def test_graphics_card_gets_the_3b_brain(self):
        self.assertEqual(brain_setup.pick(8188, "me/reo-brain"), "me/reo-brain:3b")

    def test_no_graphics_card_gets_the_light_brain(self):
        self.assertEqual(brain_setup.pick(0, "me/reo-brain"), "me/reo-brain:1.5b")

    def test_a_card_too_small_for_3b_gets_the_light_brain(self):
        self.assertEqual(brain_setup.pick(2048, "me/reo-brain"), "me/reo-brain:1.5b")


class GpuMemoryTests(unittest.TestCase):
    def fake(self, code=0, out="", raises=None):
        def run(*a, **k):
            if raises:
                raise raises
            return subprocess.CompletedProcess(a, code, out, "")
        return run

    def test_reads_the_biggest_card(self):
        self.assertEqual(brain_setup.gpu_memory_mb(self.fake(out="4096\n8188\n")), 8188)

    def test_no_nvidia_driver_means_no_card(self):
        self.assertEqual(brain_setup.gpu_memory_mb(self.fake(raises=FileNotFoundError())), 0)

    def test_driver_error_means_no_card(self):
        self.assertEqual(brain_setup.gpu_memory_mb(self.fake(code=9, out="NVIDIA-SMI has failed")), 0)


class SetupTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.env = Path(self.dir.name) / ".env"
        self.env.write_text("LLM_API_KEY=abc\nGEMINI_MODEL=x\n", encoding="utf-8")
        self.said = []
        self.fetched = []

    def tearDown(self):
        self.dir.cleanup()

    def run_setup(self, ask, vram=0, fetch_ok=True, check=False):
        def fetch(model, say=print):
            self.fetched.append(model)
            return fetch_ok
        return brain_setup.setup(check=check, env_file=self.env, ask=ask, vram=lambda: vram,
                                 fetch=fetch, say=self.said.append)

    def test_without_ollama_reo_stays_cloud_only(self):
        self.assertEqual(self.run_setup(no_ollama), "cloud")
        self.assertEqual(self.fetched, [])
        self.assertNotIn("REO_OLLAMA_MODEL", self.env.read_text(encoding="utf-8"))

    def test_with_a_graphics_card_downloads_3b_and_points_reo_at_it(self):
        self.assertEqual(self.run_setup(ollama_with("llama3:latest"), vram=8188), "ready")
        model = brain_setup.SOURCE + ":3b"
        self.assertEqual(self.fetched, [model])
        text = self.env.read_text(encoding="utf-8")
        self.assertIn(f"REO_OLLAMA_MODEL={model}", text)
        self.assertIn("LLM_API_KEY=abc", text)  # the key is left alone

    def test_without_a_graphics_card_downloads_the_light_brain(self):
        self.run_setup(ollama_with(), vram=0)
        self.assertEqual(self.fetched, [brain_setup.SOURCE + ":1.5b"])

    def test_an_existing_choice_is_kept(self):
        self.env.write_text("REO_OLLAMA_MODEL=reo-brain\n", encoding="utf-8")
        self.assertEqual(self.run_setup(ollama_with("reo-brain:latest"), vram=8188), "kept")
        self.assertEqual(self.fetched, [])
        self.assertEqual(self.env.read_text(encoding="utf-8"), "REO_OLLAMA_MODEL=reo-brain\n")

    def test_a_choice_that_is_not_installed_is_replaced(self):
        self.env.write_text("REO_OLLAMA_MODEL=qwen2.5:7b\n", encoding="utf-8")
        self.run_setup(ollama_with(), vram=0)
        text = self.env.read_text(encoding="utf-8")
        self.assertEqual(text.count("REO_OLLAMA_MODEL="), 1)
        self.assertIn(brain_setup.SOURCE + ":1.5b", text)

    def test_already_downloaded_is_not_downloaded_again(self):
        model = brain_setup.SOURCE + ":3b"
        self.assertEqual(self.run_setup(ollama_with(model), vram=8188), "ready")
        self.assertEqual(self.fetched, [])
        self.assertIn(model, self.env.read_text(encoding="utf-8"))

    def test_a_failed_download_leaves_env_alone(self):
        before = self.env.read_text(encoding="utf-8")
        self.assertEqual(self.run_setup(ollama_with(), vram=0, fetch_ok=False), "failed")
        self.assertEqual(self.env.read_text(encoding="utf-8"), before)

    def test_check_changes_nothing(self):
        before = self.env.read_text(encoding="utf-8")
        self.assertEqual(self.run_setup(ollama_with(), vram=8188, check=True), "would-download")
        self.assertEqual(self.fetched, [])
        self.assertEqual(self.env.read_text(encoding="utf-8"), before)

    def test_a_missing_env_file_is_created(self):
        self.env.unlink()
        self.run_setup(ollama_with(), vram=0)
        self.assertIn("REO_OLLAMA_MODEL=", self.env.read_text(encoding="utf-8"))


class LocalModelTagTests(unittest.TestCase):
    def setUp(self):
        self.real = providers._ollama

    def tearDown(self):
        providers._ollama = self.real

    def test_the_exact_tag_wins_over_a_sibling_listed_first(self):
        providers._ollama = ollama_with("me/reo-brain:3b", "me/reo-brain:1.5b")
        self.assertEqual(providers.local_model({"REO_OLLAMA_MODEL": "me/reo-brain:1.5b"}), "me/reo-brain:1.5b")

    def test_a_bare_name_still_finds_latest(self):
        providers._ollama = ollama_with("qwen2.5:7b", "reo-brain:latest")
        self.assertEqual(providers.local_model({"REO_OLLAMA_MODEL": "reo-brain"}), "reo-brain:latest")


if __name__ == "__main__":
    unittest.main()
