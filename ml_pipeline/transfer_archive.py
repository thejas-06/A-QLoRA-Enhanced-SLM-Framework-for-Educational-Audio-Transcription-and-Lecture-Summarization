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


def join_archive(directory: Path, output: Path) -> Path:
    """Reassemble validated parts without replacing an existing archive."""
    directory, output = Path(directory), Path(output)
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    names = [part["name"] for part in manifest["parts"]]
    if not names or len(names) != len(set(names)):
        raise ValueError("Manifest must contain unique part names.")
    for name in names:
        if Path(name).name != name or "/" in name or "\\" in name:
            raise ValueError("Unsafe part filename.")
        if not (directory / name).is_file():
            raise FileNotFoundError(f"Missing download: {name}")
    if output.exists():
        raise FileExistsError(f"Archive already exists: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    partial = output.with_name(output.name + ".partial")
    total, size = hashlib.sha256(), 0
    # Exclusive creation prevents deleting or modifying another run's partial file.
    writer = partial.open("xb")
    try:
        with writer:
            for part in manifest["parts"]:
                digest, count = hashlib.sha256(), 0
                with (directory / part["name"]).open("rb") as reader:
                    while block := reader.read(8 * 2**20):
                        writer.write(block)
                        digest.update(block)
                        total.update(block)
                        count += len(block)
                if count != part["bytes"] or digest.hexdigest() != part["sha256"]:
                    raise ValueError(f"Damaged or incomplete download: {part['name']}")
                size += count
        if size != manifest["bytes"] or total.hexdigest() != manifest["sha256"]:
            raise ValueError("Reassembled archive does not match the original checksum.")
        # Windows rename fails rather than overwriting a destination created concurrently.
        partial.rename(output)
    except BaseException:
        partial.unlink(missing_ok=True)
        raise
    print(f"Verified archive: {output} ({size / 2**30:.2f} GiB)")
    return output

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["split", "join"])
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--part-mib", type=int, default=256)
    args = parser.parse_args()
    if args.action == "split":
        split_archive(args.source, args.destination, args.part_mib)
    else:
        join_archive(args.source, args.destination)
