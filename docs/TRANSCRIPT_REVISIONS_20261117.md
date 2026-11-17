# Transcript corrections and source-linked notes — 17 November 2026

## Using the feature

Open a saved lecture and expand **Correct transcript and regenerate notes**. Edit transcript text, optionally explain the correction, and select **Save corrections and regenerate**. Passage IDs, order and timestamps cannot change. Older lectures without passages have a plain-text editor; timestamps are never invented.

A new correction draft is saved before inference. The original lecture remains unchanged. A draft contains no old summary or old source references. If generation fails, corrected text remains in SQLite; reopen it from history or select **Review saved correction**. Retrying completes that draft instead of creating another copy. **Open previous version** navigates to its parent.

Each revision records the immediate parent, root lecture, revision number, reason, before/after changes and a hash of its transcript and passages. Completing a draft requires a matching hash and pending status. A stale response cannot overwrite a completed correction. All notes are regenerated; regeneration of only affected sections is not implemented.

New notes from timestamped passages have point IDs and attached excerpts. **Inspect sources for a summary point** shows the quote, full passage and time range. Original audio remains available in the existing playback panel. PDF/Telegram summary text includes a source appendix. Sharing remains an explicit user action.

## Meaning and limits of source attachment

The model returns structured points containing passage IDs and quotes. Code checks that each passage was supplied to that generation call and that its quotation occurs in the passage, allowing whitespace normalization. Unknown IDs and altered or invented quotations are excluded. Points with missing or rejected evidence are labeled **needs review**, including in export text.

**Source attached is not a correctness verdict.** A matching quote can be misinterpreted, omit qualifications or come from inaccurate speech recognition. The interface states this distinction. No confidence percentage or automatic teacher-verification label is shown. The takeaway reuses an existing point rather than introducing an uncited claim.

Structured output uses the installed model's schema-format support, documented in [Ollama structured outputs](https://docs.ollama.com/capabilities/structured-outputs). Application checks supplement the schema; JSON validity alone does not establish accuracy.

## Processing boundaries

- Timestamped transcripts use source-linked notes. Legacy plain text retains the previous summarizer because passage alignment is unavailable.
- Requests contain at most 4,500 UTF-8 bytes of serialized passages and allow 1,600 output tokens. The existing context setting remains. This byte bound is not exact token counting for every language.
- Larger transcripts produce ordered section notes. They are not concatenated into one unbounded final generation request. Oversized passages are split while retaining original IDs and time ranges.
- Topic-aware hierarchical synthesis and global reconciliation of corrections across sections remain unfinished. Later section notes may correct earlier statements; the output says so. Hour-long lecture performance is not validated.
- Exact generation options and timings are retained. Quoting evidence adds output work; this milestone does not claim a speed improvement.
- Capture-health warnings remain. Editing text does not claim to restore missing audio.

## Real local-model checks

Three text-only checks used the production path and the existing Gemma4 E2B model, with thinking disabled. No microphone, training, model download or lecture-history modification was used.

| Case | Time | Observed result |
| --- | ---: | --- |
| Original alias transcript | 65.907 s | Seven points with matching excerpts; still copied garbled phrases and chose a poor takeaway. Not an accurate final study guide. |
| Reviewed alias fixture | 23.583 s | Preserved single-word/multiword rules, optional AS and the example; omitted the final example's cut-off limitation. |
| Assignment/deadline fixture | 21.433 s | Retained Asha/Ravi responsibilities, Monday 10 AM replacing Friday, Meena's reviewer-only role and unassigned deployment. |

The reviewed alias fixture is constructed clean input, not an independently verified transcription of the original audio. These checks demonstrate working generation and inspectable references, not a general accuracy score or a controlled comparison against the previous summarizer. The noisy original still needs correction.

Exact inputs, outputs, references, source hashes and timings: `outputs/validation/source_notes_20261117/acceptance.json`. Reproducible runner: `ml_pipeline/source_notes_acceptance.py`.

## Verification

**79 automated tests passed.** Coverage includes durable corrections, immutable original text/timestamps, revision chains, failure/retry/reopening, stale-response rejection, invented IDs, altered quotations, source mismatch, truncated output, bounded batching, and editor/source-inspection integration. Final log: `outputs/validation/evidence_revision_tests.log`.

Tests used temporary databases; existing user lectures were not edited. Production-file backups: `outputs/backups/evidence_revision_20261117/`.
