"""Storage tests always use disposable databases."""
import unittest
from tests.mysql_fixture import temporary_repository


class RepositoryTests(unittest.TestCase):
    def setUp(self):
        self.repo = temporary_repository(self)

    def test_round_trip_evidence_and_metadata(self):
        segments = [{"segment_id": "seg-00001", "start": 12.0, "end": 15.0, "text": "Example"}]
        lid = self.repo.save("Example", "Summary", "DBMS", 25, segments, {"model": "base"})
        result = self.repo.get_by_id(lid)
        self.assertEqual(result["segments"], segments)
        self.assertEqual(result["metadata"], {"model": "base"})
        self.assertEqual(self.repo.get_stats()["total_lectures"], 1)
        self.repo.delete(lid)
        self.assertIsNone(self.repo.get_by_id(lid))
        with self.repo.transaction() as cursor:
            cursor.execute("SELECT COUNT(*) AS n FROM lecture_details")
            self.assertEqual(cursor.fetchone()['n'], 0)

    def test_legacy_record_is_readable_after_additive_migration(self):
        with self.repo.transaction() as cursor:
            cursor.execute("INSERT INTO lectures (subject, transcript, summary) VALUES ('', 'old', 'notes')")
            lid = cursor.lastrowid
        lecture = self.repo.get_by_id(lid)
        self.assertEqual(lecture["segments"], [])
        self.assertEqual(lecture["metadata"], {})
        self.assertEqual(lecture["transcript"], "old")

    def test_failed_metadata_serialization_rolls_back_lecture(self):
        with self.assertRaises(TypeError):
            self.repo.save("text", "summary", metadata={"invalid": object()})
        self.assertEqual(self.repo.get_stats()["total_lectures"], 0)
