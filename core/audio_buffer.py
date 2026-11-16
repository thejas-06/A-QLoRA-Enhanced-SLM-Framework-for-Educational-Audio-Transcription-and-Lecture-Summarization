"""Bounded audio queue retaining sample offsets and pause boundaries."""
from collections import deque
from dataclasses import dataclass
from threading import Lock
import numpy as np


@dataclass(frozen=True)
class AudioBlock:
    """Audio positioned on the original capture timeline."""
    start_sample: int
    audio: np.ndarray


class AudioBuffer:
    """Serialize callback writes and bounded, gap-aware consumer reads."""

    def __init__(self, capacity: int) -> None:
        if capacity <= 0:
            raise ValueError("Audio capacity must be positive.")
        self._lock = Lock()
        self._blocks: deque[AudioBlock] = deque()
        self._capacity = capacity
        self._length = 0
        self._cursor = 0
        self._paused = False
        self._closed = False
        self.error: str | None = None
        self.skipped_samples = 0

    def append(self, audio: np.ndarray) -> None:
        """Accept complete callback blocks or stop intake with an explicit error."""
        with self._lock:
            if self._closed:
                return
            start = self._cursor
            self._cursor += len(audio)
            if self._paused:
                self.skipped_samples += len(audio)
                return
            if self._length + len(audio) > self._capacity:
                self.error = f"Audio backlog limit reached at sample {start}; capture stopped."
                self._closed = True
                return
            self._blocks.append(AudioBlock(start, np.asarray(audio).reshape(-1).copy()))
            self._length += len(audio)

    def set_paused(self, paused: bool) -> None:
        """Change acceptance at a callback boundary without clearing prior audio."""
        with self._lock:
            self._paused = paused

    def close(self) -> None:
        """Reject future callback writes while retaining queued audio."""
        with self._lock:
            self._closed = True

    @property
    def pending_samples(self) -> int:
        """Return the number of retained samples."""
        with self._lock:
            return self._length

    @property
    def paused(self) -> bool:
        """Return the capture pause state."""
        with self._lock:
            return self._paused

    def take(self, limit: int, final: bool = False) -> AudioBlock | None:
        """Take at most limit contiguous samples, never bridging a paused gap."""
        if limit <= 0:
            raise ValueError("Segment size must be positive.")
        with self._lock:
            if not self._blocks:
                return None
            start = self._blocks[0].start_sample
            contiguous, gap = 0, False
            for block in self._blocks:
                if block.start_sample != start + contiguous:
                    gap = True
                    break
                contiguous += len(block.audio)
                if contiguous >= limit:
                    break
            if contiguous < limit and not (final or gap or self._paused or self._closed):
                return None
            remaining = min(limit, contiguous)
            parts = []
            while remaining:
                block = self._blocks.popleft()
                count = min(remaining, len(block.audio))
                parts.append(block.audio[:count])
                if count < len(block.audio):
                    self._blocks.appendleft(AudioBlock(block.start_sample + count, block.audio[count:]))
                remaining -= count
                self._length -= count
        # Copy large ASR chunks outside the lock needed by the microphone callback.
        return AudioBlock(start, np.concatenate(parts))
