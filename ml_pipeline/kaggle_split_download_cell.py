"""Transfer large model archives in independently verifiable parts."""
import hashlib
import json
import shutil
from pathlib import Path


def split_archive(source: Path, destination: Path, part_mib: int = 256) -> Path:
    """Split an archive into numbered files with per-part and full checksums."""
    source, destination = Path(source), Path(destination)
    if part_mib <= 0:
        raise ValueError("Part size must be positive.")
    size = source.stat().st_size
    destination.mkdir(parents=True, exist_ok=False)
    if shutil.disk_usage(destination).free < size + 100 * 2**20:
        raise RuntimeError("Not enough disk space for a second copy of the archive.")
    total = hashlib.sha256()
    parts = []
    with source.open("rb") as reader:
        index = 1
        while data := reader.read(part_mib * 2**20):
            name = f"{source.name}.part{index:03d}"
            (destination / name).write_bytes(data)
            total.update(data)
            parts.append({"name": name, "bytes": len(data),
                          "sha256": hashlib.sha256(data).hexdigest()})
            print(f"Created {name} ({len(data) / 2**20:.1f} MiB)", flush=True)
            index += 1
    manifest = {"filename": source.name, "bytes": size,
                "sha256": total.hexdigest(), "parts": parts}
    target = destination / "manifest.json"
    target.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Download all {len(parts)} parts and manifest.json from {destination}")
    return target


split_archive(
    Path("/kaggle/working/lecture_adapter/custom-gemma-merged.zip"),
    Path("/kaggle/working/model_download_parts"),
)
