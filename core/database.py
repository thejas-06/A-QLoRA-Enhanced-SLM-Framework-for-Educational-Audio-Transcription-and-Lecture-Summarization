"""Transactional MySQL storage for lectures, transcripts and revision provenance."""
from contextlib import contextmanager
import json
import mysql.connector
from config import MYSQL_DATABASE, mysql_options
from core.revisions import corrected_source, source_hash

_SCHEMA = ("""
CREATE TABLE IF NOT EXISTS lectures (
 id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
 created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
 subject TEXT NOT NULL, transcript LONGTEXT NOT NULL, summary LONGTEXT NOT NULL,
 duration_seconds INT NOT NULL DEFAULT 0, word_count INT NOT NULL DEFAULT 0
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
""", """
CREATE TABLE IF NOT EXISTS lecture_details (
 lecture_id BIGINT PRIMARY KEY,
 segments_json LONGTEXT NOT NULL, metadata_json LONGTEXT NOT NULL,
 FOREIGN KEY (lecture_id) REFERENCES lectures(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
""")


@contextmanager
def transaction(database, options=None):
    connection = mysql.connector.connect(database=database, **(options or mysql_options()))
    try:
        with connection.cursor(dictionary=True, buffered=True) as cursor:
            yield cursor
        connection.commit()
    except BaseException:
        connection.rollback()
        raise
    finally:
        connection.close()


class LectureRepository:
    """Store lectures and source passages in one atomic transaction."""

    def __init__(self, database=MYSQL_DATABASE, *, options=None):
        self.database = database
        self.options = options
        if options is None:
            from core.local_mysql import start_if_configured
            start_if_configured()
        with self.transaction() as cursor:
            for statement in _SCHEMA:
                cursor.execute(statement)

    def transaction(self):
        return transaction(self.database, self.options)

    def check_connection(self):
        with self.transaction() as cursor:
            cursor.execute("SELECT id FROM lectures LIMIT 1")
            cursor.fetchall()

    def save(self, transcript: str, summary: str, subject: str = "",
             duration_seconds: int = 0, segments: list[dict] | None = None,
             metadata: dict | None = None) -> int:
        """Save text and timestamped evidence together."""
        with self.transaction() as cursor:
            cursor.execute(
                "INSERT INTO lectures (subject, transcript, summary, duration_seconds, word_count) "
                "VALUES (%s, %s, %s, %s, %s)",
                (subject, transcript, summary, duration_seconds, len(transcript.split())))
            lecture_id = cursor.lastrowid
            cursor.execute("INSERT INTO lecture_details (lecture_id, segments_json, metadata_json) VALUES (%s, %s, %s)",
                         (lecture_id, json.dumps(segments or [], ensure_ascii=False),
                          json.dumps(metadata or {}, ensure_ascii=False)))
            return lecture_id

    def get_all(self) -> list[dict]:
        """Return compact history records, newest first."""
        with self.transaction() as cursor:
            cursor.execute(
                "SELECT id, created_at, subject, word_count, duration_seconds "
                "FROM lectures ORDER BY id DESC")
            return [dict(row, created_at=str(row['created_at'])) for row in cursor.fetchall()]

    def save_correction(self, parent_id: int, *, segments: list[dict] | None = None,
                        transcript: str | None = None, reason: str = '') -> int:
        """Append a durable draft; retain the parent and invalidate all derived notes."""
        parent = self.get_by_id(parent_id)
        if parent is None:
            raise ValueError('The original lecture is no longer available.')
        text, rows, changes = corrected_source(parent, segments, transcript)
        old = parent['metadata']
        metadata = {k: old[k] for k in ('studio_audio', 'audio_manifest', 'asr_settings', 'audio_quality',
                    'processing_errors', 'capture_warnings', 'capture_diagnostics') if k in old}
        metadata.update(source_lecture_id=parent_id,
            root_lecture_id=old.get('root_lecture_id') or parent_id,
            transcript_revision=(old.get('transcript_revision') or 0) + 1,
            revision_status='needs_summary', correction_reason=reason.strip(),
            corrections=changes, source_hash=source_hash(text, rows), corrected_by='operator')
        return self.save(text, '', parent['subject'], parent['duration_seconds'], rows, metadata)

    def complete_correction(self, lecture_id: int, summary: str, metadata: dict,
                            expected_hash: str) -> None:
        """Publish generated notes only into the matching pending correction draft."""
        if not summary.strip():
            raise ValueError('Cannot save an empty summary.')
        with self.transaction() as cursor:
            cursor.execute('SELECT metadata_json FROM lecture_details WHERE lecture_id = %s FOR UPDATE',
                           (lecture_id,))
            row = cursor.fetchone()
            saved = json.loads(row['metadata_json']) if row else {}
            if saved.get('revision_status') != 'needs_summary' or saved.get('source_hash') != expected_hash:
                raise ValueError('This correction changed or was already summarized. Reload it before retrying.')
            if metadata.get('source_notes') and metadata['source_notes'].get('source_hash') != expected_hash:
                raise ValueError('Generated source references belong to a different transcript.')
            # Revision provenance is owned by storage, never overwritten by generation metadata.
            for key in ('source_lecture_id', 'root_lecture_id', 'transcript_revision',
                        'correction_reason', 'corrections', 'source_hash', 'corrected_by'):
                metadata[key] = saved.get(key)
            metadata['revision_status'] = 'complete'
            cursor.execute('UPDATE lectures SET summary = %s WHERE id = %s', (summary, lecture_id))
            cursor.execute('UPDATE lecture_details SET metadata_json = %s WHERE lecture_id = %s',
                         (json.dumps(metadata, ensure_ascii=False), lecture_id))

    def get_by_id(self, lecture_id: int) -> dict | None:
        """Load new metadata while keeping legacy lectures readable."""
        with self.transaction() as cursor:
            cursor.execute("SELECT l.*, d.segments_json, d.metadata_json FROM lectures l "
                           "LEFT JOIN lecture_details d ON d.lecture_id=l.id WHERE l.id=%s", (lecture_id,))
            lecture = cursor.fetchone()
            if lecture is None:
                return None
            lecture["created_at"] = str(lecture["created_at"])
            lecture["segments"] = json.loads(lecture.pop("segments_json") or "[]")
            lecture["metadata"] = json.loads(lecture.pop("metadata_json") or "{}")
            return lecture

    def get_stats(self) -> dict:
        """Return aggregate history statistics."""
        with self.transaction() as cursor:
            cursor.execute("SELECT COUNT(*) AS total_lectures, "
                "COALESCE(SUM(duration_seconds), 0) AS total_seconds, "
                "COALESCE(SUM(word_count), 0) AS total_words FROM lectures")
            return {key: int(value) for key, value in cursor.fetchone().items()}

    def delete(self, lecture_id: int) -> None:
        """Delete one lecture and its associated metadata."""
        with self.transaction() as cursor:
            cursor.execute("DELETE FROM lectures WHERE id = %s", (lecture_id,))
