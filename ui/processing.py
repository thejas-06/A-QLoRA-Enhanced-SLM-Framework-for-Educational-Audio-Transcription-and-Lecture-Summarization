"""Summary generation with retryable failures and explicit incomplete-audio review."""
from dataclasses import asdict
import time
import streamlit as st
from config import OLLAMA_MODEL, LLM_MAP_OUTPUT_TOKENS
from core.summarizer import summarize_transcript
from core.transcriber import release_model
from core.llm_client import unload_model, generation_profile
from core.prompts import PROMPT_REVISION
from core.revisions import source_hash
from core.source_notes import SOURCE_NOTES_REVISION, OUTPUT_TOKENS, SOURCE_BYTES
from core.capture_health import capture_issues
from ui.session import _get_repo, _reset_session


def _on_progress(current: int, total: int, message: str) -> None:
    """Update the active summary progress display."""
    st.session_state["_progress_bar"].progress(min(current / max(total, 1), 1.0), text=message)


def render_processing() -> None:
    """Keep transcripts available when summarization or persistence fails."""
    transcript = st.session_state.get("transcript") or ""
    if not transcript.strip():
        st.warning("No usable transcript was produced. Review the errors and saved audio before recording again.")
        for error in st.session_state.get("processing_errors", []):
            st.error(error)
        from ui.evidence import render_audio_review
        render_audio_review()
        if st.button("Start again"):
            _reset_session()
            st.rerun()
        return
    errors, warnings = capture_issues(st.session_state.get("processing_errors", []),
                                      st.session_state.get("capture_warnings", []))
    if errors:
        st.warning("This transcript may be incomplete:\n\n" + "\n\n".join(errors))
    for warning in warnings:
        st.warning(warning)
    if errors or warnings:
        from ui.evidence import render_transcript
        render_transcript()
        if not st.checkbox("Generate notes from the available transcript", key="acknowledge_gaps"):
            return
    failure = st.session_state.get("summary_error")
    if failure:
        st.error(failure)
        st.download_button("Save transcript", transcript, "transcript.txt", "text/plain")
        if st.session_state.get('current_lecture_id') and st.button('Review saved correction'):
            st.session_state.summary_error = None
            st.session_state.stage = 'complete'
            st.rerun()
        if not st.button("Retry summary", type="primary"):
            return
        st.session_state.summary_error = None
    if st.session_state.get("summary") is None:
        with st.status("Generating summary...", expanded=True) as status:
            st.write(f"Transcript ready — {len(transcript.split())} words")
            st.session_state["_progress_bar"] = st.progress(0)
            model = st.session_state.get("llm_model", OLLAMA_MODEL)
            timings = dict(st.session_state.get("processing_timings") or {})
            try:
                st.session_state.source_notes = None
                def keep_evidence(document):
                    st.session_state.source_notes = document
                started = time.perf_counter()
                release_model()
                timings['asr_release_seconds'] = round(time.perf_counter() - started, 3)
                started = time.perf_counter()
                st.session_state.summary = summarize_transcript(
                    transcript, progress_callback=_on_progress, model=model,
                    segments=st.session_state.get('transcript_segments'), evidence_callback=keep_evidence, resume=True)
                timings['summary_seconds'] = round(time.perf_counter() - started, 3)
                st.session_state.summary_model = model
                st.session_state.summary_generation_profile = {
                    **generation_profile(model), "map_options": {"num_predict": LLM_MAP_OUTPUT_TOKENS}}
                st.session_state.summary_prompt_revision = PROMPT_REVISION
                if st.session_state.source_notes:
                    st.session_state.summary_prompt_revision = SOURCE_NOTES_REVISION
                    st.session_state.summary_generation_profile['options']['num_predict'] = OUTPUT_TOKENS
                    st.session_state.summary_generation_profile.pop('map_options', None)
                    st.session_state.summary_generation_profile.update(mode='lecture_notes',
                        token_budget_method=st.session_state.source_notes.get('token_budget_method'))
            except RuntimeError as exc:
                st.session_state.summary_error = str(exc)
                status.update(label="Summary needs a retry", state="error")
                st.rerun()
            finally:
                started = time.perf_counter()
                unload_model(model)
                timings['llm_unload_seconds'] = round(time.perf_counter() - started, 3)
                st.session_state.processing_timings = timings
            status.update(label="Summary generated", state="complete")
    if not _auto_save_lecture():
        st.error(st.session_state.save_error)
        st.download_button("Save generated summary", st.session_state.summary, "summary.txt")
        if st.button("Retry saving"):
            st.rerun()
        return
    st.session_state.stage = "complete"
    st.rerun()


def _auto_save_lecture() -> bool:
    """Persist evidence and metadata once, reporting failures in the interface."""
    pending = (st.session_state.get('revision_metadata') or {}).get('revision_status') == 'needs_summary'
    if st.session_state.get("current_lecture_id") is not None and not pending:
        return True
    quality = st.session_state.get("audio_quality")
    metadata = {**(st.session_state.get('revision_metadata') or {}),
                "model": st.session_state.get("summary_model"),
                'source_notes': st.session_state.get('source_notes'),
                "processing_timings": st.session_state.get("processing_timings", {}),
                "audio_manifest": st.session_state.get("audio_manifest"),
                "asr_settings": st.session_state.get("asr_settings"),
                "generation_profile": st.session_state.get("summary_generation_profile"),
                "prompt_revision": st.session_state.get("summary_prompt_revision"),
                "source_lecture_id": st.session_state.get("source_lecture_id"),
                "processing_errors": st.session_state.get("processing_errors", []),
                "capture_warnings": st.session_state.get("capture_warnings", []),
                "capture_diagnostics": st.session_state.get("capture_diagnostics", {}),
                "audio_quality": asdict(quality) if quality else None}
    try:
        if pending and st.session_state.get('current_lecture_id') is not None:
            _get_repo().complete_correction(st.session_state.current_lecture_id, st.session_state.summary,
                metadata, source_hash(st.session_state.transcript, st.session_state.get('transcript_segments', [])))
            st.session_state.revision_metadata['revision_status'] = 'complete'
        else:
            st.session_state.current_lecture_id = _get_repo().save(
                transcript=st.session_state.transcript, summary=st.session_state.summary,
                subject=st.session_state.get("subject", ""),
                duration_seconds=st.session_state.get("duration_seconds", 0),
                segments=st.session_state.get("transcript_segments", []), metadata=metadata)
        st.session_state.save_error = None
        return True
    except Exception as exc:
        st.session_state.save_error = f"Could not save this lecture: {exc}"
        return False
