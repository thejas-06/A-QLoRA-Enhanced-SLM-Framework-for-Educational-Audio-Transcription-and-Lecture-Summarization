"""Local speech recognition retaining timestamps for every passage."""
from threading import Lock
from collections import Counter, deque
import gc
import math
import re
from typing import Callable, TYPE_CHECKING
import numpy as np
from config import (WHISPER_MODEL_SIZE, WHISPER_DEVICE, WHISPER_COMPUTE_TYPE,
                    WHISPER_LANGUAGE, WHISPER_CPU_THREADS, WHISPER_BEAM_SIZE,
                    WHISPER_WORD_TIMESTAMPS, AUDIO_SAMPLE_RATE)
from core.transcript import TranscriptSegment, transcript_text

if TYPE_CHECKING:
    from faster_whisper import WhisperModel
_model = None
_inference_lock = Lock()


def release_model() -> None:
    """Release idle ASR weights before the LLM needs the same system memory."""
    global _model
    with _inference_lock:
        _model = None
        gc.collect()


def _get_model() -> "WhisperModel":
    """Load the model under the inference lock, without runtime downloads."""
    global _model
    if _model is None:
        try:
            from faster_whisper import WhisperModel
            _model = WhisperModel(WHISPER_MODEL_SIZE, device=WHISPER_DEVICE,
                                  compute_type=WHISPER_COMPUTE_TYPE, local_files_only=True,
                                  cpu_threads=WHISPER_CPU_THREADS, num_workers=1)
        except Exception as exc:
            raise RuntimeError(f"Whisper '{WHISPER_MODEL_SIZE}' is not ready locally. "
                               "Install its cached weights during setup before recording.") from exc
    return _model


def transcribe_segments(audio: np.ndarray, offset_seconds: float = 0,
                        progress_callback: Callable[[float], None] | None = None,
                        language: str | None = WHISPER_LANGUAGE,
                        hotwords: str | None = None,
                        beam_size: int = WHISPER_BEAM_SIZE,
                        word_timestamps: bool = WHISPER_WORD_TIMESTAMPS) -> list[TranscriptSegment]:
    """Recognize contiguous audio and retain original recording timestamps."""
    if not len(audio):
        return []
    audio = np.asarray(audio, dtype=np.float32).reshape(-1)
    if not np.isfinite(audio).all():
        raise RuntimeError("Audio contains invalid samples.")
    duration = len(audio) / AUDIO_SAMPLE_RATE
    with _inference_lock:
        model = _get_model()
        try:
            segments, info = model.transcribe(
                audio, beam_size=beam_size, best_of=1, language=language,
                task="transcribe", temperature=0.0, condition_on_previous_text=False,
                vad_filter=True, vad_parameters={"min_silence_duration_ms": 500,
                                                  "speech_pad_ms": 200},
                word_timestamps=word_timestamps,
                hallucination_silence_threshold=2.0 if word_timestamps else None,
                hotwords=hotwords or None)
            result = []
            for segment in segments:
                text = segment.text.strip()
                if text:
                    start, end = float(segment.start), float(segment.end)
                    if (not math.isfinite(start + end) or start < -0.25 or end > duration + 0.25
                            or end <= start or end <= 0 or start >= duration
                            or (result and (offset_seconds + start < result[-1].start
                                or offset_seconds + end < result[-1].end
                                or offset_seconds + start < result[-1].end - 0.25))):
                        raise ValueError("Unreliable ASR timestamps outside the audio range or moving backwards; review the saved audio.")
                    result.append(TranscriptSegment(f"seg-{len(result) + 1:05d}",
                        round(offset_seconds + max(0, start), 3),
                        round(offset_seconds + min(duration, end), 3), text))
                if progress_callback and info.duration > 0:
                    progress_callback(min(segment.end / info.duration, 1.0))
            if progress_callback:
                progress_callback(1.0)
            recent = deque()
            for passage in result:
                recent.append(passage)
                while recent and recent[0].end < passage.end - 30:
                    recent.popleft()
                tokens = re.findall(r"\w+", transcript_text(list(recent)).casefold())
                phrases = Counter(tuple(tokens[i:i + 4]) for i in range(max(0, len(tokens) - 3)))
                if len(tokens) >= 30 and phrases and max(phrases.values()) >= 5:
                    raise ValueError("Possible repetition loop in ASR output; review the saved audio before generating notes.")
            return result  # Silence is valid, not an inference failure.
        except Exception as exc:
            raise RuntimeError(f"Transcription failed: {exc}") from exc


def transcribe_audio(audio: np.ndarray) -> str:
    """Return text for callers that do not need passage metadata."""
    return transcribe_audio_progressively(audio, lambda progress: None)


def transcribe_audio_progressively(audio: np.ndarray, progress_callback: Callable[[float], None]) -> str:
    """Return text and progress for the terminal compatibility interface."""
    text = transcript_text(transcribe_segments(audio, progress_callback=progress_callback))
    if not text:
        raise RuntimeError("No speech was detected in the audio.")
    return text
