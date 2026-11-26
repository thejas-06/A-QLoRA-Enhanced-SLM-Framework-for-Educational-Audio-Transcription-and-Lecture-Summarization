"""The one-time import must preserve exact bytes, legacy ID gaps and atomic retries."""
from contextlib import closing
import sqlite3
import tempfile
from pathlib import Path
import unittest

from tests.mysql_fixture import temporary_repository
from tools.import_legacy_library import migrate


class ImportTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.source = Path(folder.name) / 'old.db'
        self.repo = temporary_repository(self)
        with closing(sqlite3.connect(self.source)) as db:
            db.executescript("""
                CREATE TABLE lectures (id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT,
                    subject TEXT, transcript TEXT, summary TEXT, duration_seconds INT, word_count INT);
                CREATE TABLE lecture_details (lecture_id INTEGER PRIMARY KEY, segments_json TEXT, metadata_json TEXT);
                INSERT INTO lectures VALUES (3,'2026-01-01 10:00:00','SQL','Alias','Notes',8,1);
                INSERT INTO lectures VALUES (7,'2026-01-02 10:00:00','AI','📚','',4,1);
                INSERT INTO lecture_details VALUES (7,'[]','{"label":"📚"}');
                UPDATE sqlite_sequence SET seq=15 WHERE name='lectures';
            """)

    def test_copy_retry_and_sequence(self):
        self.assertEqual(migrate(self.source, self.repo), (2, 2))
        self.assertEqual(migrate(self.source, self.repo), (0, 2))
        self.assertEqual(self.repo.get_by_id(7)['metadata'], {'label': '📚'})
        self.assertEqual(self.repo.get_by_id(3)['created_at'], '2026-01-01 10:00:00')
        self.assertEqual(self.repo.save('new', 'notes'), 16)

    def test_conflict_rolls_back_earlier_insert(self):
        with self.repo.transaction() as cursor:
            cursor.execute("INSERT INTO lectures (id, subject, transcript, summary) VALUES (7, '', 'other', '')")
        with self.assertRaisesRegex(ValueError, 'Lecture 7 differs'):
            migrate(self.source, self.repo)
        self.assertIsNone(self.repo.get_by_id(3))
        self.assertEqual(self.repo.get_by_id(7)['transcript'], 'other')
