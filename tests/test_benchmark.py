"""Ensure evaluation uses actual generation and detects known training material."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from core.llm_client import LLMResult
from ml_pipeline.benchmark_data import load_cases
from ml_pipeline.run_benchmark import run_benchmark


class BenchmarkTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.path = Path(self.directory.name)
        self.case = self.path / "cases.jsonl"

    def tearDown(self):
        self.directory.cleanup()

    def write_case(self, **overrides):
        row = {"id": "new", "source_id": "new-source", "text": "independent lecture example"}
        row.update(overrides)
        self.case.write_text(json.dumps(row) + "\n", encoding="utf-8")

    def test_refuses_known_training_source(self):
        self.write_case(source_id="lXLBTBBil2U")
        with self.assertRaisesRegex(ValueError, "training lecture"):
            load_cases(self.case)

    def test_diagnostic_override_is_labeled(self):
        self.write_case(source_id="lXLBTBBil2U")
        self.assertTrue(load_cases(self.case, True)[0]["training_seen"])

    def test_refuses_duplicate_cases(self):
        self.write_case()
        self.case.write_text(self.case.read_text() * 2)
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            load_cases(self.case)

    @patch("ml_pipeline.run_benchmark.query_llm_result")
    @patch("ml_pipeline.run_benchmark.list_models")
    def test_generates_and_records_real_result(self, models, generate):
        models.return_value = [{"name": "base:latest", "digest": "actual-digest"}]
        generate.return_value = LLMResult("generated summary", {"done_reason": "stop"})
        self.write_case()
        report = run_benchmark(self.case, ["base"], self.path / "result.json")
        self.assertEqual(generate.call_count, 1)
        self.assertEqual(report["predictions"][0]["prediction"], "generated summary")
        self.assertEqual(report["models"]["base:latest"]["digest"], "actual-digest")
        with self.assertRaises(FileExistsError):
            run_benchmark(self.case, ["base"], self.path / "result.json")
