"""Offline checks for the known source facts in long_lecture_acceptance.fixture."""
import argparse
import json
from pathlib import Path


def review_fixture(document, rows):
    active = [point for section in document['sections'] for point in section['points']]
    by_id = {point['claim_id']: point for section in document['extracted_sections']
             for point in section['points']}
    topics = ('transactions', 'isolation', 'indexes', 'query plans', 'keys and normalization', 'recovery')
    source_topics = {}
    for row in rows:
        text = row['text'].casefold()
        for topic in topics:
            if text.startswith(f'now consider {topic},'):
                source_topics[row['segment_id']] = topic
    def supported_topics(points):
        return {source_topics[ref['segment_id']] for point in points for ref in point['evidence']
                if ref['segment_id'] in source_topics and point['status'] == 'source_attached'}
    overview = [by_id[sid] for sid in document['overview_ids']]
    bad_updates = []
    for update in document['updates']:
        old, new = (by_id[update[key]] for key in ('earlier_id', 'later_id'))
        # In this fixture the only changed facts are the opening transfer-test
        # assignment and its deadline, explicitly replaced in the final passage.
        def transfer_statement(point, source):
            return ('transfer test' in point['text'].casefold() and
                    any(e['segment_id'] == source for e in point['evidence']))
        if not (transfer_statement(old, rows[0]['segment_id'])
                and transfer_statement(new, rows[-1]['segment_id'])):
            bad_updates.append(update)
    transfer = [task for task in document['assignments'] if 'transfer test' in task['task'].casefold()]
    correct_transfer = len(transfer) == 1 and (transfer[0]['owner'], transfer[0]['deadline']) == ('Asha', 'Monday at 10 AM')
    return {'one_current_transfer_task_with_owner_and_deadline': correct_transfer,
            'transfer_task_rows': len(transfer), 'unexpected_replacements': bad_updates,
            'topics_without_attached_detail': sorted(set(topics) - supported_topics(active)),
            'topics_without_attached_overview_point': sorted(set(topics) - supported_topics(overview))}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('report', type=Path)
    report = json.loads(parser.parse_args().report.read_text(encoding='utf-8'))
    print(json.dumps(review_fixture(report['document'], report['segments']), indent=2))
