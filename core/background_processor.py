"""One sequential transcription worker per microphone recording."""
import threading
import time
from typing import Callable
from config import AUDIO_SAMPLE_RATE, SEGMENT_DURATION_SEC, RECORDING_POLL_SECONDS
from core.audio_recorder import AudioRecorder
from core.audio_analyzer import AudioQualityReport
from core.recording_state import RecordingState
from core.transcriber import transcribe_segments
from core.transcript import TranscriptSegment, transcript_text
from core.audio_archive import AudioArchive
from core.audio_windows import speech_windows


class BackgroundProcessor:
    """Capture bounded audio and preserve timeline metadata through pause/stop."""

    def __init__(self, recorder: AudioRecorder | None = None,
                 transcriber: Callable = transcribe_segments, *,
                 defer_transcription: bool = False, keep_audio: bool = False) -> None:
        self.recorder = recorder if recorder is not None else AudioRecorder()
        self._transcriber = transcriber
        self._state = RecordingState()
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._lifecycle = threading.Lock()
        self._started = False
        self._stopped = False
        self._defer = defer_transcription
        self._keep_audio = keep_audio
        self._archive: AudioArchive | None = None
        self._archived_seconds = 0.0
        self._processed_seconds = 0.0
        self._asr_timings: list[dict] = []
        self._stop_wait_seconds = 0.0

    @property
    def timing_report(self) -> dict:
        with self._state.lock:
            return {"asr_windows": list(self._asr_timings),
                    "asr_seconds": round(sum(r["wall_seconds"] for r in self._asr_timings), 3),
                    "stop_wait_seconds": round(self._stop_wait_seconds, 3)}

    @property
    def audio_manifest(self) -> str | None:
        return self._archive.manifest_path if self._archive and self._keep_audio else None

    def start(self) -> None:
        """Start once; keep separate sessions from sharing microphone buffers."""
        with self._lifecycle:
            if self._started or self._stopped:
                raise RuntimeError("Create a new processor for a new recording.")
            if self._defer or self._keep_audio:
                self._archive = AudioArchive()
            try:
                self.recorder.start()
            except Exception:
                if self._archive:
                    self._archive.discard()
                raise
            self._started = True
            self._thread = threading.Thread(target=self._run, daemon=True)
            self._thread.start()

    def stop(self, progress_callback: Callable | None = None) -> str:
        """Stop capture immediately, then drain every retained block."""
        started = time.perf_counter()
        with self._lifecycle:
            first_stop = not self._stopped
            if not self._stopped:
                self.recorder.stop()
                self._stopped = True
                self._stop_event.set()
        if self._thread:
            while self._thread.is_alive():
                self._thread.join(0.1)
                if progress_callback:
                    progress_callback(self.status)
        if first_stop:
            with self._state.lock:
                self._stop_wait_seconds = time.perf_counter() - started
        return transcript_text(self.segments)

    def pause(self) -> None:
        """Pause intake while leaving earlier speech available to the worker."""
        self.recorder.pause()

    def resume(self) -> None:
        """Resume intake without collapsing the recording timeline."""
        self.recorder.resume()

    @property
    def segments(self) -> list[TranscriptSegment]:
        """Return all completed timestamped passages."""
        return self._state.snapshot_segments()

    @property
    def partial_transcript(self) -> str:
        """Return a short live preview of the latest passages."""
        return transcript_text(self.segments[-3:])

    @property
    def audio_quality(self) -> AudioQualityReport:
        """Return cumulative quality for processed audio."""
        return self._state.quality()

    @property
    def status(self) -> dict:
        """Expose backlog and incomplete ranges along with progress."""
        with self._state.lock:
            errors = list(self._state.errors)
            if self.recorder.error:
                errors.append(self.recorder.error)
            return {"segments_recorded": self._state.recorded,
                    "segments_transcribed": self._state.transcribed,
                    "is_transcribing": self._state.busy,
                    "is_paused": self.recorder.buffer.paused,
                    "skipped_seconds": self.recorder.buffer.skipped_samples / AUDIO_SAMPLE_RATE,
                    "pending_seconds": self.recorder.buffer.pending_samples / AUDIO_SAMPLE_RATE,
                    "warnings": self.recorder.warnings,
                    "capture_diagnostics": self.recorder.diagnostics,
                    "deferred_transcription": self._defer,
                    "archived_seconds": self._archived_seconds,
                    "processed_seconds": self._processed_seconds,
                    "errors": errors, "error": "\n".join(errors) or None}

    def _run(self) -> None:
        """Drain exact-size blocks and preserve short tails at gaps and shutdown."""
        try:
            self._drain_capture()
            if self._defer and self._archive:
                blocks = (self._archive.read(item) for item in self._archive.blocks)
                for block in speech_windows(blocks):
                    self._transcribe_block(block, count_audio=False)
        except Exception as exc:
            self._state.finish([], f"Audio processing failed: {exc}")
            self.recorder.stop()
        finally:
            if self._archive:
                try:
                    self._archive.write_manifest(capture_diagnostics=self.recorder.diagnostics,
                        errors=self._state.errors, transcription_complete=not self._state.errors,
                        timings={k: v for k, v in self.timing_report.items() if k != 'stop_wait_seconds'})
                    if not self._keep_audio:
                        self._archive.discard()
                except Exception as exc:
                    self._state.finish([], f"Could not finalize saved audio: {exc}")

    def _drain_capture(self) -> None:
        limit = AUDIO_SAMPLE_RATE * SEGMENT_DURATION_SEC
        while True:
            stopping = self._stop_event.is_set()
            block = self.recorder.take(limit, final=stopping)
            if block is None:
                if stopping:
                    return
                self._stop_event.wait(RECORDING_POLL_SECONDS)
                continue
            if self._archive:
                self._archive.append(block)
                self._archived_seconds += len(block.audio) / AUDIO_SAMPLE_RATE
            if self._defer:
                self._state.begin(block.audio)
                with self._state.lock:
                    self._state.busy = False
            else:
                self._transcribe_block(block)

    def _transcribe_block(self, block, count_audio=True) -> None:
        if count_audio:
            self._state.begin(block.audio)
        else:
            with self._state.lock:
                self._state.busy = True
        segments, error = [], None
        start = block.start_sample / AUDIO_SAMPLE_RATE
        started = time.perf_counter()
        try:
            segments = self._transcriber(block.audio, offset_seconds=start)
        except Exception as exc:
            end = start + len(block.audio) / AUDIO_SAMPLE_RATE
            error = f"Transcription incomplete at {start:.1f}–{end:.1f}s: {exc}"
        with self._state.lock:
            self._asr_timings.append({"start_seconds": start,
                "audio_seconds": len(block.audio) / AUDIO_SAMPLE_RATE,
                "wall_seconds": round(time.perf_counter() - started, 3), "succeeded": error is None})
        self._state.finish(segments, error)
        self._processed_seconds += len(block.audio) / AUDIO_SAMPLE_RATE
