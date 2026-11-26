"""Streamlit entry point — page setup, navigation, and routing."""

import os

import streamlit as st

from config import load_env, APP_TITLE, APP_SUBTITLE, OLLAMA_MODEL
from core.health import check_all
from core.database import LectureRepository
from ui.components import (
    render_idle,
    render_recording,
    render_processing,
    render_complete,
    render_sidebar_settings,
    render_sidebar_history,
)
from ui.dashboard import render_dashboard

# Load .env before any config values that depend on environment variables
load_env()

# Map each session stage to its render function
_STAGE_RENDERERS = {
    "idle": render_idle,
    "recording": render_recording,
    "processing": render_processing,
    "complete": render_complete,
}


def _init_session_state() -> None:
    """Set default values for all session state keys."""
    defaults = {
        "stage": "idle",
        "processor": None,
        "transcript": None,
        "summary": None,
        "subject": "",
        "recording_start": None,
        "duration_seconds": 0,
        "pdf_bytes": None,
        "pdf_filename": None,
        "current_lecture_id": None,
        "audio_quality": None,
        "transcript_segments": [],
        "processing_errors": [],
        "summary_error": None,
        "summary_model": None,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value

    # Initialize the database repository once per session
    if "repo" not in st.session_state:
        st.session_state.repo = LectureRepository()


def _load_css() -> None:
    """Inject the custom dark navy theme into the page."""
    css_path = os.path.join(os.path.dirname(__file__), "ui", "styles", "theme.css")
    try:
        with open(css_path) as f:
            st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)
    except FileNotFoundError:
        pass


def _render_sidebar() -> str:
    """Render sidebar: page selector + lecture history. Return selected page."""
    page = st.sidebar.radio(
        "Navigate",
        ["🎙️ Recorder", "📊 Analytics"],
        label_visibility="collapsed",
        disabled=st.session_state.stage in ("recording", "processing"),
    )

    st.sidebar.divider()
    render_sidebar_settings()
    render_sidebar_history()

    return page


def _render_header() -> None:
    """Display the app title and system status panel."""
    st.markdown(f"# {APP_TITLE}")
    st.caption(APP_SUBTITLE)

    # System status panel — check all components
    system = check_all(st.session_state.get("llm_model", OLLAMA_MODEL))
    cols = st.columns(len(system.components))
    for col, comp in zip(cols, system.components):
        icon = "✅" if comp.ok else "❌"
        with col:
            st.markdown(
                f"<div style='text-align:center; padding:4px 0;'>"
                f"<span style='font-size:1.1rem;'>{icon}</span> "
                f"<b>{comp.name}</b><br>"
                f"<span style='font-size:0.75rem; opacity:0.7;'>{comp.detail}</span>"
                f"</div>",
                unsafe_allow_html=True,
            )

    # Only block the app if Ollama (the LLM) is down
    ollama = system.components[0]
    if not ollama.ok:
        st.warning("The selected AI model is unavailable. Start Ollama and check the model. "
                   "Recording, saved lectures, and transcript inspection remain available.")

    st.divider()


def main() -> None:
    """Configure the page, render sidebar, and route to the active page."""
    st.set_page_config(
        page_title="AI-Powered Academic Intelligence System",
        page_icon="🎓",
        layout="centered",
    )

    _load_css()
    _init_session_state()
    pending = st.session_state.pop('pending_lecture_load', None)
    if pending:
        from ui.history import _load_lecture
        _load_lecture(pending[0], stage=pending[1])

    # Sidebar — page navigation + lecture history
    page = _render_sidebar()

    if page == "📊 Analytics":
        render_dashboard()
    else:
        # Recorder page — header + stage routing
        _render_header()
        renderer = _STAGE_RENDERERS[st.session_state.stage]
        renderer()


if __name__ == "__main__":
    main()
