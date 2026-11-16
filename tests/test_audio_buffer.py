"""Recording-boundary regression tests without microphone access."""
import unittest
import threading
from unittest.mock import patch
import numpy as np
from core.audio_buffer import AudioBuffer


class AudioBufferTests(unittest.TestCase):
    def test_chunk_copy_does_not_block_microphone_callback(self):
        queue = AudioBuffer(100)
        queue.append(np.ones(30))
        entered, release, appended = threading.Event(), threading.Event(), threading.Event()
        concatenate = np.concatenate
        def slow_copy(parts):
            entered.set()
            if not release.wait(3):
                raise TimeoutError("copy not released")
            return concatenate(parts)
        with patch("core.audio_buffer.np.concatenate", side_effect=slow_copy):
            reader = threading.Thread(target=lambda: queue.take(30))
            reader.start()
            self.assertTrue(entered.wait(1))
            writer = threading.Thread(target=lambda: (queue.append(np.ones(5)), appended.set()))
            writer.start()
            try:
                self.assertTrue(appended.wait(1), "ASR chunk copy blocked microphone intake")
            finally:
                release.set()
                reader.join(3)
                writer.join(3)
        self.assertEqual(queue.pending_samples, 5)

    def test_peek_never_discards_short_audio(self):
        queue = AudioBuffer(100)
        queue.append(np.arange(7, dtype="float32"))
        self.assertEqual(queue.pending_samples, 7)
        self.assertIsNone(queue.take(10))
        np.testing.assert_array_equal(queue.take(10, final=True).audio, np.arange(7))

    def test_backlog_is_split_without_loss(self):
        queue = AudioBuffer(100)
        queue.append(np.arange(91, dtype="float32"))
        chunks = [queue.take(30, final=True) for _ in range(4)]
        self.assertEqual([len(c.audio) for c in chunks], [30, 30, 30, 1])
        self.assertEqual([c.start_sample for c in chunks], [0, 30, 60, 90])
        np.testing.assert_array_equal(np.concatenate([c.audio for c in chunks]), np.arange(91))

    def test_pause_preserves_before_and_excludes_during(self):
        queue = AudioBuffer(100)
        queue.append(np.ones(4))
        queue.set_paused(True)
        queue.append(np.full(10, 99))
        queue.set_paused(False)
        queue.append(np.full(5, 2))
        first, second = queue.take(30), queue.take(30, final=True)
        self.assertEqual((first.start_sample, second.start_sample), (0, 14))
        np.testing.assert_array_equal(first.audio, np.ones(4))
        np.testing.assert_array_equal(second.audio, np.full(5, 2))
        self.assertEqual(queue.skipped_samples, 10)

    def test_stop_while_paused_keeps_only_prior_speech(self):
        queue = AudioBuffer(100)
        queue.append(np.ones(4))
        queue.set_paused(True)
        queue.append(np.ones(9))
        queue.close()
        self.assertEqual(len(queue.take(30, final=True).audio), 4)
        self.assertIsNone(queue.take(30, final=True))

    def test_closed_queue_rejects_late_callbacks(self):
        queue = AudioBuffer(100)
        queue.close()
        queue.append(np.ones(20))
        self.assertEqual(queue.pending_samples, 0)

    def test_capacity_reports_overflow_without_erasing_backlog(self):
        queue = AudioBuffer(5)
        queue.append(np.ones(4))
        queue.append(np.ones(2))
        self.assertIn("capture stopped", queue.error)
        self.assertEqual(queue.pending_samples, 4)

    def test_invalid_limits(self):
        with self.assertRaises(ValueError):
            AudioBuffer(0)
        with self.assertRaises(ValueError):
            AudioBuffer(5).take(0)
