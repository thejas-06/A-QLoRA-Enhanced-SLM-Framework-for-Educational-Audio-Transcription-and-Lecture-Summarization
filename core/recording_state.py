"""Thread-safe transcription results and cumulative quality measurements."""
from dataclasses import replace
from threading import Lock
import numpy as np
from core.audio_analyzer import AudioQualityReport, analyze_audio_stats, _SILENCE_AMPLITUDE_THRESHOLD
from core.transcript import TranscriptSegment


class RecordingState:
    """Keep UI snapshots independent of the ASR worker's mutable state."""

    def __init__(self) -> None:
        self.lock = Lock()
        self.segments: list[TranscriptSegment] = []
        self.errors: list[str] = []
        self.recorded = 0
        self.transcribed = 0
        self.busy = False
        self.samples = 0
        self.energy = 0.0
        self.silence = 0
        self.peak = 0.0

    def begin(self, audio: np.ndarray) -> None:
        """Accumulate quality statistics once per consumed block."""
        with self.lock:
            self.busy = True
            self.recorded += 1
            self.samples += len(audio)
            self.energy += float(np.sum(audio ** 2))
            self.silence += int(np.sum(np.abs(audio) < _SILENCE_AMPLITUDE_THRESHOLD))
            self.peak = max(self.peak, float(np.max(np.abs(audio))))

    def finish(self, segments: list[TranscriptSegment], error: str | None) -> None:
        """Assign stable lecture-local IDs and retain failures visibly."""
        with self.lock:
            for segment in segments:
                self.segments.append(replace(segment, segment_id=f"seg-{len(self.segments) + 1:05d}"))
            if error:
                self.errors.append(error)
            else:
                self.transcribed += 1
            self.busy = False

    def snapshot_segments(self) -> list[TranscriptSegment]:
        """Return an independent list of immutable passages."""
        with self.lock:
            return list(self.segments)

    def quality(self) -> AudioQualityReport:
        """Build a quality report from processed, unpaused audio."""
        with self.lock:
            return analyze_audio_stats(self.samples, self.energy, self.silence, self.peak)
