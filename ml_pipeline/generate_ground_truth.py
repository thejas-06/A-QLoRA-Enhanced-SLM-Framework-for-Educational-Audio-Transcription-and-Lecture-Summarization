"""Generate ground truth {text, summary} training pairs for QLoRA fine-tuning.

Reads raw lecture transcripts from raw_transcripts.json, truncates each to
1,000 words, sends them through the Ollama teacher model to produce structured
study-guide summaries, and appends results to engineering_dataset.jsonl.

Safety features:
  - Resume-safe: counts existing JSONL lines and skips already-processed items.
  - Append mode: never overwrites previously generated pairs.
  - flush() after every write: progress survives crashes / Ctrl-C.
"""

import json
import os
import sys
import time

# Add the project root to sys.path so we can import from core
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from core.summarizer import summarize_transcript

INPUT_FILE = "ml_pipeline/raw_transcripts.json"
OUTPUT_FILE = "ml_pipeline/engineering_dataset.jsonl"

# Number of words to take from each transcript (matches chunk_size in config)
WORDS_PER_SAMPLE = 1000


def count_existing_entries() -> int:
    """Count how many valid JSONL lines already exist in the output file."""
    if not os.path.exists(OUTPUT_FILE):
        return 0
    count = 0
    with open(OUTPUT_FILE, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    json.loads(line)
                    count += 1
                except json.JSONDecodeError:
                    pass  # skip malformed lines
    return count


def generate_dataset():
    if not os.path.exists(INPUT_FILE):
        print(f"Error: {INPUT_FILE} not found. Run fetch_youtube_transcripts.py first.")
        return

    with open(INPUT_FILE, "r", encoding="utf-8") as f:
        raw_data = json.load(f)

    total_raw = len(raw_data)
    already_done = count_existing_entries()

    print(f"Found {total_raw} transcripts in {INPUT_FILE}.")
    print(f"Already generated: {already_done} pairs in {OUTPUT_FILE}.")

    if already_done >= total_raw:
        print("All transcripts have already been processed. Nothing to do.")
        return

    remaining = total_raw - already_done
    print(f"Remaining to process: {remaining}")
    print(f"Teacher model: gemma3:4b via Ollama (this may take ~2-4 min per sample on CPU).\n")

    generated_count = 0
    failed_count = 0

    # Open in APPEND mode so we never lose existing data
    with open(OUTPUT_FILE, "a", encoding="utf-8") as out_f:
        for idx in range(already_done, total_raw):
            item = raw_data[idx]
            vid = item["video_id"]
            text = item["text"]

            # Truncate to first WORDS_PER_SAMPLE words
            words = text.split()
            truncated_text = " ".join(words[:WORDS_PER_SAMPLE])
            actual_words = min(len(words), WORDS_PER_SAMPLE)

            progress = f"[{idx + 1}/{total_raw}]"
            print(f"{progress} Processing video={vid} ({actual_words} words)...")

            try:
                start_time = time.time()
                summary = summarize_transcript(truncated_text)
                elapsed = time.time() - start_time

                # Sanity check: skip if the model returned the "too short" warning
                if summary.startswith("⚠️"):
                    print(f"   -> Skipped (model returned warning): {summary[:80]}...")
                    failed_count += 1
                    continue

                # Create and write the JSONL record
                record = {
                    "text": truncated_text,
                    "summary": summary
                }
                out_f.write(json.dumps(record, ensure_ascii=False) + "\n")
                out_f.flush()
                generated_count += 1
                print(f"   -> Success ({elapsed:.1f}s). Total pairs: {already_done + generated_count}")

            except Exception as e:
                print(f"   -> Failed: {e}")
                failed_count += 1

    final_total = already_done + generated_count
    print(f"\n{'='*60}")
    print(f"Done! Generated {generated_count} new pairs ({failed_count} failed).")
    print(f"Total training pairs in {OUTPUT_FILE}: {final_total}")
    print(f"{'='*60}")


if __name__ == "__main__":
    generate_dataset()
