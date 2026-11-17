"""Portable full-lecture guide: overview, tasks, chapters and change history."""


def render_lecture(document, include_sources=True):
    from core.source_notes import timestamp
    points = [p for s in document['sections'] for p in s['points']]
    all_points = points + document.get('superseded_points', [])
    by_id = {p['claim_id']: p for p in all_points}
    # Assignments may retain a field supplied by an earlier statement or an exact duplicate.
    for section in document.get('extracted_sections', []):
        for point in section['points']:
            by_id.setdefault(point['claim_id'], point)
    def note(point):
        flag = ' — needs review' if point['status'] == 'needs_review' or point.get('conflicts_with') else ''
        return f"[{point['claim_id']}] {point['text']}{flag}"
    lines = ['📌 Lecture overview', '']
    for sid in document['overview_ids']:
        lines.append('- ' + note(by_id[sid]))
    if not document['overview_ids']:
        lines.append('No clear educational points were extracted. Review the transcript.')
    lines += ['', 'Assignments and deadlines', '']
    if not document['assignments']:
        lines.append('No actual assignments were extracted. Check the transcript for omissions.')
    for task in document['assignments']:
        flag = ' · needs review' if task['needs_review'] else ''
        owner = task['owner'] or ('unassigned' if task['state']=='unassigned' else 'not stated')
        lines.append(f"- {task['task']} — owner: {owner}; "
                     f"deadline: {task['deadline'] or 'not stated'}; {task['state']}{flag}. "
                     f"Sources: {', '.join(task['source_points'])}")
    for section in document['sections']:
        lines += ['', f"Topic: {section['topic']} · {timestamp(section['start'])}–{timestamp(section['end'])}", '']
        for kind, title in [('explanation', 'Key points'), ('definition', 'Definitions'), ('example', 'Examples'),
                            ('assignment', 'Assignments'), ('correction', 'Corrections')]:
            group = [p for p in section['points'] if p.get('kind', 'explanation') == kind]
            if group:
                lines += [title + ':', *('- ' + note(p) for p in group)]
    if document.get('updates'):
        lines += ['', 'Earlier statements updated later (model-detected; review the sources):']
        for update in document['updates']:
            lines.append(f"- Earlier [{update['earlier_id']}]: {by_id[update['earlier_id']]['text']} "
                         f"→ replaced by [{update['later_id']}]: {by_id[update['later_id']]['text']}")
    if document.get('uncertainties'):
        lines += ['', 'Needs review:', *('- ' + text for text in document['uncertainties'])]
    if include_sources:
        lines += ['', 'Source passages:', 'References locate transcript excerpts; they do not verify claim accuracy.']
        for point in by_id.values():
            for ref in point['evidence']:
                lines.append(f"- {point['claim_id']}: {ref['segment_id']} "
                             f"({timestamp(ref['start'])}–{timestamp(ref['end'])}): {ref['quote']}")
    return '\n'.join(lines).strip()
