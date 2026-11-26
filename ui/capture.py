"""Lecture capture entry points."""
import os
import tempfile
import time
from functools import partial
import streamlit as st
import sounddevice as sd
from core.audio_recorder import AudioRecorder
from core.transcriber import transcribe_segments
from config import WHISPER_MODEL_SIZE, WHISPER_BEAM_SIZE, WHISPER_WORD_TIMESTAMPS
from core.background_processor import BackgroundProcessor
from core.file_processor import process_audio_file_detailed
from core.transcript import transcript_text
from ui.session import _reset_session

def render_idle() -> None:
    """Show subject input, start button, and instructions."""
    st.markdown("### 🎙️ Capture a Lecture")

    st.session_state.subject = st.text_input(
        "📚 Subject / Course Name",
        value=st.session_state.get("subject", ""),
        placeholder="e.g. Data Structures, DBMS, Operating Systems",
    )
    
    tab1, tab2 = st.tabs(["🔴 Live Recording", "📁 Upload Audio"])
    language = st.selectbox("Spoken language", ["en", None, "hi", "ta", "te"],
        format_func=lambda code: {"en": "English", None: "Auto-detect / mixed languages",
                                 "hi": "Hindi", "ta": "Tamil", "te": "Telugu"}[code])
    hotwords = st.text_input("Course vocabulary (optional)",
        help="Comma-separated names actually expected in this lecture, such as QLoRA, LoRA, Whisper. Hints can bias recognition; leave blank for general lectures.")
    accurate = st.checkbox("Detailed speech decoding (slower)", value=False,
        help="Uses five decoding candidates and word alignment. The default uses three candidates and passage timestamps to reduce waiting on this laptop.")
    beam_size, word_timestamps = (5, True) if accurate else (WHISPER_BEAM_SIZE, WHISPER_WORD_TIMESTAMPS)
    
    with tab1:
        st.markdown(
            "Click the button below and speak clearly into your microphone. "
            "The recommended mode saves audio while you speak and transcribes after Stop, "
            "keeping Whisper's CPU work away from microphone capture."
        )
        live = st.checkbox("Live transcription (more CPU use)", value=False)
        keep_audio = st.checkbox("Keep audio locally for playback and review", value=True,
            help="Stored in outputs/recordings, about 230 MB per hour. Turn off to delete temporary audio after transcription.")
        try:
            devices = {i: d['name'] for i, d in enumerate(sd.query_devices()) if d['max_input_channels'] > 0}
            device = st.selectbox("Microphone", [None, *devices],
                format_func=lambda i: "System default microphone" if i is None else f"{i}: {devices[i]}")
        except Exception:
            device = None

        if st.button("🎙️ Start Recording", use_container_width=True, type="primary"):
            try:
                _reset_session()
                processor = BackgroundProcessor(recorder=AudioRecorder(device=device),
                    transcriber=partial(transcribe_segments, language=language, hotwords=hotwords,
                                        beam_size=beam_size, word_timestamps=word_timestamps),
                    defer_transcription=not live, keep_audio=keep_audio)
                processor.start()
                st.session_state.processor = processor
                st.session_state.asr_settings = {"model": WHISPER_MODEL_SIZE, "language": language,
                    "hotwords": hotwords, "capture_first": not live, "device": device,
                    "beam_size": beam_size, "word_timestamps": word_timestamps,
                    "condition_on_previous_text": False}
                st.session_state.recording_start = time.time()
                st.session_state.stage = "recording"
                st.rerun()
            except RuntimeError as exc:
                st.error(f"❌ {exc}")

    with tab2:
        st.markdown("Upload a pre-recorded lecture (MP3, WAV, M4A, etc.)")
        uploaded_file = st.file_uploader("Choose an audio file", type=["mp3", "wav", "m4a", "aac", "ogg", "flac"])
        
        if uploaded_file is not None:
            if st.button("▶️ Process Audio File", use_container_width=True, type="primary"):
                _reset_session()
                # Save uploaded file to a temporary file
                with tempfile.NamedTemporaryFile(delete=False, suffix=f".{uploaded_file.name.split('.')[-1]}") as tmp:
                    tmp.write(uploaded_file.getvalue())
                    tmp_path = tmp.name
                
                try:
                    # Provide a progress bar for UI responsiveness
                    progress_bar = st.progress(0.0, text="Transcribing audio...")
                    def _update_progress(p: float) -> None:
                        progress_bar.progress(p, text=f"Transcribing audio... {int(p*100)}%")
                    
                    started = time.perf_counter()
                    segments, quality_report = process_audio_file_detailed(tmp_path, _update_progress,
                                                                          language=language, hotwords=hotwords,
                                                                          beam_size=beam_size, word_timestamps=word_timestamps)
                    st.session_state.processing_timings = {'asr_seconds': round(time.perf_counter() - started, 3)}
                    transcript = transcript_text(segments)
                    st.session_state.transcript_segments = [s.to_dict() for s in segments]
                    st.session_state.asr_settings = {"model": WHISPER_MODEL_SIZE, "language": language,
                        "hotwords": hotwords, "beam_size": beam_size, "word_timestamps": word_timestamps,
                        "condition_on_previous_text": False, "source": "upload"}
                    
                    # Store results in session state
                    st.session_state.audio_quality = quality_report
                    st.session_state.transcript = transcript
                    st.session_state.duration_seconds = int(quality_report.duration_seconds)
                    st.session_state.stage = "processing"
                    st.rerun()
                except Exception as exc:
                    st.error(f"❌ Failed to process file: {exc}")
                finally:
                    # Clean up temporary file
                    if os.path.exists(tmp_path):
                        os.remove(tmp_path)

