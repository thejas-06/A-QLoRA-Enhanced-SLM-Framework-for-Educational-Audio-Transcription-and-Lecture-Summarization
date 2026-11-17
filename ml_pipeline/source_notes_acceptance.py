"""Real local-model acceptance; writes artifacts only, never lecture history."""
import json
import time
from pathlib import Path
from core.summarizer import summarize_transcript
from core.source_notes import SOURCE_NOTES_REVISION
from core.llm_client import unload_model
from config import OLLAMA_MODEL


def run():
    out = Path('outputs/validation/source_notes_20261117')
    out.mkdir(parents=True, exist_ok=True)
    saved = json.loads(Path('outputs/validation/alias_lecture_source.json').read_text(encoding='utf-8'))
    cases = [('original_alias_recording', json.loads(saved['segments_json']))]
    for name, passages in [
        ('reviewed_alias_fixture', [
            'We are discussing alias names for columns in this example.',
            'A single-word alias does not need double quotes or an underscore.',
            'If the alias has multiple words, enclose it in double quotes or join the words with underscores.',
            'For example, MGR is displayed using the alias manager ID, with an underscore between the two words.',
            'The AS keyword is optional for these column aliases. The final annual salary example is cut off.']),
        ('task_corrections_fixture', [
            'For our database project, Asha will design the schema and Ravi will write the query tests.',
            'I initially said submit on Friday, but that deadline is cancelled. Submit both parts on Monday at 10 AM.',
            'Meena is only reviewing the schema; she is not responsible for implementing it.',
            'Nobody has been assigned deployment yet.'])]:
        cases.append((name, [{'segment_id': f'seg-{i+1:05d}', 'start': i*10, 'end': (i+1)*10,
                             'text': text} for i, text in enumerate(passages)]))
    report = {'model': OLLAMA_MODEL, 'revision': SOURCE_NOTES_REVISION, 'cases': []}
    try:
        for name, segments in cases:
            transcript = ' '.join(p['text'] for p in segments)
            row = {'id': name, 'segments': segments}
            started = time.perf_counter()
            evidence = []
            try:
                row['summary'] = summarize_transcript(transcript, segments=segments,
                    model=OLLAMA_MODEL, evidence_callback=evidence.append)
                row['document'] = evidence[0]
            except Exception as exc:
                row['error'] = str(exc)
            row['seconds'] = round(time.perf_counter()-started, 3)
            report['cases'].append(row)
            (out/'acceptance.json').write_text(json.dumps(report, indent=2, ensure_ascii=False),encoding='utf-8')
            print(name, row['seconds'], row.get('error', 'complete'), flush=True)
    finally:
        unload_model(OLLAMA_MODEL)


if __name__ == '__main__':
    run()
