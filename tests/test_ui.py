"""Streamlit integration checks with isolated storage and simulated model responses."""
import unittest
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from tests.mysql_fixture import temporary_repository
from core.health import SystemStatus, ComponentStatus


class InterfaceTests(unittest.TestCase):
    def test_full_lecture_tabs_and_structured_assignments_render(self):
        from core.revisions import source_hash
        rows = [{'segment_id':'seg-00001', 'start':0,'end':10,'text':'Asha must write tests by Monday.'}]
        point = {'claim_id':'point-001','text':'Asha must write tests by Monday.','kind':'assignment',
                 'status':'source_attached','evidence':[dict(rows[0],quote=rows[0]['text'])]}
        document = {'source_hash':source_hash(rows[0]['text'],rows),'overview_ids':['point-001'],
            'sections':[{'topic':'Project tasks','start':0,'end':10,'points':[point]}],
            'assignments':[{'task':'write tests','owner':'Asha','deadline':'Monday','state':'assigned',
                            'needs_review':False,'source_points':['point-001']}], 'updates':[]}
        lid = self.repo.save(rows[0]['text'],'Portable notes',segments=rows,metadata={'source_notes':document})
        self.app.run()
        with patch('ui.results._render_pdf_button'):
            self.app.button(key=f'hist_{lid}').click().run()
        self.assertEqual(len(self.app.exception),0)
        self.assertTrue({'Overview','Topic notes','Assignments'}.issubset({t.label for t in self.app.tabs}))
        table = next(f.value for f in self.app.dataframe if 'Owner' in f.value.columns)
        self.assertEqual(table.iloc[0]['Owner'],'Asha')
        self.assertEqual(table.iloc[0]['Deadline'],'Monday')

    def test_passage_editor_regenerates_from_corrected_text_and_preserves_times(self):
        before = 'We use Qlara to adapt the language model for lecture notes. ' * 3
        after = before.replace('Qlara', 'QLoRA').strip()
        rows = [{'segment_id': 'seg-00001', 'start': 10, 'end': 35, 'text': before}]
        original = self.repo.save(before, 'Old notes', segments=rows)
        self.app.run()
        with patch('ui.results._render_pdf_button'):
            self.app.button(key=f'hist_{original}').click().run()
        self.app.session_state[f'transcript_edit_{original}'] = {
            'edited_rows': {0: {'text': after}}, 'added_rows': [], 'deleted_rows': []}
        button = next(b for b in self.app.button if b.label == 'Save corrections and regenerate')
        with patch('ui.processing.summarize_transcript', return_value='Corrected notes') as generate, \
             patch('ui.results._render_pdf_button'):
            button.click().run()
        self.assertEqual(len(self.app.exception), 0)
        self.assertTrue(generate.called, f"stage={self.app.session_state['stage']}, "
            f"errors={[e.value for e in self.app.error]}, warnings={[e.value for e in self.app.warning]}")
        self.assertEqual(generate.call_args.args[0], after)
        child = self.repo.get_by_id(self.app.session_state['current_lecture_id'])
        self.assertEqual(child['segments'], [dict(rows[0], text=after)])
        self.assertEqual(self.repo.get_by_id(original)['segments'], rows)

    def test_correction_survives_model_failure_and_can_resume_from_history(self):
        before = 'Qlara is mentioned in this lecture. ' * 6
        after = before.replace('Qlara', 'QLoRA').strip()
        original = self.repo.save(before, 'Original notes')
        self.app.session_state['stage'] = 'complete'
        self.app.session_state['transcript'] = before
        self.app.session_state['summary'] = 'Original notes'
        self.app.session_state['current_lecture_id'] = original
        with patch('ui.results._render_pdf_button'):
            self.app.run()
        self.app.text_area(key=f'transcript_edit_{original}').set_value(after)
        save = next(b for b in self.app.button if b.label == 'Save corrections and regenerate')
        with patch('ui.processing.summarize_transcript', side_effect=RuntimeError('model offline')):
            save.click().run()
        self.assertEqual(len(self.app.exception), 0)
        child = self.app.session_state['current_lecture_id']
        self.assertNotEqual(child, original)
        self.assertEqual(self.repo.get_by_id(child)['transcript'], after)
        self.assertEqual(self.repo.get_by_id(child)['summary'], '')
        self.assertEqual(self.repo.get_by_id(original)['summary'], 'Original notes')
        # Simulate reopening the app, then loading its durable pending revision.
        self.app = AppTest.from_file('app.py', default_timeout=10)
        self.app.session_state['repo'] = self.repo
        self.app.run()
        with patch('ui.processing.summarize_transcript') as generate:
            self.app.button(key=f'hist_{child}').click().run()
            generate.assert_not_called()
        self.assertEqual(len(self.app.exception), 0)
        self.assertEqual(self.app.session_state['transcript'], after)
        button = next(b for b in self.app.button if b.label == 'Regenerate from this transcript')
        with patch('ui.processing.summarize_transcript', return_value='New corrected notes'), \
             patch('ui.results._render_pdf_button'):
            button.click().run()
        self.assertEqual(len(self.app.exception), 0)
        self.assertEqual(self.app.session_state['current_lecture_id'], child)
        self.assertEqual(len(self.repo.get_all()), 2)
        self.assertEqual(self.repo.get_by_id(child)['metadata']['revision_status'], 'complete')

    def test_source_inspection_restores_matching_revision_from_history(self):
        from core.revisions import source_hash
        rows = [{'segment_id': 'seg-00001', 'start': 1, 'end': 4, 'text': 'No quotes are required.'}]
        document = {'source_hash': source_hash(rows[0]['text'], rows), 'sections': [{
            'topic': 'Aliases', 'takeaway_index': 0, 'uncertainties': [],
            'points': [{'claim_id': 'point-001', 'text': 'Quotes are optional.', 'status': 'source_attached',
                'evidence': [{'segment_id': 'seg-00001', 'start': 1, 'end': 4, 'quote': 'No quotes are required.'}]}]}]}
        lid = self.repo.save(rows[0]['text'], 'Quotes are optional.', segments=rows, metadata={'source_notes': document})
        self.app.run()
        with patch('ui.results._render_pdf_button'):
            self.app.button(key=f'hist_{lid}').click().run()
        self.assertEqual(len(self.app.exception), 0)
        self.assertEqual(self.app.session_state['source_notes'], document)
        self.assertTrue(any('interpretation not verified' in c.value for c in self.app.caption))
        self.assertTrue(any(t.value == 'No quotes are required.' for t in self.app.text))

    def test_saved_audio_is_playable_with_source_transcript(self):
        import numpy as np
        from core.audio_archive import AudioArchive
        from core.audio_buffer import AudioBlock
        archive = AudioArchive()
        try:
            archive.append(AudioBlock(0, np.zeros(1600, dtype='float32')))
            self.app.session_state['stage'] = 'processing'
            self.app.session_state['transcript'] = 'technical lecture ' * 30
            self.app.session_state['capture_warnings'] = ['Review microphone dropout.']
            self.app.session_state['audio_manifest'] = archive.manifest_path
            with patch('ui.processing.summarize_transcript') as generate:
                self.app.run()
            self.assertEqual(len(self.app.exception), 0)
            self.assertEqual(len(self.app.get('audio')), 1)
            generate.assert_not_called()
        finally:
            archive.discard()

    def test_regeneration_preserves_original_and_records_parent(self):
        original = self.repo.save('technical lecture ' * 30, 'Original summary')
        self.app.session_state['stage'] = 'complete'
        self.app.session_state['transcript'] = 'technical lecture ' * 30
        self.app.session_state['summary'] = 'Original summary'
        self.app.session_state['current_lecture_id'] = original
        with patch('ui.results._render_pdf_button'):
            self.app.run()
        button = next(b for b in self.app.button if b.label == 'Regenerate from this transcript')
        with patch('ui.processing.summarize_transcript', return_value='Revised summary'), \
             patch('ui.results._render_pdf_button'):
            button.click().run()
        self.assertEqual(len(self.app.exception), 0)
        self.assertEqual(self.repo.get_by_id(original)['summary'], 'Original summary')
        revised = self.repo.get_by_id(self.app.session_state['current_lecture_id'])
        self.assertNotEqual(revised['id'], original)
        self.assertEqual(revised['summary'], 'Revised summary')
        self.assertEqual(revised['metadata']['source_lecture_id'], original)
        self.assertEqual(revised['metadata']['prompt_revision'], 'grounded-2026-11-05-v4')
        self.assertEqual(revised['metadata']['generation_profile']['options']['num_ctx'], 4096)

    def test_legacy_overflow_warns_without_claiming_incomplete_recording(self):
        self.app.session_state['stage'] = 'complete'
        self.app.session_state['summary'] = 'Recorded project presentation'
        self.app.session_state['transcript'] = 'project lecture'
        self.app.session_state['processing_errors'] = [
            'Audio device reported input overflow; transcript may have gaps.']
        with patch('ui.results._render_pdf_button'):
            self.app.run()
        self.assertEqual(len(self.app.exception), 0)
        warnings = ' '.join(w.value for w in self.app.warning)
        self.assertIn('whether speech was lost is unknown', warnings)
        self.assertNotIn('from an incomplete recording', warnings)

    def test_capture_warning_is_reviewable_and_persisted(self):
        self.app.session_state['stage'] = 'processing'
        self.app.session_state['transcript'] = 'project lecture ' * 30
        self.app.session_state['transcript_segments'] = [
            {'segment_id': 'seg-00001', 'start': 0, 'end': 10, 'text': 'Project lecture'}]
        self.app.session_state['capture_warnings'] = ['Microphone dropout; speech loss unknown.']
        self.app.session_state['capture_diagnostics'] = {'input_overflow_count': 1}
        with patch('ui.processing.summarize_transcript') as generate:
            self.app.run()
            generate.assert_not_called()
        self.assertEqual(len(self.app.dataframe), 1)
        self.app.checkbox(key='acknowledge_gaps').check()
        with patch('ui.processing.summarize_transcript', return_value='Project notes'), \
             patch('ui.results._render_pdf_button'):
            self.app.run()
        self.assertEqual(len(self.app.exception), 0)
        saved = self.repo.get_by_id(self.app.session_state['current_lecture_id'])
        self.assertEqual(saved['metadata']['capture_diagnostics']['input_overflow_count'], 1)
        self.assertEqual(saved['metadata']['capture_warnings'], ['Microphone dropout; speech loss unknown.'])

    def setUp(self):
        self.repo = temporary_repository(self)
        self.health = patch("core.health.check_all", return_value=SystemStatus(tuple(
            ComponentStatus(name, True, "test") for name in ("LLM", "ASR", "Mic", "DB"))))
        self.health.start()
        self.unload = patch("ui.processing.unload_model")
        self.unload.start()
        self.app = AppTest.from_file("app.py", default_timeout=10)
        self.app.session_state["repo"] = self.repo

    def tearDown(self):
        self.health.stop()
        self.unload.stop()

    def test_idle_page_renders(self):
        self.app.run()
        self.assertEqual(len(self.app.exception), 0)
        self.assertTrue(any("Start Recording" in button.label for button in self.app.button))

    def test_generation_failure_retains_transcript_for_retry(self):
        self.app.session_state["stage"] = "processing"
        self.app.session_state["transcript"] = "technical lecture " * 30
        with patch("ui.processing.summarize_transcript", side_effect=RuntimeError("engine unavailable")):
            self.app.run()
        self.assertEqual(len(self.app.exception), 0)
        self.assertEqual(self.app.session_state["stage"], "processing")
        self.assertTrue(self.app.session_state["transcript"])
        self.assertTrue(any(button.label == "Retry summary" for button in self.app.button))

    def test_success_persists_passages_and_renders_source_table(self):
        self.app.session_state["stage"] = "processing"
        self.app.session_state["transcript"] = "technical lecture " * 30
        passages = [{"segment_id": "seg-00001", "start": 3.0, "end": 10.0, "text": "Database index"}]
        self.app.session_state["transcript_segments"] = passages
        with patch("ui.processing.summarize_transcript", return_value="Topic: Indexes\nAn index helps lookup."), \
             patch("ui.results._render_pdf_button"):
            self.app.run()
        self.assertEqual(len(self.app.exception), 0)
        self.assertEqual(self.app.session_state["stage"], "complete")
        saved = self.repo.get_by_id(self.app.session_state["current_lecture_id"])
        self.assertEqual(saved["segments"], passages)
        self.assertGreaterEqual(saved['metadata']['processing_timings']['summary_seconds'], 0)
        self.assertIn('asr_release_seconds', saved['metadata']['processing_timings'])
        source_table = next(frame.value for frame in self.app.dataframe if 'Passage' in frame.value.columns)
        self.assertEqual(source_table.iloc[0]['Transcript'], 'Database index')

    def test_partial_transcript_requires_acknowledgment(self):
        self.app.session_state["stage"] = "processing"
        self.app.session_state["transcript"] = "partial lecture " * 30
        self.app.session_state["processing_errors"] = ["Missing 30–60 seconds"]
        with patch("ui.processing.summarize_transcript") as generate:
            self.app.run()
            generate.assert_not_called()
        self.assertEqual(len(self.app.exception), 0)
        self.assertTrue(any("available transcript" in c.label for c in self.app.checkbox))

    def test_save_failure_keeps_generated_summary_and_transcript(self):
        self.app.session_state["stage"] = "processing"
        self.app.session_state["transcript"] = "lecture " * 40
        with patch("ui.processing.summarize_transcript", return_value="Generated notes"), \
             patch.object(self.repo, "save", side_effect=RuntimeError("disk unavailable")):
            self.app.run()
        self.assertEqual(len(self.app.exception), 0)
        self.assertEqual(self.app.session_state["summary"], "Generated notes")
        self.assertTrue(self.app.session_state["transcript"])
        self.assertTrue(any(b.label == "Retry saving" for b in self.app.button))
