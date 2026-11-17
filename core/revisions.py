"""Validate transcript edits without changing original passages or timestamps."""
from copy import deepcopy
import hashlib
import json
import math


def source_hash(transcript: str, segments: list[dict]) -> str:
    payload = json.dumps([transcript, segments], ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(payload.encode('utf-8')).hexdigest()


def validate_segments(segments: list[dict]) -> None:
    seen = set()
    for row in segments:
        sid = row.get('segment_id')
        if not isinstance(sid, str) or not sid or sid in seen:
            raise ValueError('Passage IDs must be nonempty and unique.')
        seen.add(sid)
        if not isinstance(row.get('text'), str) or not row['text'].strip():
            raise ValueError('Every passage must contain text. Use [unclear] for inaudible speech.')
        start, end = row.get('start'), row.get('end')
        if (type(start) not in (int, float) or type(end) not in (int, float)
                or not math.isfinite(start + end) or start < 0 or end < start):
            raise ValueError('Passage timestamps are invalid.')


def corrected_source(original: dict, edited: list[dict] | None = None,
                     legacy_text: str | None = None) -> tuple[str, list[dict], list[dict]]:
    """Only passage text can change; no fabricated time alignment for legacy text."""
    before = original['segments']
    if before:
        validate_segments(before)
        if not isinstance(edited, list) or len(edited) != len(before):
            raise ValueError('Keep every original passage; edit its text only.')
        validate_segments(edited)
        changes, rows = [], deepcopy(before)
        for old, new, row in zip(before, edited, rows):
            if any(old[k] != new[k] for k in ('segment_id', 'start', 'end')):
                raise ValueError('Passage IDs, timestamps, and order cannot be edited.')
            row['text'] = new['text'].strip()
            if row['text'] != old['text']:
                changes.append({'segment_id': old['segment_id'], 'before': old['text'], 'after': row['text']})
        text = ' '.join(row['text'] for row in rows)
    else:
        if not isinstance(legacy_text, str) or not legacy_text.strip():
            raise ValueError('The corrected transcript cannot be empty.')
        text, rows = legacy_text.strip(), []
        changes = [] if text == original['transcript'] else [
            {'segment_id': None, 'before': original['transcript'], 'after': text}]
    if not changes:
        raise ValueError('No transcript changes to save.')
    return text, rows, changes
