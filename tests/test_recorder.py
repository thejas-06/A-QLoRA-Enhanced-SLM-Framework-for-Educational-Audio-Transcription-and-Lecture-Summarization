"""Device ownership and callback failures without hardware."""
import unittest
from unittest.mock import Mock, patch
import numpy as np
import sounddevice as sd
from core.audio_recorder import AudioRecorder
from core.audio_buffer import AudioBuffer


class RecorderTests(unittest.TestCase):
    def test_device_overflow_keeps_audio_and_reports_uncertainty(self):
        recorder = AudioRecorder()
        flags = sd.CallbackFlags()
        flags.input_overflow = True
        recorder._callback(np.ones((3, 1)), 3, None, flags)
        recorder._callback(np.ones((5, 1)), 5, None, flags)
        self.assertIsNone(recorder.error)
        self.assertEqual(recorder.diagnostics['input_overflow_count'], 2)
        self.assertIn('whether speech was lost is unknown', recorder.warnings[0])
        self.assertEqual(len(recorder.take(20, final=True).audio), 8)

    @patch("core.audio_recorder.sd.InputStream")
    def test_exclusive_ownership_released_on_stop(self, stream):
        first, second = AudioRecorder(), AudioRecorder()
        first.start()
        try:
            with self.assertRaisesRegex(RuntimeError, "already"):
                second.start()
        finally:
            first.stop()
        second.start()
        second.stop()

    @patch("core.audio_recorder.sd.InputStream", side_effect=RuntimeError("device failure"))
    def test_failed_start_releases_device(self, stream):
        for _ in range(2):
            with self.assertRaisesRegex(RuntimeError, "Could not"):
                AudioRecorder().start()

    @patch("core.audio_recorder.sd.InputStream")
    def test_stop_retains_pre_pause_audio(self, stream):
        recorder = AudioRecorder()
        recorder.start()
        recorder._callback(np.ones((3, 1)), 3, None, None)
        recorder.pause()
        recorder._callback(np.ones((5, 1)), 5, None, None)
        recorder.stop()
        self.assertEqual(len(recorder.take(20, final=True).audio), 3)
