"""One-time read-only SQLite importer. Run while lecture writers are stopped."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3

from core.database import LectureRepository


FIELDS = 'id, created_at, subject, transcript, summary, duration_seconds, word_count'


def snapshot(cursor, lid):
    cursor.execute('SELECT ' + FIELDS + ' FROM lectures WHERE id=%s FOR UPDATE', (lid,))
    lecture = cursor.fetchone()
    if lecture is None:
        return None
    lecture['created_at'] = str(lecture['created_at'])
    cursor.execute('SELECT segments_json, metadata_json FROM lecture_details WHERE lecture_id=%s', (lid,))
    return lecture, cursor.fetchone()


def migrate(path, repo):
    inserted = verified = 0
    uri = path.resolve(strict=True).as_uri() + '?mode=ro'
    with closing(sqlite3.connect(uri, uri=True)) as source:
        source.row_factory = sqlite3.Row
        source.execute('BEGIN')
        tables = {r[0] for r in source.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if 'lecture_details' in tables and source.execute(
            'SELECT 1 FROM lecture_details d LEFT JOIN lectures l ON l.id=d.lecture_id WHERE l.id IS NULL LIMIT 1'
        ).fetchone():
            raise ValueError('Source contains orphaned detail records.')
        seq = source.execute("SELECT seq FROM sqlite_sequence WHERE name='lectures'").fetchone() if 'sqlite_sequence' in tables else None
        with repo.transaction() as cursor:
            for record in source.execute('SELECT ' + FIELDS + ' FROM lectures ORDER BY id'):
                lecture = dict(record)
                lid = lecture['id']
                detail = None
                if 'lecture_details' in tables:
                    row = source.execute('SELECT segments_json, metadata_json FROM lecture_details WHERE lecture_id=?', (lid,)).fetchone()
                    if row:
                        detail = dict(row)
                        for key in detail:
                            json.loads(detail[key])
                existing = snapshot(cursor, lid)
                if existing is None:
                    cursor.execute('INSERT INTO lectures (' + FIELDS + ') VALUES (%s,%s,%s,%s,%s,%s,%s)', tuple(record))
                    if detail is not None:
                        cursor.execute('INSERT INTO lecture_details (lecture_id, segments_json, metadata_json) VALUES (%s,%s,%s)',
                                       (lid, detail['segments_json'], detail['metadata_json']))
                    inserted += 1
                if snapshot(cursor, lid) != (lecture, detail):
                    raise ValueError(f'Lecture {lid} differs between the source and destination. Import rolled back.')
                verified += 1
    # Preserve IDs consumed by previously deleted rows. DDL is outside the copy transaction.
    if seq:
        next_id = int(seq[0]) + 1
        with repo.transaction() as cursor:
            cursor.execute('SET SESSION information_schema_stats_expiry = 0')
            cursor.execute("SELECT AUTO_INCREMENT AS next_id FROM information_schema.tables "
                           "WHERE table_schema=DATABASE() AND table_name='lectures'")
            current = cursor.fetchone()['next_id']
            if current is None or current < next_id:
                cursor.execute(f'ALTER TABLE lectures AUTO_INCREMENT={next_id}')
    return inserted, verified


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    inserted, verified = migrate(parser.parse_args().source, LectureRepository())
    print(f'{inserted} imported; {verified} lectures verified, including IDs, timestamps and complete detail payloads.')
