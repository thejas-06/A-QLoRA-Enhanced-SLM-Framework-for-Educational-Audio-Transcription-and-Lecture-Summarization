"""Regression coverage for stage-specific budgets in the real summary pipeline."""
import unittest
from unittest.mock import patch
from core.summarizer import summarize_transcript


class SummaryBudgetTests(unittest.TestCase):
    @patch("core.llm_client.requests.post")
    def test_map_has_room_for_evidence_while_final_notes_stay_bounded(self, post):
        post.return_value.json.return_value = {"response": "Source-supported notes", "done_reason": "stop"}
        summarize_transcript("transaction " * 1001, model="gemma4:e2b-it-q4_K_M")
        payloads = [call.kwargs["json"] for call in post.call_args_list]
        self.assertEqual([p["options"]["num_predict"] for p in payloads], [1000, 1000, 600])
        self.assertTrue(all(p["think"] is False for p in payloads))

