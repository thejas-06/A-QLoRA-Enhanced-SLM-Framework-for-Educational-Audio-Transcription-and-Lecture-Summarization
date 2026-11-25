"""Synthetic duration-equivalent text benchmark, never a recorded-audio accuracy test."""
import argparse
import json
import threading
import time
from pathlib import Path
import psutil
from core.summarizer import summarize_transcript
from core.llm_client import unload_model
from config import OLLAMA_MODEL
from ml_pipeline.long_lecture_review import review_fixture

TOPICS = [
 ('Transactions', 'A transaction groups related database changes into one unit. Atomicity means that either all of its changes commit or none do. A bank transfer must debit one account and credit the other together. If the credit fails, rollback restores the earlier state rather than leaving a half-completed transfer.'),
 ('Isolation', 'Isolation controls how concurrent transactions observe one another. A dirty read sees uncommitted changes that may later be rolled back. Stronger isolation can prevent anomalies, but may increase waiting or retries. The application must choose its isolation level based on the consistency it needs, not simply the highest possible setting.'),
 ('Indexes', 'An index can speed up selective lookup by avoiding a scan of every table row. The index also takes storage and must be updated when indexed data changes. More indexes can therefore make writes slower. An index is not automatically useful for every query; the filter and data distribution matter.'),
 ('Query plans', 'A query plan describes the operations used to execute a query. Compare estimated row counts with measured rows when diagnosing a slow query. A plan that is efficient for a small table may become expensive after the table grows. Performance claims should be based on measurements from representative data.'),
 ('Keys and normalization', 'A primary key identifies a row uniquely. A foreign key connects a row to a referenced key and helps maintain referential integrity. Normalization separates facts to reduce update anomalies. Denormalization may deliberately duplicate data for performance, but then the application must keep those copies consistent.'),
 ('Recovery', 'A backup and a transaction log serve related but different recovery purposes. A backup restores a saved state, while log replay can recover later committed changes. A recovery plan should be tested by actually restoring data. Having a backup file does not establish that restoration will succeed.'),
]


def fixture(minutes):
    """120 spoken words/minute is an explicit sizing assumption, not measured audio."""
    target = minutes * 120
    opening = ('For the database project, Leela must implement transfer tests. Submit the transfer tests on Friday. '
               'Farhan will review the results. The recovery report is a separate task assigned to Ravi, due Tuesday.')
    correction = ('Correction to the database project assignment: Asha, not Leela, must implement transfer tests. '
                  'The deadline for the transfer tests is Monday at 10 AM, replacing Friday. '
                  'Farhan remains the reviewer. The separate recovery report still belongs to Ravi and is due Tuesday. '
                  'Deployment has not been assigned to anyone. No deadline has been set for deployment.')
    paragraphs = [opening]
    remaining = target - len(opening.split()) - len(correction.split())
    for i in range(10000):
        if remaining <= 0:
            break
        # Topic blocks, not randomly shuffled sentences; repeat concepts as a lecturer might.
        topic, content = TOPICS[min(5, int((target - remaining) * 6 / target))]
        words = (f'Now consider {topic.lower()}, example {i+1}. ' + content).split()
        paragraphs.append(' '.join(words[:remaining]))
        remaining -= min(remaining, len(words))
    paragraphs.append(correction)
    rows, elapsed = [], 0.0
    for i, text in enumerate(paragraphs):
        duration = len(text.split()) / 2
        rows.append({'segment_id': f'seg-{i+1:05d}', 'start': elapsed, 'end': elapsed+duration, 'text': text})
        elapsed += duration
    return rows


def sample_memory(stop, samples):
    while not stop.wait(1):
        total = psutil.Process().memory_info().rss
        for process in psutil.process_iter(['name', 'memory_info']):
            try:
                if (process.info['name'] or '').lower() in ('ollama.exe', 'llama-server.exe'):
                    total += process.info['memory_info'].rss
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
        samples.append({'rss_bytes': total, 'available_bytes': psutil.virtual_memory().available})


def run(minutes, directory):
    directory.mkdir(parents=True, exist_ok=True)
    rows = fixture(minutes)
    transcript = ' '.join(p['text'] for p in rows)
    report = {'kind': 'synthetic transcript; no audio', 'nominal_minutes': minutes,
              'sizing_words_per_minute': 120, 'word_count': len(transcript.split()),
              'model': OLLAMA_MODEL, 'segments': rows}
    samples, stop = [], threading.Event()
    thread = threading.Thread(target=sample_memory, args=(stop, samples), daemon=True)
    thread.start()
    started = time.perf_counter()
    def progress(i, total, message):
        print(f'{minutes}m: {message}', flush=True)
    documents = []
    try:
        report['summary'] = summarize_transcript(transcript, model=OLLAMA_MODEL, segments=rows,
            evidence_callback=documents.append, progress_callback=progress, resume=True)
        report['document'] = documents[0]
        document = documents[0]
        report['checks'] = {
            'has_overview': bool(document['overview_ids']),
            'has_multiple_topics': len(document['sections']) > 1,
            'late_assignment_present': any(a['owner'] == 'Asha' and a['deadline'] and 'Monday' in a['deadline']
                                           for a in document['assignments']),
            'unrelated_task_preserved': any(a['owner'] == 'Ravi' and a['deadline'] and 'Tuesday' in a['deadline']
                                          for a in document['assignments']),
            'superseded_assignment_absent': not any(a['owner'] == 'Leela' and 'transfer' in a['task'].lower()
                                                   for a in document['assignments']),
            'all_call_budgets_fit': all(c['token_budget']['input_tokens_budgeted'] + c['token_budget']['output_tokens_reserved']
                                      <= c['token_budget']['context_tokens'] for c in document['generation_calls']),
        }
        coverage = review_fixture(document, rows)
        report['fixture_review'] = coverage
        report['checks'].update(unique_current_transfer_task=coverage['one_current_transfer_task_with_owner_and_deadline'],
            preserves_unrelated_teaching_points=not coverage['unexpected_replacements'],
            all_six_subjects_have_attached_detail=not coverage['topics_without_attached_detail'])
        report['extraction_cache_hits'] = sum(bool(c.get('cache_hit')) for c in document['generation_calls'])
        report['fresh_model_calls'] = sum(not c.get('cache_hit',False) for c in document['generation_calls'])
    except Exception as exc:
        report['error'] = str(exc)
    finally:
        stop.set()
        thread.join()
        report['wall_seconds'] = round(time.perf_counter() - started, 3)
        report['sampled_peak_combined_rss_bytes'] = max((s['rss_bytes'] for s in samples), default=None)
        report['sampled_min_available_bytes'] = min((s['available_bytes'] for s in samples), default=None)
        (directory/f'{minutes}m.json').write_text(json.dumps(report, ensure_ascii=False, indent=2),encoding='utf-8')
        print(minutes, 'minutes:', report.get('checks', report.get('error')), report['wall_seconds'], flush=True)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--minutes', nargs='+', type=int, default=[15, 30, 60])
    parser.add_argument('--output', type=Path, default=Path('outputs/validation/long_lecture_20261117'))
    args = parser.parse_args()
    try:
        for minutes in args.minutes:
            result = run(minutes, args.output)
            if 'error' in result or not all(result.get('checks', {}).values()):
                break
    finally:
        unload_model(OLLAMA_MODEL)
