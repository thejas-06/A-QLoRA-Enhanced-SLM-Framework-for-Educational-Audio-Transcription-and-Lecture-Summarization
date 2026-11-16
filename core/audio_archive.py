"""Disk-backed capture spool, with source offsets for playback and later review."""
import json
from pathlib import Path
from uuid import uuid4
import soundfile as sf
from config import OUTPUTS_DIR, AUDIO_SAMPLE_RATE
from core.audio_buffer import AudioBlock


class AudioArchive:
    def __init__(self, root: Path | None = None):
        self.directory = (root or Path(OUTPUTS_DIR) / "recordings") / uuid4().hex
        self.directory.mkdir(parents=True)
        self.blocks: list[dict] = []
        self.write_manifest()

    @property
    def manifest_path(self) -> str:
        return str(self.directory / "manifest.json")

    def append(self, block: AudioBlock) -> None:
        name = f"part-{len(self.blocks) + 1:05d}.wav"
        sf.write(self.directory / name, block.audio, AUDIO_SAMPLE_RATE, subtype="FLOAT")
        self.blocks.append({"file": name, "start_sample": block.start_sample,
                            "samples": len(block.audio)})
        self.write_manifest()

    def write_manifest(self, **metadata) -> None:
        data = {"sample_rate": AUDIO_SAMPLE_RATE, "blocks": self.blocks, **metadata}
        temporary = self.directory / "manifest.tmp"
        temporary.write_text(json.dumps(data, indent=2), encoding="utf-8")
        temporary.replace(self.directory / "manifest.json")

    def read(self, item: dict) -> AudioBlock:
        audio, rate = sf.read(self.directory / item["file"], dtype="float32")
        if rate != AUDIO_SAMPLE_RATE:
            raise ValueError("Unexpected sample rate in captured audio")
        return AudioBlock(item["start_sample"], audio)

    def discard(self) -> None:
        # Remove only files owned by this archive; never recursively remove a computed root.
        for item in self.blocks:
            (self.directory / item["file"]).unlink(missing_ok=True)
        (self.directory / "manifest.json").unlink(missing_ok=True)
        (self.directory / "manifest.tmp").unlink(missing_ok=True)
        self.directory.rmdir()
