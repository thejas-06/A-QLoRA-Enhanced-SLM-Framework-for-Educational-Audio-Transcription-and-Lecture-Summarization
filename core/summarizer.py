"""Map-Reduce summarization pipeline using Ollama LLM."""

from __future__ import annotations

from typing import Callable
import logging

from core.text_chunker import chunk_text
from core.llm_client import query_llm
from core.summary_format import format_summary
from core.token_budget import TokenBudget
from config import MAP_PROMPT_TEMPLATE, REDUCE_PROMPT_TEMPLATE, MIN_TRANSCRIPT_WORDS, LLM_MAP_OUTPUT_TOKENS

# Type alias for the optional UI progress callback
ProgressCallback = Callable[[int, int, str], None] | None

# Signal the MAP phase returns when there's no real lecture content
_NO_CONTENT_SIGNAL = "NO_LECTURE_CONTENT"


def extract_key_points(chunk: str, chunk_index: int, total_chunks: int, model: str | None = None) -> str:
    """MAP phase: extract bullet-point key concepts from one transcript chunk."""
    prompt = MAP_PROMPT_TEMPLATE.format(chunk=chunk)

    try:
        return query_llm(prompt, model=model, options={"num_predict": LLM_MAP_OUTPUT_TOKENS}, budget=TokenBudget(model))
    except RuntimeError as exc:
        raise RuntimeError(
            f"Failed to extract key points from chunk {chunk_index}: {exc}"
        ) from exc


def create_final_summary(key_points: list[str], model: str | None = None) -> str:
    """REDUCE phase: combine all extracted key points into one student summary."""
    budget = TokenBudget(model)
    def make_prompt(items):
        return REDUCE_PROMPT_TEMPLATE.format(all_mini_summaries='\n\n'.join(items))
    try:
        current = list(key_points)
        while not budget.fits(make_prompt(current), 600):
            groups = budget.groups(current, make_prompt, 600)
            if len(groups) >= len(current):
                raise RuntimeError('Intermediate notes cannot be combined within the context budget.')
            current = [query_llm(make_prompt(group), model=model, budget=budget) for group in groups]
        return format_summary(query_llm(make_prompt(current), model=model, budget=budget))
    except RuntimeError as exc:
        raise RuntimeError(
            f"Failed to generate the final summary: {exc}"
        ) from exc


def summarize_transcript(
    transcript: str,
    progress_callback: ProgressCallback = None,
    model: str | None = None,
    segments: list[dict] | None = None,
    evidence_callback: Callable | None = None,
    resume: bool = False,
) -> str:
    """Full pipeline: chunk the transcript, map each chunk, reduce into summary."""
    # Guard: reject transcripts that are too short to contain real content
    word_count = len(transcript.split())
    if word_count < MIN_TRANSCRIPT_WORDS:
        return (
            "⚠️ The transcript is too short ({} words). "
            "This likely means the recording was too brief or mostly silence. "
            "Please try recording a longer lecture segment.".format(word_count)
        )

    if segments:
        from core.source_notes import generate_source_notes, render_source_notes
        document = generate_source_notes(transcript, segments, model=model, progress=progress_callback, resume=resume)
        if evidence_callback:
            evidence_callback(document)
        return render_source_notes(document)

    budget = TokenBudget(model)
    chunks = []
    for chunk in chunk_text(transcript):
        words = chunk.split()
        start = 0
        while start < len(words):
            low, high = start + 1, len(words)
            while low < high:
                mid = (low + high + 1) // 2
                if budget.fits(MAP_PROMPT_TEMPLATE.format(chunk=' '.join(words[start:mid])), LLM_MAP_OUTPUT_TOKENS):
                    low = mid
                else:
                    high = mid - 1
            piece = ' '.join(words[start:low])
            budget.require(MAP_PROMPT_TEMPLATE.format(chunk=piece), LLM_MAP_OUTPUT_TOKENS)
            chunks.append(piece)
            start = low
    total = len(chunks)

    def _report(step: int, total_steps: int, message: str) -> None:
        """Send progress to UI callback and always log to terminal."""
        if progress_callback:
            progress_callback(step, total_steps, message)
        logging.getLogger(__name__).info(message)

    _report(0, 2, f"📦 Transcript split into {total} chunk(s).")

    # Single-chunk shortcut: skip MAP, send directly to REDUCE.
    # Saves one full LLM call (~1.5-2 min on CPU).
    if total == 1:
        _report(1, 2, "🔗 Generating summary (single chunk — no MAP needed)...")
        return create_final_summary([chunks[0]], model=model)

    # MAP — extract key points from each chunk sequentially
    total_steps = total + 1
    key_points: list[str] = []
    for index, chunk in enumerate(chunks, start=1):
        _report(index, total_steps, f"📍 Processing chunk {index}/{total}...")
        points = extract_key_points(chunk, index, total, model=model)
        key_points.append(points)

    # REDUCE — merge all key points into one summary
    _report(total_steps, total_steps, "🔗 Generating final summary...")
    summary = create_final_summary(key_points, model=model)

    return summary
