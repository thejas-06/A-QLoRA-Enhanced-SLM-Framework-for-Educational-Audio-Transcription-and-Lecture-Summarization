"""Collapsed model output remains readable without changing its content."""
import unittest
from core.summary_format import format_summary
from core.capture_health import capture_issues


class SummaryPresentationTests(unittest.TestCase):
    def test_inline_headings_and_bullets_become_markdown(self):
        text = '📌 Topic: Project 🔑 What Was Taught Today: • First claim • Second claim ⚡ The One Thing to Remember: Local'
        result = format_summary(text)
        self.assertIn('\n\n🔑 What Was Taught Today:\n\n- First claim', result)
        self.assertIn('\n- Second claim', result)
        self.assertEqual(format_summary(result), result)

    def test_mixed_historical_failures_preserve_known_missing_range(self):
        errors, warnings = capture_issues([
            'Audio device reported input overflow; transcript may have gaps.',
            'Transcription incomplete at 30–60s: failed'], [])
        self.assertEqual(errors, ['Transcription incomplete at 30–60s: failed'])
        self.assertEqual(len(warnings), 1)
