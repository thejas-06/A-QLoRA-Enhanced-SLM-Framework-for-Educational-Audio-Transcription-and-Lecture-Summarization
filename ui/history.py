"""Model settings and saved lecture navigation."""
from datetime import datetime
import streamlit as st
from config import OLLAMA_MODEL, OLLAMA_MODELS
from core.audio_analyzer import AudioQualityReport
from ui.session import _get_repo, _reset_session

def render_sidebar_settings() -> None:
    """Show settings like model selection in the sidebar."""
    st.sidebar.markdown("### ⚙️ Engine Settings")
    selected_model = st.sidebar.selectbox(
        "Summarization Model",
        options=list(dict.fromkeys([OLLAMA_MODEL, *OLLAMA_MODELS])),
        disabled=st.session_state.get("stage") == "recording",
        index=0,
        format_func=lambda name: (name + " (recommended)" if name == "gemma4:e2b-it-q4_K_M" else
                                  name + " (experimental)" if name == "lecture-gemma2-qlora" else name),
        help=("Gemma4 E2B was selected in local laptop tests. Always review unclear technical names against the transcript. "
              "lecture-gemma2-qlora is the experimental merged Gemma 2 adapter. "
              "lecture-summarizer-custom is the legacy prompt-only Gemma 3 alias.")
    )
    st.session_state.llm_model = selected_model
    if selected_model == "lecture-gemma2-qlora":
        st.sidebar.warning("This custom model invented technical definitions in a real recording test. "
                           "Gemma4 E2B is the recommended default; verify technical claims against the transcript.")
    st.sidebar.divider()


def render_sidebar_history() -> None:
    """Show past lectures in the sidebar with click-to-view."""
    repo = _get_repo()
    lectures = repo.get_all()

    if not lectures:
        st.sidebar.caption("No lectures recorded yet.")
        return

    st.sidebar.markdown("### 📚 Past Lectures")

    for lecture in lectures[:15]:  # Show last 15
        label = _format_sidebar_label(lecture)
        if st.sidebar.button(label, key=f"hist_{lecture['id']}", use_container_width=True,
                             disabled=st.session_state.get("stage") in ("recording", "processing")):
            _load_lecture(lecture["id"])

    # Stats footer
    stats = repo.get_stats()
    total_hrs = stats["total_seconds"] / 3600
    st.sidebar.divider()
    st.sidebar.caption(
        f"📊 {stats['total_lectures']} lectures · {total_hrs:.1f} hrs recorded"
    )


def _format_sidebar_label(lecture: dict) -> str:
    """Build a compact label for a sidebar history entry."""
    subject = lecture.get("subject", "").strip()
    created = lecture.get("created_at", "")

    # Parse and format the date compactly
    try:
        dt = datetime.strptime(created, "%Y-%m-%d %H:%M:%S")
        date_str = dt.strftime("%b %d, %I:%M %p")
    except (ValueError, TypeError):
        date_str = created[:16] if created else "Unknown"

    if subject:
        return f"📖 {subject} — {date_str}"
    return f"📖 {date_str}"


def _load_lecture(lecture_id: int, stage: str = 'complete') -> None:
    """Load a past lecture from the database into session state."""
    repo = _get_repo()
    lecture = repo.get_by_id(lecture_id)
    if lecture is None:
        st.sidebar.error("Lecture not found.")
        return

    _reset_session()
    st.session_state.transcript_segments = lecture["segments"]
    metadata = lecture["metadata"]
    st.session_state.processing_errors = metadata.get("processing_errors", [])
    st.session_state.capture_warnings = metadata.get("capture_warnings", [])
    st.session_state.capture_diagnostics = metadata.get("capture_diagnostics", {})
    quality = metadata.get("audio_quality")
    st.session_state.audio_quality = AudioQualityReport(**quality) if quality else None
    st.session_state.summary_model = metadata.get("model")
    st.session_state.audio_manifest = metadata.get("audio_manifest")
    st.session_state.asr_settings = metadata.get("asr_settings")
    st.session_state.processing_timings = metadata.get("processing_timings", {})
    st.session_state.summary_generation_profile = metadata.get("generation_profile")
    st.session_state.summary_prompt_revision = metadata.get("prompt_revision")
    st.session_state.source_lecture_id = metadata.get("source_lecture_id")
    st.session_state.source_notes = metadata.get('source_notes')
    st.session_state.revision_metadata = {k: metadata[k] for k in (
        'root_lecture_id', 'transcript_revision', 'revision_status', 'correction_reason',
        'corrections', 'source_hash', 'corrected_by') if k in metadata}
    st.session_state.transcript = lecture["transcript"]
    st.session_state.summary = lecture["summary"] or None
    st.session_state.subject = lecture.get("subject", "")
    st.session_state.duration_seconds = lecture.get("duration_seconds", 0)
    st.session_state.current_lecture_id = lecture_id
    st.session_state.pdf_bytes = None
    st.session_state.pdf_filename = None
    st.session_state.stage = stage
    st.rerun()

