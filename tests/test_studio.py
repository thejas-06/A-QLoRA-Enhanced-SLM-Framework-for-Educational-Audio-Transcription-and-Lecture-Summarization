"""HTTP contract and job recovery checks using an isolated lecture library."""
import asyncio
import json
from pathlib import Path
import tempfile
from threading import Event
from unittest.mock import patch

from tornado.testing import AsyncHTTPTestCase, gen_test

from tests.mysql_fixture import temporary_repository
from studio.server import application
from studio.service import Studio


class StudioTests(AsyncHTTPTestCase):
    def get_app(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        root = Path(self.directory.name)
        self.studio = Studio(temporary_repository(self), root / 'audio')
        self.addCleanup(self.studio.executor.shutdown)
        return application(self.studio)

    def post(self, url, data, **headers):
        return self.fetch('/api/v1' + url, method='POST', body=data,
                          headers={'X-Studio-Request': '1', **headers})

    def test_origin_and_invalid_file(self):
        self.assertEqual(self.post('/jobs?filename=a.wav', b'file', Origin='https://elsewhere.test').code, 403)
        self.assertEqual(self.post('/jobs?filename=a.exe', b'file').code, 400)
        self.assertEqual(self.fetch('/api/v1/lectures/999').code, 404)
        self.assertEqual(self.fetch('/').code, 200)

    def test_library_pdf_and_audio_range(self):
        (self.studio.media / 'lecture.wav').write_bytes(b'RIFFaudio')
        lid = self.studio.repo.save('source', 'Lecture notes', metadata={'studio_audio':'lecture.wav'})
        url = f'/api/v1/lectures/{lid}'
        self.assertEqual(json.loads(self.fetch(url).body)['audio_parts'], 1)
        response = self.fetch(url + '/audio', headers={'Range':'bytes=0-3'})
        self.assertEqual((response.code, response.body), (206, b'RIFF'))
        self.assertTrue(self.fetch(url + '/pdf').body.startswith(b'%PDF'))
        self.assertEqual(json.loads(self.fetch('/api/v1/lectures').body)['stats']['total_lectures'], 1)

    def test_busy_worker_keeps_original_job(self):
        release = Event()
        try:
            job = self.studio.submit(release.wait, 5)
            result = self.post('/jobs?filename=b.wav', b'another upload')
            self.assertEqual(result.code, 409)
            self.assertEqual(self.studio.status()['id'], job['id'])
            self.assertFalse(list(self.studio.media.glob('*.wav')))
        finally:
            release.set()

    def test_sharing_requires_explicit_confirmation(self):
        lid = self.studio.repo.save('source', 'Notes', 'Course')
        with patch('export.telegram_sender.send_summary', return_value=(True, 'Sent')) as delivery:
            url = f'/lectures/{lid}/share'
            self.assertEqual(self.post(url, '{}').code, 400)
            delivery.assert_not_called()
            self.assertEqual(self.post(url, '{"confirmed":true}').code, 200)
            delivery.assert_called_once_with('Notes', 'Course')

    def test_failed_generation_preserves_correction_for_retry(self):
        lid = self.studio.repo.save('prior', 'Prior notes', metadata={'studio_audio':'source.wav'})
        text = 'These are the corrected words in the lecture. ' * 6
        with patch('core.summarizer.summarize_transcript', side_effect=RuntimeError('Model offline')), patch('core.llm_client.unload_model'):
            self.assertEqual(self.post(f'/lectures/{lid}/notes', json.dumps({'transcript':text})).code, 202)
            self.studio.future.result(10)
        job = self.studio.status()
        self.assertEqual(job['stage'], 'failed')
        draft = self.studio.repo.get_by_id(job['lecture_id'])
        self.assertEqual(draft['metadata']['studio_audio'], 'source.wav')
        self.assertEqual(draft['metadata']['revision_status'], 'needs_summary')
        self.assertEqual(self.studio.repo.get_by_id(lid)['summary'], 'Prior notes')
        with patch('core.summarizer.summarize_transcript', return_value='Revised notes'), patch('core.llm_client.unload_model'):
            self.assertEqual(self.post(f"/lectures/{draft['id']}/notes", '{}').code, 202)
            self.studio.future.result(10)
        self.assertEqual(self.studio.repo.get_by_id(draft['id'])['summary'], 'Revised notes')

    def test_interrupted_capture_can_download_retained_audio(self):
        job_id = 'abc123'
        (self.studio.media / 'test.wav').write_bytes(b'RIFFaudio')
        self.studio.receipt.write_text(json.dumps(dict(id=job_id, stage='transcribing', audio_file='test.wav')))
        self.studio.job = self.studio.restore_job()
        self.assertEqual(self.studio.status()['stage'], 'failed')
        self.assertEqual(self.fetch('/api/v1/jobs/abc123/audio').body, b'RIFFaudio')
        self.assertEqual(self.fetch('/api/v1/jobs/abc124/audio').code, 404)

    def test_invalid_job_receipt_does_not_block_startup(self):
        for invalid in ('{', 'null', '[]', '{}', '{"id":"abc","stage":"unknown"}'):
            with self.subTest(invalid=invalid):
                self.studio.receipt.write_text(invalid)
                self.assertIsNone(self.studio.restore_job())

    def test_failed_receipt_write_does_not_replace_previous_job(self):
        self.studio.submit(lambda: None)
        self.studio.future.result(5)
        previous = self.studio.status()
        with patch.object(self.studio, 'persist', side_effect=OSError('disk full')):
            with self.assertRaises(OSError):
                self.studio.submit(lambda: None)
        self.assertEqual(self.studio.status(), previous)

    def test_new_upload_records_recovery_path_before_worker_starts(self):
        with patch.object(self.studio, 'ingest') as ingest:
            upload = self.post('/jobs?filename=lecture.wav', b'audio')
            self.studio.future.result(5)
        self.assertEqual(upload.code, 202)
        queued = json.loads(upload.body)
        self.assertEqual(queued['stage'], 'queued')
        self.assertEqual(queued['audio_file'], ingest.call_args.args[0].name)

    @gen_test
    async def test_job_status_remains_responsive_during_library_read(self):
        entered, release = Event(), Event()

        def slow_read():
            entered.set()
            if not release.wait(4):
                raise TimeoutError('Library read blocked the event loop.')
            return []

        with patch.object(self.studio.repo, 'get_all', side_effect=slow_read):
            listing = self.http_client.fetch(self.get_url('/api/v1/lectures'))
            try:
                self.assertTrue(await asyncio.to_thread(entered.wait, 2))
                status = await self.http_client.fetch(self.get_url('/api/v1/jobs'))
                self.assertEqual(status.code, 200)
            finally:
                release.set()
                await listing
