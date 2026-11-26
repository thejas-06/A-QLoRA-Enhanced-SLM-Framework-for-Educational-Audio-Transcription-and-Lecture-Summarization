"""Session lifecycle shared by the recorder and lecture library."""
import streamlit as st
from core.database import LectureRepository


def _get_repo() -> LectureRepository:
    """Return the current session's repository."""
    return st.session_state.repo


def _reset_session() -> None:
    """Finish active capture and clear all lecture-specific presentation state."""
    processor = st.session_state.get("processor")
    if processor:
        processor.stop()
    for key, value in {
        "stage": "idle", "processor": None, "transcript": None, "summary": None,
        "pdf_bytes": None, "pdf_filename": None, "recording_start": None,
        "duration_seconds": 0, "current_lecture_id": None, "audio_quality": None,
        "transcript_segments": [], "processing_errors": [], "summary_error": None,
        "save_error": None, "summary_model": None, "acknowledge_gaps": False,
        "transcript_search": "",
        "capture_warnings": [], "capture_diagnostics": {},
        "source_lecture_id": None,
        "audio_manifest": None, "asr_settings": None,
        "processing_timings": {},
        "summary_generation_profile": None, "summary_prompt_revision": None,
        "source_notes": None, "revision_metadata": {},
    }.items():
        st.session_state[key] = value
