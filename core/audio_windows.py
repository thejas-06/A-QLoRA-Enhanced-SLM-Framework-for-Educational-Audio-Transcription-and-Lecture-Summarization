"""Bounded speech windows: prefer a quiet boundary without overlapping or losing samples."""
from collections.abc import Iterable, Iterator
import numpy as np
from config import AUDIO_SAMPLE_RATE, SEGMENT_DURATION_SEC
from core.audio_buffer import AudioBlock


def speech_windows(blocks: Iterable[AudioBlock]) -> Iterator[AudioBlock]:
    limit = AUDIO_SAMPLE_RATE * SEGMENT_DURATION_SEC
    pending = np.empty(0, dtype=np.float32)
    start = 0
    for block in blocks:
        if len(pending) and block.start_sample != start + len(pending):
            yield AudioBlock(start, pending)
            pending = np.empty(0, dtype=np.float32)
        if not len(pending):
            start = block.start_sample
        pending = np.concatenate((pending, block.audio))
        while len(pending) >= limit:
            cut = _quiet_boundary(pending[:limit])
            yield AudioBlock(start, pending[:cut])
            pending = pending[cut:]
            start += cut
    if len(pending):
        yield AudioBlock(start, pending)


def _quiet_boundary(audio: np.ndarray) -> int:
    """Use the middle of a >=200 ms quiet run in the last five seconds, if present."""
    frame = AUDIO_SAMPLE_RATE // 50
    origin = max(0, len(audio) - 5 * AUDIO_SAMPLE_RATE)
    count = (len(audio) - origin) // frame
    if not count:
        return len(audio)
    rms = np.sqrt(np.mean(audio[origin:origin + count * frame].reshape(count, frame) ** 2, axis=1))
    edges = np.diff(np.r_[False, rms < 0.003, False].astype(np.int8))
    starts, ends = np.flatnonzero(edges == 1), np.flatnonzero(edges == -1)
    candidates = [(a, b) for a, b in zip(starts, ends) if b - a >= 10]
    if not candidates:
        return len(audio)
    a, b = candidates[-1]
    return origin + ((a + b) // 2) * frame
