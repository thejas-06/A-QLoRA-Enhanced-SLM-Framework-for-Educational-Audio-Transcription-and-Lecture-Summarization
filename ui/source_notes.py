"""Inspect the exact excerpts attached to a generated point, without implying verification."""
import streamlit as st
from core.revisions import source_hash
from core.source_notes import timestamp


def render_guide(document):
    """Overview first; detailed topics and task provenance remain inspectable."""
    points = [p for s in document['sections'] for p in s['points']]
    by_id = {p['claim_id']: p for p in points}
    overview, topics, assignments = st.tabs(['Overview', 'Topic notes', 'Assignments'])
    def write_point(point):
        suffix = ' — needs review' if point['status'] == 'needs_review' or point.get('conflicts_with') else ''
        st.markdown(f"- **{point['claim_id']}** · {point['text']}{suffix}")
    with overview:
        for sid in document['overview_ids']:
            write_point(by_id[sid])
        if not document['overview_ids']:
            st.info('No clear educational points were extracted. Review the transcript.')
        for uncertainty in document.get('uncertainties', []):
            st.warning(uncertainty)
    with topics:
        for section in document['sections']:
            with st.expander(f"{section['topic']} · {timestamp(section['start'])}–{timestamp(section['end'])}"):
                for point in section['points']:
                    st.caption(point.get('kind', 'explanation').capitalize())
                    write_point(point)
        if document.get('updates'):
            st.caption('Later corrections were identified by the model. Check both source statements.')
            for update in document['updates']:
                st.write(f"{update['earlier_id']} → {update['later_id']}")
    with assignments:
        if document['assignments']:
            st.dataframe([{'Task': a['task'], 'Owner': a['owner'] or ('Unassigned' if a['state']=='unassigned' else 'Not stated'),
                'Deadline': a['deadline'] or 'Not stated', 'State': a['state'],
                'Review': 'Needed' if a['needs_review'] else 'Source attached; check interpretation',
                'Sources': ', '.join(a['source_points'])} for a in document['assignments']],
                hide_index=True, use_container_width=True)
        else:
            st.info('No actual assignments were extracted. Check the transcript for omissions.')


def render_sources() -> None:
    document = st.session_state.get('source_notes')
    if not document:
        st.caption('This version has no linked summary points. Regenerate from timestamped passages to attach sources.')
        return
    passages = st.session_state.get('transcript_segments') or []
    if document.get('source_hash') != source_hash(st.session_state.transcript, passages):
        st.warning('Source references belong to a different transcript revision. Regenerate these notes.')
        return
    points = [p for section in document['sections'] for p in section['points']]
    known = {p['claim_id'] for p in points}
    for section in document.get('extracted_sections', []):
        for point in section['points']:
            if point['claim_id'] not in known:
                points.append(point)
                known.add(point['claim_id'])
    if not points:
        return
    with st.expander('Inspect sources for a summary point', expanded=True):
        st.caption('A source attached label means the quoted text was found in the transcript. '
                   'It does not confirm that the point interprets it correctly. Read the surrounding passage or listen to the audio.')
        selected = st.selectbox('Summary point', range(len(points)),
            format_func=lambda i: f"{points[i]['claim_id']}: {points[i]['text'][:100]}",
            key=f"source_point_{st.session_state.get('current_lecture_id')}")
        point = points[selected]
        st.write(point['text'])
        if point.get('superseded_by'):
            st.info(f"Earlier statement: the model identified {point['superseded_by']} as its later correction.")
        if point.get('conflicts_with'):
            st.warning('Potential contradiction with ' + ', '.join(point['conflicts_with']) + '. Check both passages.')
        if point['status'] == 'needs_review':
            st.warning('Needs review: one or more source references are missing or did not match the transcript.')
        else:
            st.caption('Source attached · interpretation not verified')
        by_id = {p['segment_id']: p for p in passages}
        for ref in point['evidence']:
            st.markdown(f"**{ref['segment_id']} · {timestamp(ref['start'])}–{timestamp(ref['end'])}**")
            st.text(ref['quote'])
            st.caption('Full passage:')
            st.text(by_id[ref['segment_id']]['text'])
        if not point['evidence']:
            st.write('No matching source excerpt was attached to this point.')
