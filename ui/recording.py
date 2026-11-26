"""Recording controls and live progress."""
import time
import streamlit as st

def render_recording() -> None:
    """Show recording indicator, live timer, pause/resume, and Stop button."""
    st.markdown("### 🔴 Recording in Progress")

    # Two-column layout: Stop + Pause/Resume
    col_stop, col_pause = st.columns(2)

    with col_stop:
        if st.button("⏹️ Stop Recording", use_container_width=True, type="primary"):
            elapsed = int(time.time() - st.session_state.recording_start)
            processor = st.session_state.processor
            with st.spinner("⏳ Finishing transcription of remaining audio..."):
                progress = st.progress(0.0, text="Stopping microphone and transcribing saved audio...")
                def update(status):
                    total = status.get("archived_seconds", 0)
                    done = status.get("processed_seconds", 0)
                    fraction = min(done / total, 1.0) if total else 0.0
                    progress.progress(fraction, text=f"Transcribed {done:.0f} seconds of audio")
                transcript = processor.stop(progress_callback=update)
                progress.empty()
            st.session_state.transcript_segments = [s.to_dict() for s in processor.segments]
            st.session_state.processing_errors = processor.status["errors"]
            st.session_state.capture_warnings = processor.status["warnings"]
            st.session_state.capture_diagnostics = processor.status["capture_diagnostics"]
            st.session_state.audio_manifest = processor.audio_manifest
            st.session_state.processing_timings = processor.timing_report
            st.session_state.audio_quality = processor.audio_quality
            st.session_state.transcript = transcript
            st.session_state.duration_seconds = elapsed
            st.session_state.processor = None
            st.session_state.stage = "processing"
            st.rerun()

    with col_pause:
        processor = st.session_state.get("processor")
        if processor:
            if processor.status["is_paused"]:
                if st.button("▶️ Resume", use_container_width=True):
                    processor.resume()
                    st.rerun()
            else:
                if st.button("⏸️ Pause", use_container_width=True):
                    processor.pause()
                    st.rerun()

    # Live status panel — timer + segment counts (auto-refreshes every 1s)
    _show_recording_status()


@st.fragment(run_every=1)
def _show_recording_status() -> None:
    """Display live timer and transcription progress."""
    processor = st.session_state.get("processor")
    start = st.session_state.get("recording_start")

    # Live timer
    if start:
        elapsed = int(time.time() - start)
        hours, remainder = divmod(elapsed, 3600)
        minutes, seconds = divmod(remainder, 60)
        timer_text = f"{hours:02d}:{minutes:02d}:{seconds:02d}"
        st.markdown(
            f"<div style='text-align:center; font-size:2.5rem; font-weight:700; "
            f"color:#ef4444; letter-spacing:2px; margin:8px 0;'>"
            f"⏱️ {timer_text}</div>",
            unsafe_allow_html=True,
        )

    if processor is None:
        return

    status = processor.status
    if status.get("deferred_transcription"):
        st.info("Audio is being saved. Transcription starts after Stop to reduce microphone dropouts.")
        st.caption(f"Saved locally: {status.get('archived_seconds', 0):.1f} seconds")

    # Paused banner
    if status["is_paused"]:
        st.warning(
            "⏸️ **Paused** — Audio is being discarded. "
            "Click **Resume** when the lecture content resumes."
        )

    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("📦 Audio parts captured", status["segments_recorded"])
    with col2:
        st.metric("✅ Windows transcribed", status["segments_transcribed"])
    with col3:
        st.metric("Audio queued", f"{status['pending_seconds']:.1f}s")

    if status["is_transcribing"]:
        st.info("🔄 Transcribing a segment in the background...")
    elif status["segments_transcribed"] > 0 and not status["is_paused"] and status["pending_seconds"] == 0:
        st.success("✅ All captured segments transcribed")

    if status["error"]:
        st.warning(f"⚠️ {status['error']}")
    for warning in status["warnings"]:
        st.warning(warning)

    # Real-time transcript preview — shows latest transcribed text
    preview = processor.partial_transcript
    if preview:
        st.markdown("##### 📝 Live Preview")
        display = preview[-300:] if len(preview) > 300 else preview
        st.caption(f"...{display}" if len(preview) > 300 else display)

