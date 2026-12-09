"""Generate real predictions from installed models on identical lecture inputs."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import time
import sys

from config import REDUCE_PROMPT_TEMPLATE
from core.llm_client import list_models, query_llm_result
from ml_pipeline.benchmark_data import load_cases
from ml_pipeline.evaluate_summaries import evaluate_summary


def run_benchmark(dataset: Path, models: list[str], output: Path,
                  allow_training_seen: bool = False) -> dict:
    """Save predictions, provenance, timings, and optional lexical scores."""
    cases = load_cases(dataset, allow_training_seen)
    if not models or len(models) != len(set(models)):
        raise ValueError("Provide a nonempty, unique model list.")
    installed = {item["name"]: item for item in list_models()}
    selected = [model if ":" in model else model + ":latest" for model in models]
    missing = [model for model in selected if model not in installed]
    if missing:
        raise ValueError(f"Models not installed: {', '.join(missing)}")
    report = {"schema_version": 1, "created_at": datetime.now(timezone.utc).isoformat(),
              "pipeline": "direct_summary", "dataset": str(dataset.resolve()),
              "dataset_sha256": hashlib.sha256(dataset.read_bytes()).hexdigest(),
              "evaluation_kind": "diagnostic" if any(c["training_seen"] for c in cases)
                  else ("smoke" if all(c.get("purpose") == "smoke" for c in cases) else "evaluation"),
              "limitations": "ROUGE measures lexical overlap, not factuality. No automatic quality verdict.",
              "models": {name: installed[name] for name in selected}, "predictions": []}
    output.parent.mkdir(parents=True, exist_ok=True)
    # Refuse to silently overwrite an earlier experiment.
    with output.open("x", encoding="utf-8") as handle:
        json.dump(report, handle, ensure_ascii=False, indent=2)
    for case in cases:
        prompt = REDUCE_PROMPT_TEMPLATE.format(all_mini_summaries=case["text"])
        for model in selected:
            print(f"Generating {case['id']} with {model}...", flush=True)
            entry = {"case_id": case["id"], "source_id": case["source_id"],
                     "training_seen": case["training_seen"], "input_sha256": case["input_sha256"],
                     "model": model, "prompt": prompt,
                     "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest()}
            started = time.perf_counter()
            try:
                result = query_llm_result(prompt, model=model)
                entry.update(prediction=result.text, execution=result.metadata,
                             complete=result.metadata.get("done_reason") != "length")
                if case.get("reference"):
                    entry["reference"] = case["reference"]
                    entry["rouge"] = evaluate_summary(result.text, case["reference"])
            except RuntimeError as exc:
                entry.update(error=str(exc), complete=False)
            entry["wall_seconds"] = round(time.perf_counter() - started, 3)
            report["predictions"].append(entry)
            output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


def main() -> None:
    """Run an explicitly supplied dataset; never substitute stored model outputs."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--models", nargs="+", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--allow-training-seen", action="store_true")
    args = parser.parse_args()
    try:
        report = run_benchmark(args.dataset, args.models, args.output, args.allow_training_seen)
    except (ValueError, OSError, RuntimeError) as exc:
        parser.exit(1, f"Benchmark not started: {exc}\n")
    failures = sum(not row["complete"] for row in report["predictions"])
    print(f"Saved {len(report['predictions'])} predictions; {failures} incomplete/failed.")
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
