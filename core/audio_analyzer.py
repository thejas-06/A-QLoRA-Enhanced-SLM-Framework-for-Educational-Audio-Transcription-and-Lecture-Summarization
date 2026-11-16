"""Audio signal analysis for quality assessment.

Uses numpy-based energy analysis — zero extra dependencies.
Returns an immutable AudioQualityReport value object.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from config import AUDIO_SAMPLE_RATE


# Thresholds calibrated for laptop mic in classroom environments.
# Laptop mics have low sensitivity — amplitude 0.01 IS speech for them.
_SILENCE_AMPLITUDE_THRESHOLD = 0.003  # frames below this are "silent"
_GOOD_SILENCE_RATIO = 0.60           # below 60% silence = good quality
_POOR_SILENCE_RATIO = 0.85           # above 85% silence = poor quality
_MIN_RMS_ENERGY = 0.002              # minimum RMS to consider audible


@dataclass(frozen=True)
class AudioQualityReport:
    """Immutable result of audio quality analysis."""

    duration_seconds: float
    rms_energy: float       # Root Mean Square energy (0.0 - 1.0 scale)
    silence_ratio: float    # Fraction of audio that is silence (0.0 - 1.0)
    peak_amplitude: float   # Maximum absolute amplitude
    grade: str              # "Good", "Fair", "Poor"
    detail: str             # Human-readable quality description


def analyze_audio_stats(
    total_samples: int,
    total_energy: float,
    silence_samples: int,
    peak_amplitude: float,
) -> AudioQualityReport:
    """Build a quality report from accumulated audio statistics.

    Designed to work with BackgroundProcessor's cumulative counters
    so we don't need to store full raw audio in memory.
    """
    if total_samples == 0:
        return AudioQualityReport(
            duration_seconds=0,
            rms_energy=0,
            silence_ratio=1.0,
            peak_amplitude=0,
            grade="Unknown",
            detail="No audio data captured.",
        )

    duration = total_samples / AUDIO_SAMPLE_RATE
    rms = (total_energy / total_samples) ** 0.5
    silence_ratio = silence_samples / total_samples

    grade, detail = _classify(rms, silence_ratio, duration)

    return AudioQualityReport(
        duration_seconds=round(duration, 1),
        rms_energy=round(rms, 4),
        silence_ratio=round(silence_ratio, 2),
        peak_amplitude=round(peak_amplitude, 4),
        grade=grade,
        detail=detail,
    )


def _classify(rms: float, silence_ratio: float, duration: float) -> tuple[str, str]:
    """Determine quality grade and explanation from audio metrics."""
    if duration < 5:
        return "Poor", "Recording too short for reliable analysis."

    if rms < _MIN_RMS_ENERGY:
        return "Poor", "Audio is nearly silent. Check that the microphone is active and close to the speaker."

    if silence_ratio > _POOR_SILENCE_RATIO:
        return "Poor", f"High silence ratio ({silence_ratio:.0%}). The mic may be too far from the speaker or the room was mostly quiet."

    if silence_ratio > _GOOD_SILENCE_RATIO:
        return "Fair", f"Moderate silence ({silence_ratio:.0%}). Transcript may have gaps. Consider moving the mic closer."

    return "Good", "Recorded audio levels look good. This does not verify transcript accuracy or recording completeness."
