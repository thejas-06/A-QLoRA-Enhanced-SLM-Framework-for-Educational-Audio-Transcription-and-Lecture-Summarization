"""Single-worker orchestration for the studio. Store the transcript before inference."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from pathlib import Path
import json
import logging
import threading
import time
import uuid

from config import (OLLAMA_MODEL, OUTPUTS_DIR, MIN_TRANSCRIPT_WORDS, WHISPER_MODEL_SIZE,
                    WHISPER_LANGUAGE, WHISPER_BEAM_SIZE, WHISPER_WORD_TIMESTAMPS)
from core.revisions import source_hash
from core.transcript import transcript_text


class Busy(Exception):
    pass


class Studio:
    def __init__(self, repository, media):
        self.repo = repository
        self.media = Path(media).resolve()
        self.media.mkdir(parents=True, exist_ok=True)
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="lecture")
        self.lock = threading.RLock()
        self.receipt = self.media / 'latest-job.json'
        self.job = self.restore_job()
        self.future = None

    def restore_job(self):
        try:
            job = json.loads(self.receipt.read_text(encoding='utf-8'))
            if not isinstance(job, dict) or not isinstance(job.get('id'), str):
                raise ValueError('Missing job ID')
            if job.get('stage') not in ('queued', 'transcribing', 'summarizing', 'complete', 'failed'):
                raise ValueError('Unknown job stage')
        except FileNotFoundError:
            return None
        except ValueError:
            logging.getLogger(__name__).warning('Ignoring unreadable job status at %s', self.receipt)
            return None
        if type(job.get('progress')) is not int:
            job['progress'] = 0
        job.setdefault('message', '')
        job.setdefault('lecture_id', None)
        if job['stage'] not in ('complete', 'failed'):
            job.update(stage='failed', message='Processing stopped when the studio closed. Open the saved transcript or import the audio again.')
        return job

    def persist(self):
        temp = self.receipt.with_suffix('.tmp')
        temp.write_text(json.dumps(self.job), encoding='utf-8')
        temp.replace(self.receipt)

    def status(self):
        with self.lock:
            return dict(self.job) if self.job else None

    def update(self, **values):
        with self.lock:
            transition = any(k in values for k in ('stage', 'lecture_id', 'audio_file'))
            self.job.update(values)
            if transition:
                self.persist()

    def require_idle(self):
        with self.lock:
            if self.future and not self.future.done():
                raise Busy('Another lecture is processing.')

    def submit(self, fn, *args, lecture_id=None, audio_file=None):
        with self.lock:
            self.require_idle()
            previous = self.job
            self.job = dict(id=uuid.uuid4().hex, stage='queued', progress=0, message='Queued',
                            lecture_id=lecture_id, audio_file=audio_file)
            try:
                self.persist()
            except OSError:
                self.job = previous
                raise
            self.future = self.executor.submit(self._run, fn, args)
            return dict(self.job)

    def _run(self, fn, args):
        try:
            fn(*args)
            self.update(stage='complete', progress=100, message='Notes ready')
        except Exception as exc:
            self.update(stage='failed', message=str(exc)[:700] or 'Processing failed')

    def audio_parts(self, lecture):
        meta = lecture['metadata']
        if meta.get('studio_audio'):
            path = (self.media / Path(meta['studio_audio']).name).resolve()
            return [path] if path.is_relative_to(self.media) and path.is_file() else []
        if not meta.get('audio_manifest'):
            return []
        root = (Path(OUTPUTS_DIR) / 'recordings').resolve()
        manifest = Path(meta['audio_manifest']).resolve()
        if not manifest.is_relative_to(root) or manifest.name != 'manifest.json':
            return []
        try:
            blocks = json.loads(manifest.read_text(encoding='utf-8'))['blocks']
            files = [(manifest.parent / block['file']).resolve() for block in blocks]
            return [p for p in files if p.is_relative_to(manifest.parent) and p.suffix == '.wav' and p.is_file()]
        except (OSError, ValueError, KeyError, TypeError):
            return []

    def ingest(self, path, title, model, vocabulary='', detailed=False, retain=True):
        from core.file_processor import process_audio_file_detailed
        from core.transcriber import release_model
        started = time.perf_counter()
        try:
            self.update(stage='transcribing', message='Transcribing audio', audio_file=path.name if retain else None)
            settings = dict(language=WHISPER_LANGUAGE, hotwords=vocabulary or None,
                            beam_size=5 if detailed else WHISPER_BEAM_SIZE,
                            word_timestamps=detailed or WHISPER_WORD_TIMESTAMPS)
            segments, quality = process_audio_file_detailed(str(path), lambda p: self.update(progress=int(p*65)), **settings)
            text = transcript_text(segments)
            rows = [s.to_dict() for s in segments]
            meta = dict(revision_status='needs_summary', transcript_revision=0,
                        source_hash=source_hash(text, rows), studio_audio=path.name if retain else None,
                        audio_quality=asdict(quality), asr_settings=dict(settings, model=WHISPER_MODEL_SIZE),
                        processing_timings={'asr_seconds': round(time.perf_counter()-started, 2)})
            lid = self.repo.save(text, '', title, round(quality.duration_seconds), rows, meta)
        finally:
            if not retain:
                path.unlink(missing_ok=True)
            release_model()
        self.generate(lid, model)

    def generate(self, lid, model=OLLAMA_MODEL):
        from core.summarizer import summarize_transcript
        from core.llm_client import unload_model, generation_profile
        from core.source_notes import SOURCE_NOTES_REVISION
        from core.prompts import PROMPT_REVISION
        lecture = self.repo.get_by_id(lid)
        self.update(stage='summarizing', progress=66, message='Writing lecture notes', lecture_id=lid)
        if lecture['word_count'] < MIN_TRANSCRIPT_WORDS:
            raise ValueError(f"Transcript saved with {lecture['word_count']} words. Notes require at least {MIN_TRANSCRIPT_WORDS}.")
        docs = []
        start = time.perf_counter()
        try:
            notes = summarize_transcript(lecture['transcript'], model=model, segments=lecture['segments'],
                    evidence_callback=docs.append, resume=True,
                    progress_callback=lambda i,n,msg: self.update(message=msg,progress=66+int(32*i/max(n,1))))
        finally:
            unload_model(model)
        meta = dict(lecture['metadata'], model=model, generation_profile=generation_profile(model),
                    prompt_revision=SOURCE_NOTES_REVISION if docs else PROMPT_REVISION,
                    source_notes=docs[0] if docs else None)
        if docs:
            meta['generation_calls'] = len(docs[0].get('generation_calls', []))
        meta['processing_timings'] = dict(meta.get('processing_timings') or {}, summary_seconds=round(time.perf_counter()-start,2))
        if meta.get('revision_status') == 'needs_summary':
            self.repo.complete_correction(lid, notes, meta, source_hash(lecture['transcript'],lecture['segments']))
        else:
            meta['source_lecture_id'] = lid
            lid = self.repo.save(lecture['transcript'], notes, lecture['subject'], lecture['duration_seconds'], lecture['segments'],meta)
        self.update(lecture_id=lid)

