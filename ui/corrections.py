"""Append transcript corrections and regenerate notes from a durable draft."""
from copy import deepcopy
import streamlit as st
from ui.session import _get_repo


def render_corrections() -> None:
    lecture_id = st.session_state.get('current_lecture_id')
    if lecture_id is None:
        return
    revision = st.session_state.get('revision_metadata') or {}
    if revision.get('transcript_revision'):
        st.caption(f"Transcript revision {revision['transcript_revision']} · "
                   f"based on lecture #{st.session_state.get('source_lecture_id')}")
        parent_id = st.session_state.get('source_lecture_id')
        if parent_id and st.button('Open previous version'):
            st.session_state.pending_lecture_load = (parent_id, 'complete')
            st.rerun()
        with st.expander('Changes in this transcript revision'):
            if revision.get('correction_reason'):
                st.write(revision['correction_reason'])
            st.dataframe(revision.get('corrections', []), hide_index=True, use_container_width=True)
    with st.expander('Correct transcript and regenerate notes'):
        st.caption('Edit recognition mistakes after checking the audio. A new revision is saved; '
                   'the original transcript and notes remain in history. All notes are regenerated from the corrected text.')
        passages = st.session_state.get('transcript_segments') or []
        with st.form(f'correction_form_{lecture_id}'):
            if passages:
                edited = st.data_editor(deepcopy(passages), key=f'transcript_edit_{lecture_id}',
                    disabled=['segment_id', 'start', 'end'], num_rows='fixed',
                    column_order=['segment_id', 'start', 'end', 'text'],
                    column_config={'text': st.column_config.TextColumn('Transcript', width='large', required=True)},
                    hide_index=True, use_container_width=True)
                text = None
            else:
                st.caption('This older lecture has no source timestamps. Corrections will remain untimed.')
                edited = None
                text = st.text_area('Corrected transcript', value=st.session_state.transcript,
                                    height=240, key=f'transcript_edit_{lecture_id}')
            reason = st.text_input('Reason for correction (optional)', key=f'correction_reason_{lecture_id}')
            submitted = st.form_submit_button('Save corrections and regenerate', type='primary')
        if submitted:
            try:
                new_id = _get_repo().save_correction(lecture_id, segments=edited, transcript=text, reason=reason)
            except Exception as exc:
                st.error(f'Could not save corrections: {exc}')
                return
            # Load at the start of the next run, before any old editor/search widgets exist.
            st.session_state.pending_lecture_load = (new_id, 'processing')
            st.rerun()


def begin_regeneration() -> None:
    """Invalidate derived content; finish an existing draft or append a new generation."""
    draft = (st.session_state.get('revision_metadata') or {}).get('revision_status') == 'needs_summary'
    if not draft:
        st.session_state.source_lecture_id = st.session_state.get('current_lecture_id')
        st.session_state.current_lecture_id = None
    for key in ('summary', 'summary_error', 'source_notes', 'pdf_bytes', 'pdf_filename'):
        st.session_state[key] = None
    st.session_state.acknowledge_gaps = False
    st.session_state.stage = 'processing'
    st.rerun()
