"""Uploaded audio processing with preserved source timestamps."""
from typing import Callable
import numpy as np
from config import AUDIO_SAMPLE_RATE, WHISPER_LANGUAGE, WHISPER_BEAM_SIZE, WHISPER_WORD_TIMESTAMPS
from core.audio_analyzer import analyze_audio_stats, AudioQualityReport, _SILENCE_AMPLITUDE_THRESHOLD
from core.transcriber import transcribe_segments
from core.transcript import TranscriptSegment, transcript_text


def process_audio_file_detailed(file_path: str, progress_callback: Callable[[float], None],
                                language: str | None = WHISPER_LANGUAGE, hotwords: str | None = None,
                                beam_size: int = WHISPER_BEAM_SIZE,
                                word_timestamps: bool = WHISPER_WORD_TIMESTAMPS
                                ) -> tuple[list[TranscriptSegment], AudioQualityReport]:
    """Decode an upload and return timestamped passages and quality statistics."""
    try:
        from faster_whisper.audio import decode_audio
        audio = decode_audio(file_path, sampling_rate=AUDIO_SAMPLE_RATE)
    except Exception as exc:
        raise RuntimeError("Could not decode this audio file.") from exc
    if not len(audio):
        raise RuntimeError("The audio file contains no samples.")
    quality = analyze_audio_stats(len(audio), float(np.sum(audio ** 2)),
        int(np.sum(np.abs(audio) < _SILENCE_AMPLITUDE_THRESHOLD)), float(np.max(np.abs(audio))))
    segments = transcribe_segments(audio, progress_callback=progress_callback,
                                   language=language, hotwords=hotwords,
                                   beam_size=beam_size, word_timestamps=word_timestamps)
    if not segments:
        raise RuntimeError("No speech was detected in this audio file.")
    return segments, quality


def process_audio_file(file_path: str, progress_callback: Callable[[float], None]
                       ) -> tuple[str, AudioQualityReport]:
    """Keep the previous plain-text interface for external callers."""
    segments, quality = process_audio_file_detailed(file_path, progress_callback)
    return transcript_text(segments), quality
