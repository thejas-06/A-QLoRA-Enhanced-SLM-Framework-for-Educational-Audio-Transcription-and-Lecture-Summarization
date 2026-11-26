"""Same-origin studio API and static frontend for a single local operator."""
import argparse
import asyncio
import json
from pathlib import Path
import uuid

import tornado.httpserver
import tornado.web as web
from mysql.connector import Error as MySQLError

from config import (MYSQL_DATABASE, OUTPUTS_DIR, OLLAMA_MODEL, OLLAMA_MODELS, WHISPER_MODEL_SIZE,
                    get_telegram_chat_id, get_telegram_token)
from core.database import LectureRepository
from core.llm_client import list_models
from studio.service import Busy, Studio

ASSETS = Path(__file__).with_name('static')
LIMIT = 128 * 1024 * 1024
AUDIO = {'.wav','.mp3','.m4a','.aac','.ogg','.flac','.webm','.mp4'}


class API(web.RequestHandler):
    @property
    def studio(self):
        return self.settings['studio']

    def prepare(self):
        if self.request.host_name not in ('localhost','127.0.0.1','::1'):
            raise web.HTTPError(403)
        self.set_header('Cache-Control','no-store')
        if self.request.method == 'POST':
            origin = self.request.headers.get('Origin')
            if origin and origin != self.request.protocol + '://' + self.request.host:
                raise web.HTTPError(403)
            if self.request.headers.get('X-Studio-Request') != '1':
                raise web.HTTPError(403)

    def write_error(self, status_code, **kwargs):
        if isinstance(kwargs.get('exc_info', (None, None))[1], MySQLError):
            self.set_status(503)
            self.finish({'error': 'Lecture storage is unavailable. Check the local MySQL connection.'})
            return
        self.finish({'error':self._reason})

    async def lecture(self, lid):
        item = await asyncio.to_thread(self.studio.repo.get_by_id, int(lid))
        if item is None:
            raise web.HTTPError(404, reason='Lecture could not be found.')
        return item

    def body(self):
        try:
            value = json.loads(self.request.body)
            if not isinstance(value,dict):
                raise ValueError()
            return value
        except ValueError:
            raise web.HTTPError(400, reason='Expected a JSON object.')

    def model(self, name):
        if name not in (OLLAMA_MODEL,*OLLAMA_MODELS):
            raise web.HTTPError(400, reason='Select an available model profile.')
        return name

    def accepted(self, job):
        self.set_status(202)
        self.finish(job)

    def check_idle(self):
        try:
            self.studio.require_idle()
        except Busy as exc:
            raise web.HTTPError(409, reason=str(exc)) from exc


class Library(API):
    async def get(self):
        lectures = await asyncio.to_thread(self.studio.repo.get_all)
        stats = {'total_lectures': len(lectures),
                 'total_seconds': sum(row['duration_seconds'] for row in lectures),
                 'total_words': sum(row['word_count'] for row in lectures)}
        self.finish({'lectures': lectures, 'stats': stats})


class Lecture(API):
    async def get(self,lid):
        lecture = await self.lecture(lid)
        lecture['audio_parts'] = len(await asyncio.to_thread(self.studio.audio_parts, lecture))
        lecture['sharing_enabled'] = bool(get_telegram_token() and get_telegram_chat_id())
        self.finish(lecture)


class Health(API):
    async def get(self):
        try:
            await asyncio.to_thread(self.studio.repo.check_connection)
            database_online = True
        except MySQLError:
            database_online = False
        try:
            installed = {m['name'] for m in await asyncio.to_thread(list_models)}
            online = True
        except RuntimeError:
            installed, online = set(), False
        models = [m for m in dict.fromkeys((OLLAMA_MODEL,*OLLAMA_MODELS)) if m in installed or m+':latest' in installed]
        self.finish({'online': online, 'default': OLLAMA_MODEL, 'models':models,
                     'speech_model': WHISPER_MODEL_SIZE,
                     'database': {'engine': 'MySQL', 'online': database_online}})


class Job(API):
    def get(self):
        self.finish({'job':self.studio.status()})

    async def post(self):
        suffix = Path(self.get_query_argument('filename','')).suffix.lower()
        if suffix not in AUDIO or not self.request.body:
            raise web.HTTPError(400, reason='Choose a supported, nonempty audio file.')
        title = self.get_query_argument('title','').strip()[:180] or 'Untitled lecture'
        model = self.model(self.get_query_argument('model',OLLAMA_MODEL))
        path = self.studio.media / (uuid.uuid4().hex + suffix)
        retain = self.get_query_argument('retain', 'true') == 'true'
        async with self.settings['submission_lock']:
            self.check_idle()
            try:
                await asyncio.to_thread(path.write_bytes, self.request.body)
                job = await asyncio.to_thread(self.studio.submit, self.studio.ingest, path, title, model,
                    self.get_query_argument('vocabulary', '')[:400],
                    self.get_query_argument('detailed', 'false') == 'true', retain,
                    audio_file=path.name if retain else None)
            except Exception:
                path.unlink(missing_ok=True)
                raise
        self.accepted(job)


