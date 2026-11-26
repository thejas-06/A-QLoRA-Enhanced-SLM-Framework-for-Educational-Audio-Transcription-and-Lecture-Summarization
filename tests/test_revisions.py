"""Correction durability, provenance, and stale-summary protection."""
import unittest
from copy import deepcopy
from core.database import LectureRepository
from tests.mysql_fixture import temporary_repository
from core.revisions import corrected_source


class RevisionTests(unittest.TestCase):
    def setUp(self):
        self.repo = temporary_repository(self)
        self.rows = [{'segment_id': 'seg-00001', 'start': 12, 'end': 16, 'text': 'We use Qlara.'}]
        self.parent = self.repo.save('We use Qlara.', 'Wrong definition', segments=self.rows,
            metadata={'source_notes': {'old': True}, 'model': 'old', 'audio_manifest': 'original-audio'})

    def test_draft_survives_reopen_without_old_summary_or_references(self):
        revised = deepcopy(self.rows)
        revised[0]['text'] = 'We use QLoRA.'
        child = self.repo.save_correction(self.parent, segments=revised, reason='Checked terminology')
        draft = LectureRepository(self.repo.database, options=self.repo.options).get_by_id(child)
        self.assertEqual(draft['summary'], '')
        self.assertNotIn('source_notes', draft['metadata'])
        self.assertNotIn('model', draft['metadata'])
        self.assertEqual(draft['metadata']['revision_status'], 'needs_summary')
        self.assertEqual(draft['metadata']['source_lecture_id'], self.parent)
        self.assertEqual(draft['metadata']['corrections'][0]['before'], 'We use Qlara.')
        self.assertEqual(draft['metadata']['audio_manifest'], 'original-audio')
        self.assertEqual(self.repo.get_by_id(self.parent)['summary'], 'Wrong definition')
        self.assertEqual(self.repo.get_by_id(self.parent)['segments'], self.rows)

    def test_only_matching_pending_draft_can_receive_summary(self):
        revised = [dict(self.rows[0], text='We use QLoRA.')]
        child = self.repo.save_correction(self.parent, segments=revised)
        with self.assertRaises(ValueError):
            self.repo.complete_correction(child, 'notes', {}, 'stale-hash')
        draft = self.repo.get_by_id(child)
        self.assertEqual(draft['summary'], '')
        self.repo.complete_correction(child, 'Corrected notes', {'model': 'new'}, draft['metadata']['source_hash'])
        saved = self.repo.get_by_id(child)
        self.assertEqual(saved['summary'], 'Corrected notes')
        self.assertEqual(saved['metadata']['revision_status'], 'complete')
        self.assertEqual(saved['metadata']['transcript_revision'], 1)
        with self.assertRaises(ValueError):
            self.repo.complete_correction(child, 'overwrite', {}, draft['metadata']['source_hash'])

    def test_timestamp_id_and_empty_edit_are_rejected_without_new_records(self):
        for change in ({'start': 0}, {'segment_id': 'invented'}, {'text': '  '}, {}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.repo.save_correction(self.parent, segments=[dict(self.rows[0], **change)])
        self.assertEqual(len(self.repo.get_all()), 1)

    def test_second_correction_tracks_immediate_parent_and_root(self):
        first = self.repo.save_correction(self.parent, segments=[dict(self.rows[0], text='We use QLoRA.')])
        second = self.repo.save_correction(first, segments=[dict(self.rows[0], text='We use QLoRA for adaptation.')])
        meta = self.repo.get_by_id(second)['metadata']
        self.assertEqual(meta['source_lecture_id'], first)
        self.assertEqual(meta['root_lecture_id'], self.parent)
        self.assertEqual(meta['transcript_revision'], 2)

    def test_legacy_corrections_do_not_invent_timestamps(self):
        parent = self.repo.save('Qlara', 'old notes')
        child = self.repo.save_correction(parent, transcript='QLoRA')
        draft = self.repo.get_by_id(child)
        self.assertEqual(draft['segments'], [])
        self.assertEqual(draft['transcript'], 'QLoRA')

