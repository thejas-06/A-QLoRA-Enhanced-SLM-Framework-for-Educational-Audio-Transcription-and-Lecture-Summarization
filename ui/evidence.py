"""Timestamped transcript inspection without implying summary verification."""
import streamlit as st
import json
from pathlib import Path
from config import OUTPUTS_DIR


def render_audio_review() -> None:
    """Play original retained chunks; resolve history paths only inside recording storage."""
    manifest = st.session_state.get("audio_manifest")
    if not manifest:
        return
    root = (Path(OUTPUTS_DIR) / "recordings").resolve()
    path = Path(manifest).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        st.caption("The saved audio is no longer available on this device.")
        return
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        blocks = data["blocks"]
        if not blocks:
            return
        with st.expander("Listen to saved audio"):
            index = st.selectbox("Audio part", range(len(blocks)),
                format_func=lambda i: f"Part {i + 1} — {_timestamp(blocks[i]['start_sample'] / data['sample_rate'])}")
            audio = (path.parent / blocks[index]["file"]).resolve()
            if audio.is_relative_to(path.parent) and audio.is_file():
                st.audio(str(audio), format="audio/wav")
            st.caption("Original captured audio is stored locally. This lets you check recognition against the recording.")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        st.warning(f"Cannot read the saved audio: {exc}")


def _timestamp(seconds: float) -> str:
    """Format a recording offset without losing hours."""
    whole = int(seconds)
    hours, remaining = divmod(whole, 3600)
    minutes, seconds = divmod(remaining, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


def render_transcript() -> None:
    """Display searchable source passages or a legacy plain-text transcript."""
    render_audio_review()
    passages = st.session_state.get("transcript_segments", [])
    with st.expander("Transcript and source timestamps"):
        if not passages:
            st.text(st.session_state.get("transcript", ""))
            st.caption("This lecture has no saved timestamp metadata.")
            return
        st.caption("Timestamps locate transcript passages. Inspect attached summary sources separately; neither timestamps nor source links verify accuracy.")
        query = st.text_input("Find a term in this lecture", key="transcript_search")
        rows = [{"Passage": p["segment_id"], "Start": _timestamp(p["start"]),
                 "End": _timestamp(p["end"]), "Transcript": p["text"]}
                for p in passages if query.casefold() in p["text"].casefold()]
        st.dataframe(rows, hide_index=True, use_container_width=True)
