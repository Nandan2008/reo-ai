"""Tests for Reo's training dataset builder and Ollama Modelfile generation."""
import json
import tempfile
import unittest
from pathlib import Path

from scripts import build_training_data, train_reo_model


class TrainingPipelineTests(unittest.TestCase):
    def test_dataset_builder_produces_valid_chatml_rows(self):
        tmp = tempfile.TemporaryDirectory()
        try:
            out = Path(tmp.name) / "sft.jsonl"
            count, path = build_training_data.build_dataset(out_path=out)
            self.assertGreater(count, 40)
            lines = path.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), count)
            for line in lines:
                obj = json.loads(line)
                msgs = obj["messages"]
                self.assertEqual(msgs[0]["role"], "system")
                self.assertTrue(any(m["role"] == "assistant" for m in msgs))
        finally:
            tmp.cleanup()

    def test_modelfile_includes_tool_template_and_system_prompt(self):
        tmp = tempfile.TemporaryDirectory()
        try:
            merged = Path(tmp.name) / "reo-1.5b-merged"
            merged.mkdir()
            mf = train_reo_model._write_modelfile(merged, build_training_data.COMPACT_SYSTEM)
            txt = mf.read_text(encoding="utf-8")
            self.assertIn("TEMPLATE", txt)
            self.assertIn("<tool_call>", txt)
            self.assertIn("PARAMETER num_ctx 8192", txt)
            self.assertIn("You are Reo", txt)
        finally:
            tmp.cleanup()


if __name__ == "__main__":
    unittest.main()
