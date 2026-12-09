"""Produce a reproducible source-level inventory of the existing training data."""
from collections import Counter
import json
from pathlib import Path
from ml_pipeline.benchmark_data import text_hash


def audit_dataset() -> dict:
    """Join each training row to a verified raw prefix and retain source lineage."""
    root = Path(__file__).resolve().parent
    raw = json.loads((root / "raw_transcripts.json").read_text(encoding="utf-8"))
    rows = [json.loads(line) for line in (root / "engineering_dataset.jsonl")
            .read_text(encoding="utf-8").splitlines() if line.strip()]
    if len(rows) != len(raw):
        raise ValueError("Row counts differ; source mapping requires manual reconciliation.")
    records = []
    for index, (row, source) in enumerate(zip(rows, raw), start=1):
        if row["text"] != " ".join(source["text"].split()[:1000]):
            raise ValueError(f"Cannot verify source mapping for row {index}.")
        records.append({"id": f"legacy-{index:03d}", "source_id": source["video_id"],
                        "input_sha256": text_hash(row["text"]), "split": "legacy_training",
                        "words": len(row["text"].split())})
    counts = Counter(record["source_id"] for record in records)
    return {"rows": len(records), "unique_sources": len(counts), "source_counts": dict(counts),
            "warning": "All rows were used by the saved adapter. None are held-out evaluation data.",
            "records": records}


if __name__ == "__main__":
    output = Path(__file__).resolve().parent / "legacy_data_manifest.json"
    output.write_text(json.dumps(audit_dataset(), indent=2), encoding="utf-8")
    print(output)
