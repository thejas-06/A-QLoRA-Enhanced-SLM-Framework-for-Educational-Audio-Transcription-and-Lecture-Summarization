import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch
import numpy as np
from core.audio_archive import AudioArchive
from core.audio_buffer import AudioBlock
from core.audio_windows import speech_windows
from core.background_processor import BackgroundProcessor
from core.transcript import TranscriptSegment
from test_background_processor import FakeRecorder


class ArchiveTests(unittest.TestCase):
    def test_opt_out_removes_spool_after_decode(self):
        with tempfile.TemporaryDirectory() as folder:
            archive = AudioArchive(Path(folder))
            recorder = FakeRecorder()
            recorder.buffer.append(np.ones(16000, dtype=np.float32)*0.1)
            with patch('core.background_processor.AudioArchive', return_value=archive):
                processor = BackgroundProcessor(recorder, lambda *a, **k: [], defer_transcription=True)
                processor.start()
                processor.stop()
            self.assertIsNone(processor.audio_manifest)
            self.assertFalse(archive.directory.exists())

    def test_windows_preserve_every_sample_and_pause_gap(self):
        rate = 16000
        audio = np.ones(65 * rate, dtype=np.float32) * 0.1
        audio[27 * rate:28 * rate] = 0
        blocks = [AudioBlock(0, audio[:30*rate]), AudioBlock(30*rate, audio[30*rate:]),
                  AudioBlock(80*rate, np.ones(rate, dtype=np.float32))]
        windows = list(speech_windows(blocks))
        self.assertTrue(27 <= len(windows[0].audio)/rate <= 28)
        self.assertTrue(all(len(w.audio) <= 30*rate for w in windows))
        np.testing.assert_array_equal(np.concatenate([w.audio for w in windows[:-1]]), audio)
        self.assertEqual(windows[-1].start_sample, 80*rate)

    def test_capture_first_saves_before_decode_and_preserves_audio(self):
        with tempfile.TemporaryDirectory() as folder:
            archive = AudioArchive(Path(folder))
            persisted = threading.Event()
            append = archive.append
            def save(block):
                append(block)
                persisted.set()
            archive.append = save
            recorder = FakeRecorder()
            samples = np.ones(30*16000, dtype=np.float32) * 0.1
            recorder.buffer.append(samples)
            calls = []
            def decode(audio, offset_seconds):
                self.assertTrue(recorder.stopped.is_set())
                calls.append(len(audio))
                return [TranscriptSegment('tmp', offset_seconds, offset_seconds+1, 'speech')]
            with patch('core.background_processor.AudioArchive', return_value=archive):
                processor = BackgroundProcessor(recorder, decode, defer_transcription=True, keep_audio=True)
                processor.start()
                self.assertTrue(persisted.wait(3))
                self.assertEqual(calls, [])
                self.assertEqual(processor.stop(), 'speech')
            self.assertEqual(calls, [len(samples)])
            np.testing.assert_array_equal(archive.read(archive.blocks[0]).audio, samples)
            data = json.loads(Path(processor.audio_manifest).read_text())
            self.assertTrue(data['transcription_complete'])
            self.assertEqual(data['blocks'][0]['samples'], len(samples))
            self.assertEqual(processor.status['segments_transcribed'], 1)
            timing = processor.timing_report
            self.assertEqual(len(timing['asr_windows']), 1)
            self.assertEqual(timing['asr_windows'][0]['audio_seconds'], 30)
            self.assertGreaterEqual(timing['asr_seconds'], 0)
            self.assertGreater(timing['stop_wait_seconds'], 0)
            self.assertIn('asr_seconds', data['timings'])