class Revise(API):
    async def post(self,lid):
        original = await self.lecture(lid)
        body = self.body()
        model = self.model(body.get('model',OLLAMA_MODEL))
        if original['metadata'].get('processing_errors') or original['metadata'].get('capture_warnings'):
            if body.get('acknowledge_gaps') is not True:
                raise web.HTTPError(400,reason='Review the capture warnings before generating.')
        async with self.settings['submission_lock']:
            self.check_idle()
            if 'segments' in body or 'transcript' in body:
                try:
                    lid = await asyncio.to_thread(self.studio.repo.save_correction, int(lid),
                        segments=body.get('segments'), transcript=body.get('transcript'))
                except (TypeError,ValueError,AttributeError) as exc:
                    raise web.HTTPError(400,reason=str(exc))
            job = await asyncio.to_thread(self.studio.submit, self.studio.generate, int(lid), model, lecture_id=int(lid))
        self.accepted(job)


class Audio(web.StaticFileHandler):
    async def get(self, lid, include_body=True):
        if self.request.host_name not in ('localhost', '127.0.0.1', '::1'):
            raise web.HTTPError(403)
        studio = self.settings['studio']
        lecture = await asyncio.to_thread(studio.repo.get_by_id, int(lid))
        parts = await asyncio.to_thread(studio.audio_parts, lecture) if lecture else []
        try:
            part = int(self.get_query_argument('part', '0'))
        except ValueError:
            raise web.HTTPError(400)
        if not 0 <= part < len(parts):
            raise web.HTTPError(404)
        path = parts[part]
        self.root = str(path.parent)
        self.set_header('Cache-Control', 'private, no-store')
        await super().get(path.name, include_body)


class Pdf(API):
    async def get(self,lid):
        from export.pdf_exporter import summary_pdf_bytes
        lecture = await self.lecture(lid)
        if not lecture['summary']:
            raise web.HTTPError(409,reason='Generate notes before exporting.')
        content = await asyncio.to_thread(summary_pdf_bytes, lecture['summary'])
        self.set_header('Content-Type','application/pdf')
        self.set_header('Content-Disposition',f'attachment; filename="lecture-{lid}.pdf"')
        self.finish(content)


class Share(API):
    async def post(self, lid):
        from export.telegram_sender import send_summary
        lecture = await self.lecture(lid)
        if self.body().get('confirmed') is not True:
            raise web.HTTPError(400, reason='Confirm sharing this lecture with the configured Telegram chat.')
        if not lecture['summary']:
            raise web.HTTPError(409, reason='Generate notes before sharing.')
        success, _ = await asyncio.to_thread(send_summary, lecture['summary'], lecture['subject'])
        if not success:
            raise web.HTTPError(502, reason='Delivery was not confirmed. Check the chat and bot configuration.')
        self.finish({'delivered': True})


class RecoveryAudio(web.StaticFileHandler):
    async def get(self, job_id, include_body=True):
        if self.request.host_name not in ('localhost', '127.0.0.1', '::1'):
            raise web.HTTPError(403)
        job = self.settings['studio'].status() or {}
        name = Path(job.get('audio_file') or '').name
        if job.get('id') != job_id or not name or job.get('stage') != 'failed':
            raise web.HTTPError(404)
        self.set_header('Content-Disposition', f'attachment; filename="recording{Path(name).suffix}"')
        self.set_header('Cache-Control', 'private, no-store')
        await super().get(name, include_body)


def application(studio):
    base = '/api/v1'
    return web.Application([(base+'/lectures',Library),(base+r'/lectures/([0-9]+)',Lecture),
        (base+r'/lectures/([0-9]+)/notes',Revise),(base+r'/lectures/([0-9]+)/audio',Audio,{'path':str(studio.media)}),
        (base+r'/lectures/([0-9]+)/pdf',Pdf),(base+r'/lectures/([0-9]+)/share',Share),
        (base+'/jobs',Job),(base+'/health',Health),
        (base+r'/jobs/([a-f0-9]+)/audio',RecoveryAudio,{'path':str(studio.media)}),
        (r'/(.*)',web.StaticFileHandler,{'path':str(ASSETS),'default_filename':'index.html'})],
        studio=studio, submission_lock=asyncio.Lock())


async def serve(port, database, media_dir):
    studio = Studio(LectureRepository(database), media_dir)
    server = tornado.httpserver.HTTPServer(application(studio),max_body_size=LIMIT,max_buffer_size=LIMIT+65536)
    server.listen(port,address='127.0.0.1')
    print(f'Lecture Studio is ready at http://127.0.0.1:{port}',flush=True)
    try:
        await asyncio.Event().wait()
    finally:
        server.stop()
        studio.executor.shutdown(wait=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--port',type=int,default=8765)
    parser.add_argument('--database',default=MYSQL_DATABASE, help='MySQL schema name')
    parser.add_argument('--media-dir',default=Path(OUTPUTS_DIR)/'studio_audio',type=Path)
    asyncio.run(serve(**vars(parser.parse_args())))

