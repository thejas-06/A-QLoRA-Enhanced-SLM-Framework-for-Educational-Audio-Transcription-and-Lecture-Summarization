"""Lecture results and explicit export actions."""
import os
import streamlit as st
from ui.session import _reset_session
from ui.evidence import render_transcript
from core.capture_health import capture_issues
from core.summary_format import format_summary
from ui.corrections import render_corrections, begin_regeneration
from ui.source_notes import render_sources

def render_complete() -> None:
    """Display the summary card, transcript expander, and action buttons."""
    st.markdown("### 📋 Lecture Summary")

    # Subject + duration + audio quality badges
    subject = st.session_state.get("subject", "")
    duration = st.session_state.get("duration_seconds", 0)
    quality = st.session_state.get("audio_quality")

    meta_parts = []
    if subject:
        meta_parts.append(f"📚 **{subject}**")
    if duration:
        mins, secs = divmod(duration, 60)
        meta_parts.append(f"⏱️ {mins}m {secs}s")
    if quality:
        grade_emoji = {"Good": "🟢", "Fair": "🟡", "Poor": "🔴"}.get(quality.grade, "⚪")
        meta_parts.append(f"{grade_emoji} Audio: {quality.grade}")
    if meta_parts:
        st.caption(" · ".join(meta_parts))

    timings = st.session_state.get("processing_timings") or {}
    if timings:
        with st.expander("Processing time"):
            if 'asr_seconds' in timings:
                st.write(f"Audio to text: {timings['asr_seconds']:.1f} seconds")
            if 'summary_seconds' in timings:
                st.write(f"Summary generation: {timings['summary_seconds']:.1f} seconds")

    # Audio quality detail (expandable)
    if quality and quality.grade != "Unknown":
        with st.expander(f"🎤 Audio Quality Report — {quality.grade}"):
            qc1, qc2, qc3 = st.columns(3)
            with qc1:
                st.metric("Silence Ratio", f"{quality.silence_ratio:.0%}")
            with qc2:
                st.metric("RMS Energy", f"{quality.rms_energy:.4f}")
            with qc3:
                st.metric("Peak Amplitude", f"{quality.peak_amplitude:.4f}")
            st.caption("Recorded audio levels look good. This does not verify transcript accuracy "
                       "or recording completeness." if quality.grade == "Good" else quality.detail)

    errors, warnings = capture_issues(st.session_state.get("processing_errors", []),
                                      st.session_state.get("capture_warnings", []))
    if errors:
        st.warning("Recording or transcription errors were reported. Review the affected audio ranges.\n\n"
                   + "\n\n".join(errors))
    for warning in warnings:
        st.warning(warning)

    if st.session_state.summary:
        with st.container(border=True):
            document = st.session_state.get('source_notes')
            if document and 'overview_ids' in document:
                from ui.source_notes import render_guide
                render_guide(document)
            elif document:
                from core.source_notes import render_source_notes
                st.markdown(render_source_notes(document, include_sources=False))
            else:
                st.markdown(format_summary(st.session_state.summary))
            st.caption("AI-generated notes: check technical names, definitions, and task assignments against the transcript.")
        render_sources()
    else:
        st.info('Corrected transcript saved. Generate notes when you are ready; the original is still in history.')

    if st.session_state.transcript:
        render_transcript()
        render_corrections()
        if st.button("Regenerate from this transcript", help="Uses the selected model and saves a new lecture entry; the original is kept."):
            begin_regeneration()

    st.divider()

    if st.session_state.summary:
        col1, col2 = st.columns(2)
        with col1:
            _render_pdf_button()
        with col2:
            _render_telegram_button()

    st.divider()

    if st.button("🔄 Start New Recording", use_container_width=True, on_click=_reset_session):
        st.rerun()


def _render_pdf_button() -> None:
    """Generate and offer PDF download of the current summary."""
    from export.pdf_exporter import generate_summary_pdf

    if "pdf_bytes" not in st.session_state or st.session_state.pdf_bytes is None:
        try:
            filepath = generate_summary_pdf(st.session_state.summary)
            with open(filepath, "rb") as f:
                st.session_state.pdf_bytes = f.read()
            st.session_state.pdf_filename = os.path.basename(filepath)
        except RuntimeError as exc:
            st.error(f"❌ {exc}")
            return

    st.download_button(
        label="📄 Download PDF",
        data=st.session_state.pdf_bytes,
        file_name=st.session_state.pdf_filename,
        mime="application/pdf",
        use_container_width=True,
    )


def _render_telegram_button() -> None:
    """Send the summary to the configured Telegram group."""
    if st.button("📨 Send to Telegram", use_container_width=True):
        from export.telegram_sender import send_summary

        with st.spinner("📤 Sending to Telegram..."):
            subject = st.session_state.get("subject", "")
            success, message = send_summary(st.session_state.summary, subject)

        if success:
            st.success(message)
        else:
            st.error(f"❌ {message}")

