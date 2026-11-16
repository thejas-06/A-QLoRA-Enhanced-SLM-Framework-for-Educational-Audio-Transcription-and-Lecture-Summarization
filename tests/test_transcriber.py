"""Test timestamps and silence without loading ASR weights."""
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
import numpy as np
from core.transcriber import transcribe_segments


class TranscriberTests(unittest.TestCase):
    def test_detailed_decoding_remains_available(self):
        model = Mock()
        model.transcribe.return_value = (iter([]), SimpleNamespace(duration=1))
        with patch('core.transcriber._get_model', return_value=model):
            transcribe_segments(np.ones(16000), beam_size=5, word_timestamps=True)
        options = model.transcribe.call_args.kwargs
        self.assertEqual(options['beam_size'], 5)
        self.assertTrue(options['word_timestamps'])
        self.assertEqual(options['hallucination_silence_threshold'], 2.0)

    def test_decode_profile_and_invalid_timestamps(self):
        model = Mock()
        for start, end in [(0, 27), (-0.2, -0.1), (1.1, 1.2)]:
            model.transcribe.return_value = (iter([SimpleNamespace(start=start, end=end, text="invented tail")]), SimpleNamespace(duration=1))
            with patch("core.transcriber._get_model", return_value=model):
                with self.assertRaisesRegex(RuntimeError, "outside the audio range"):
                    transcribe_segments(np.ones(16000))
        kwargs = model.transcribe.call_args.kwargs
        self.assertEqual(kwargs['language'], 'en')
        self.assertEqual(kwargs['beam_size'], 3)
        self.assertFalse(kwargs['condition_on_previous_text'])
        self.assertFalse(kwargs['word_timestamps'])
        self.assertIsNone(kwargs['hallucination_silence_threshold'])

    def test_repetition_is_flagged_not_silently_deduplicated(self):
        model = Mock()
        model.transcribe.return_value = (iter([
            SimpleNamespace(start=i, end=i+1, text="We need to look at each other.")
            for i in range(5)]), SimpleNamespace(duration=10))
        with patch("core.transcriber._get_model", return_value=model):
            with self.assertRaisesRegex(RuntimeError, "repetition loop"):
                transcribe_segments(np.ones(160000))

    def test_backwards_passage_is_rejected(self):
        model = Mock()
        model.transcribe.return_value = (iter([
            SimpleNamespace(start=3, end=5, text="first"),
            SimpleNamespace(start=1, end=2, text="backwards")]), SimpleNamespace(duration=10))
        with patch("core.transcriber._get_model", return_value=model):
            with self.assertRaisesRegex(RuntimeError, "moving backwards"):
                transcribe_segments(np.ones(160000))

    def test_normal_recurrence_across_long_upload_is_not_a_loop(self):
        model = Mock()
        model.transcribe.return_value = (iter([
            SimpleNamespace(start=i*35, end=i*35+1, text="We need to look at each other.")
            for i in range(5)]), SimpleNamespace(duration=150))
        with patch("core.transcriber._get_model", return_value=model):
            result = transcribe_segments(np.ones(150*16000, dtype='float32'))
        self.assertEqual(len(result), 5)

    def test_absolute_timestamps_and_progress(self):
        model = Mock()
        model.transcribe.return_value = (iter([
            SimpleNamespace(start=1.5, end=2.25, text=" first "),
            SimpleNamespace(start=4, end=6, text="second")]), SimpleNamespace(duration=10))
        progress = []
        with patch("core.transcriber._get_model", return_value=model):
            segments = transcribe_segments(np.ones(160000), 30, progress.append)
        self.assertEqual((segments[0].start, segments[1].end), (31.5, 36))
        self.assertEqual(segments[0].text, "first")
        self.assertEqual(progress[-1], 1.0)

    def test_silent_segment_is_valid(self):
        model = Mock()
        model.transcribe.return_value = (iter([]), SimpleNamespace(duration=1))
        with patch("core.transcriber._get_model", return_value=model):
            self.assertEqual(transcribe_segments(np.ones(16000)), [])
