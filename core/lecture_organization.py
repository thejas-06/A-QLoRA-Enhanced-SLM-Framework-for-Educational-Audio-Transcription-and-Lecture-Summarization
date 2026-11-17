"""Topic grouping and structured assignment records from source-backed points."""
import re


def words(text):
    return set(re.findall(r'\w+', text.casefold())) - {'the', 'a', 'an', 'to', 'of', 'and', 'is', 'for', 'in', 'on'}


def overlap(left, right):
    a, b = words(left), words(right)
    return len(a & b) / max(1, len(a | b))


def assignment_fields(value, point):
    """Names/dates must occur in attached quotes; unstated values stay null."""
    if value is None:
        return None
    if not isinstance(value, dict) or not isinstance(value.get('task'), str):
        raise RuntimeError('Invalid assignment record from the model.')
    corpus = ' '.join(ref['quote'] for ref in point['evidence'])
    def found(text):
        return isinstance(text, str) and bool(text.strip()) and bool(re.search(
            r'(?<!\w)' + re.escape(' '.join(text.split())) + r'(?!\w)', ' '.join(corpus.split()), re.I))
    task = value['task'].strip()
    if not found(task):
        point['status'] = 'needs_review'
        # Keep only a verbatim multiword task fragment; never retain an invented action.
        tokens = task.split()
        task = next((' '.join(tokens[start:start+length])
                     for length in range(len(tokens), 1, -1)
                     for start in range(len(tokens)-length+1)
                     if found(' '.join(tokens[start:start+length]))), None)
        if task is None:
            return None
    result = {'task': task, 'owner': None, 'deadline': None,
              'state': value.get('state', 'assigned'), 'clears': value.get('clears', [])}
    if result['state'] not in ('assigned', 'unassigned', 'cancelled') or not isinstance(result['clears'], list):
        raise RuntimeError('Invalid assignment state from the model.')
    if any(field not in ('owner', 'deadline') for field in result['clears']):
        raise RuntimeError('Invalid assignment correction fields.')
    for field in ('owner', 'deadline'):
        text = value.get(field)
        if text is not None:
            if found(text):
                result[field] = text.strip()
            else:
                point['status'] = 'needs_review'
    return result


def organize_topics(points):
    """Group model topic labels, combining only close lexical variants."""
    sections = []
    for point in points:
        label = point.get('topic') or 'Lecture notes'
        section = next((s for s in sections if s['topic'].casefold() == label.casefold()
                        or overlap(s['topic'], label) >= .7), None)
        if section is None:
            section = {'topic': label, 'points': [], 'uncertainties': [], 'takeaway_index': -1,
                       'start': None, 'end': None}
            sections.append(section)
        section['points'].append(point)
        for ref in point['evidence']:
            section['start'] = ref['start'] if section['start'] is None else min(section['start'], ref['start'])
            section['end'] = ref['end'] if section['end'] is None else max(section['end'], ref['end'])
    for section in sections:
        section['start'] = section['start'] or 0
        section['end'] = section['end'] or section['start']
    return sections


def build_assignments(all_points, replacements):
    """Fold explicit updates only; retain field-level provenance and cancelled tasks."""
    records, by_point = [], {}
    reverse = {}
    for old, new in replacements.items():
        reverse.setdefault(new, []).append(old)
    for point in all_points:
        value = point.get('assignment')
        prior = [by_point[p] for p in reverse.get(point['claim_id'], []) if p in by_point]
        prior = list({id(record): record for record in prior}.values())
        # A correction with no parsed assignment cannot silently delete a task.
        if not value:
            for record in prior:
                record['needs_review'] = True
            continue
        target = prior[0] if len(prior) == 1 else None
        if target is None:
            for record in prior:
                record['needs_review'] = True
            target = {'task': value['task'], 'owner': None, 'deadline': None,
                      'state': value['state'], 'source_points': [], 'field_sources': {}, 'needs_review': bool(prior)}
            records.append(target)
        target['task'], target['state'] = value['task'], value['state']
        target['source_points'].append(point['claim_id'])
        target['needs_review'] |= point['status'] != 'source_attached' or bool(point.get('conflicts_with'))
        for field in ('owner', 'deadline'):
            if field in value['clears'] or field == 'owner' and value['state'] == 'unassigned':
                target[field] = None
                target['field_sources'][field] = point['claim_id']
            elif value[field] is not None:
                target[field] = value[field]
                target['field_sources'][field] = point['claim_id']
        by_point[point['claim_id']] = target
    # Keep independently conflicting records visible instead of guessing which is correct.
    for i, left in enumerate(records):
        for right in records[i + 1:]:
            if overlap(left['task'], right['task']) >= .6 and any(left[k] != right[k] for k in ('owner', 'deadline', 'state')):
                left['needs_review'] = right['needs_review'] = True
    return records
