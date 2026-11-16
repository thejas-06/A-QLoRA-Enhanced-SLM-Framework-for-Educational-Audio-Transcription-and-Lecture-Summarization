"""Exercise the worker with controlled audio and deterministic synchronization."""
import threading
import unittest
import numpy as np
from config import AUDIO_SAMPLE_RATE
from core.audio_buffer import AudioBuffer
from core.background_processor import BackgroundProcessor
from core.transcript import TranscriptSegment


class FakeRecorder:
    def __init__(self):
        self.buffer = AudioBuffer(120 * AUDIO_SAMPLE_RATE)
        self.stopped = threading.Event()
        self.error = None
        self.warnings = []
        self.diagnostics = {}

    def start(self):
        pass

    def stop(self):
        self.buffer.close()
        self.stopped.set()

    def pause(self):
        self.buffer.set_paused(True)

    def resume(self):
        self.buffer.set_paused(False)

    def take(self, limit, final=False):
        return self.buffer.take(limit, final)


class ProcessorTests(unittest.TestCase):
    def test_device_warning_does_not_mark_successful_asr_as_failed(self):
        recorder = FakeRecorder()
        recorder.warnings = ['Possible speech loss after microphone overflow']
        recorder.diagnostics = {'input_overflow_count': 1}
        recorder.buffer.append(np.ones(AUDIO_SAMPLE_RATE, dtype='float32'))
        processor = BackgroundProcessor(recorder, lambda *a, **k: [
            TranscriptSegment('temp', 0, 1, 'complete sentence')])
        processor.start()
        self.assertEqual(processor.stop(), 'complete sentence')
        self.assertEqual(processor.status['errors'], [])
        self.assertEqual(processor.status['capture_diagnostics']['input_overflow_count'], 1)
        self.assertEqual(processor.status['warnings'], recorder.warnings)

    def test_stop_capture_precedes_waiting_for_inference(self):
        recorder = FakeRecorder()
        entered, release = threading.Event(), threading.Event()
        def transcribe(audio, offset_seconds):
            entered.set()
            self.assertTrue(release.wait(3))
            return [TranscriptSegment("temporary", offset_seconds, offset_seconds + 30, "speech")]
        processor = BackgroundProcessor(recorder, transcribe)
        recorder.buffer.append(np.ones(30 * AUDIO_SAMPLE_RATE, dtype="float32"))
        processor.start()
        self.assertTrue(entered.wait(3))
        stop_thread = threading.Thread(target=processor.stop)
        stop_thread.start()
        try:
            self.assertTrue(recorder.stopped.wait(1))
            self.assertTrue(stop_thread.is_alive())
        finally:
            release.set()
            stop_thread.join(3)
        self.assertFalse(stop_thread.is_alive())
        self.assertEqual(processor.stop(), "speech")

    def test_stop_drains_bounded_segments_and_subsecond_tail(self):
        recorder, calls = FakeRecorder(), []
        def transcribe(audio, offset_seconds):
            calls.append((len(audio), offset_seconds))
            return [TranscriptSegment("temporary", offset_seconds,
                                      offset_seconds + len(audio) / AUDIO_SAMPLE_RATE, "speech")]
        recorder.buffer.append(np.ones(int(65.5 * AUDIO_SAMPLE_RATE), dtype="float32"))
        processor = BackgroundProcessor(recorder, transcribe)
        processor.start()
        processor.stop()
        self.assertEqual([c[0] / AUDIO_SAMPLE_RATE for c in calls], [30, 30, 5.5])
        self.assertEqual([c[1] for c in calls], [0, 30, 60])
        self.assertEqual([s.segment_id for s in processor.segments],
                         ["seg-00001", "seg-00002", "seg-00003"])

    def test_failed_range_is_visible_and_following_audio_survives(self):
        recorder = FakeRecorder()
        recorder.buffer.append(np.ones(31 * AUDIO_SAMPLE_RATE, dtype="float32"))
        def transcribe(audio, offset_seconds):
            if offset_seconds == 0:
                raise RuntimeError("test failure")
            return [TranscriptSegment("temp", 30, 31, "tail")]
        processor = BackgroundProcessor(recorder, transcribe)
        processor.start()
        self.assertEqual(processor.stop(), "tail")
        self.assertIn("0.0–30.0s", processor.status["error"])

    def test_cannot_restart_a_finished_processor(self):
        processor = BackgroundProcessor(FakeRecorder(), lambda *a, **k: [])
        processor.start()
        processor.stop()
        with self.assertRaises(RuntimeError):
            processor.start()
