"""Immutable transcript records shared by storage, ASR, and the interface."""
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class TranscriptSegment:
    """A passage located on the original recording timeline."""
    segment_id: str
    start: float
    end: float
    text: str

    def to_dict(self) -> dict:
        """Return a JSON-compatible record."""
        return asdict(self)


def transcript_text(segments: list[TranscriptSegment]) -> str:
    """Join passages without discarding the separately retained evidence."""
    return " ".join(segment.text for segment in segments)
