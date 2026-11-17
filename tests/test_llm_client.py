"""Model selection and failure handling without network calls."""
import unittest
from unittest.mock import Mock, patch
import requests
from core.llm_client import query_llm, query_llm_result, check_ollama_health


class LLMTests(unittest.TestCase):
    @patch('core.llm_client.requests.post')
    def test_source_notes_schema_is_forwarded_to_local_model(self, post):
        post.return_value.json.return_value = {'response': '{}', 'done_reason': 'stop'}
        schema = {'type': 'object', 'properties': {'points': {'type': 'array'}}}
        query_llm_result('passages', schema=schema)
        self.assertEqual(post.call_args.kwargs['json']['format'], schema)

    @patch("core.llm_client.requests.post")
    def test_reasoning_default_is_disabled_only_for_tested_model_families(self, post):
        post.return_value.json.return_value = {"response": "notes", "done_reason": "stop"}
        for model in ("qwen3.5:4b-q4_K_M", "gemma4:e2b-it-q4_K_M"):
            with self.subTest(model=model):
                result = query_llm_result("lecture", model=model)
                self.assertIs(post.call_args.kwargs["json"]["think"], False)
                self.assertIs(result.metadata["think"], False)
                self.assertEqual(result.metadata["options"]["num_predict"], 600)
        query_llm_result("lecture", model="gemma3:4b")
        self.assertNotIn("think", post.call_args.kwargs["json"])

    @patch("core.llm_client.requests.post")
    def test_explicit_model_and_execution_metadata(self, post):
        post.return_value.json.return_value = {"response": " notes ", "eval_count": 4, "done_reason": "stop"}
        result = query_llm_result("lecture", model="base:2b", options={"num_predict": 100})
        self.assertEqual(result.text, "notes")
        self.assertEqual(result.metadata["eval_count"], 4)
        payload = post.call_args.kwargs["json"]
        self.assertEqual(payload["model"], "base:2b")
        self.assertEqual(payload["options"]["num_predict"], 100)

    @patch("core.llm_client.requests.post")
    def test_truncated_output_is_not_presented_as_complete(self, post):
        post.return_value.json.return_value = {"response": "partial", "done_reason": "length"}
        with self.assertRaisesRegex(RuntimeError, "incomplete"):
            query_llm("lecture")

    @patch("core.llm_client.requests.post")
    def test_invalid_response(self, post):
        post.return_value.json.return_value = []
        with self.assertRaisesRegex(RuntimeError, "generated text"):
            query_llm("lecture")

    @patch("core.llm_client.requests.post", side_effect=requests.Timeout)
    def test_timeout(self, post):
        with self.assertRaisesRegex(RuntimeError, "retained"):
            query_llm("lecture")

    @patch("core.llm_client.list_models", return_value=[{"name": "base:latest"}])
    def test_health_checks_model_presence(self, models):
        self.assertTrue(check_ollama_health("base"))
        self.assertFalse(check_ollama_health("missing"))
