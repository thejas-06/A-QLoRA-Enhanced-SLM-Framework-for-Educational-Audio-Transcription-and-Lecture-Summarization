"""Input validation and exact/source-level contamination checks."""
import hashlib
import json
from pathlib import Path


def text_hash(text: str) -> str:
    """Hash normalized text for duplicates and exact training-overlap checks."""
    return hashlib.sha256(" ".join(text.casefold().split()).encode("utf-8")).hexdigest()


def load_cases(path: Path, allow_training_seen: bool = False) -> list[dict]:
    """Load cases and refuse known training material unless explicitly diagnostic."""
    root = Path(__file__).resolve().parent
    manifest = json.loads((root / "legacy_data_manifest.json").read_text(encoding="utf-8"))
    training_hashes = {row["input_sha256"] for row in manifest["records"]}
    source_ids = {row["source_id"] for row in manifest["records"]}
    cases, ids, hashes = [], set(), set()
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        for key in ("id", "source_id", "text"):
            if not isinstance(row.get(key), str) or not row[key].strip():
                raise ValueError(f"Each evaluation case needs a nonempty {key}.")
        digest = text_hash(row["text"])
        if row["id"] in ids or digest in hashes:
            raise ValueError("Duplicate evaluation case ID or text.")
        if len(row["text"].split()) > 1000:
            raise ValueError("This direct benchmark accepts up to 1,000 words per case.")
        reference = row.get("reference")
        if reference is not None and not isinstance(reference, str):
            raise ValueError("Reference must be text when provided.")
        seen = digest in training_hashes or row["source_id"] in source_ids
        if seen and not allow_training_seen:
            raise ValueError("Known training lecture detected. Use independent material, or "
                             "--allow-training-seen for a diagnostic run only.")
        ids.add(row["id"])
        hashes.add(digest)
        cases.append({**row, "input_sha256": digest, "training_seen": seen})
    if not cases:
        raise ValueError("Evaluation dataset is empty.")
    return cases
