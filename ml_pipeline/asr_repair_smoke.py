"""Bounded local ASR regression: cached weights, synthetic speech plus a silent tail."""
import json,time
from pathlib import Path
import numpy as np
from faster_whisper.audio import decode_audio
from core.transcriber import _get_model,transcribe_segments,release_model
from config import AUDIO_SAMPLE_RATE,WHISPER_MODEL_SIZE

root=Path('outputs/validation')
audio=decode_audio(str(root/'synthetic_lecture.wav'),sampling_rate=AUDIO_SAMPLE_RATE)
audio=np.concatenate([audio,np.zeros(15*AUDIO_SAMPLE_RATE,dtype=np.float32)])
report={'fixture':'Existing Windows synthetic speech with 15 seconds of appended silence; not the user recording and not a classroom accuracy benchmark','model':WHISPER_MODEL_SIZE,'seconds':len(audio)/AUDIO_SAMPLE_RATE,'runs':[]}
t=time.perf_counter();model=_get_model();report['load_seconds']=round(time.perf_counter()-t,3)
for name in ['previous','repaired']:
 t=time.perf_counter()
 try:
  if name=='previous':
   segments,info=model.transcribe(audio,beam_size=1,language=None,vad_filter=True)
   rows=[{'start':s.start,'end':s.end,'text':s.text.strip()} for s in segments]
  else:
   rows=[s.to_dict() for s in transcribe_segments(audio)]
  result={'profile':name,'wall_seconds':round(time.perf_counter()-t,3),'segments':rows,'error':None}
 except Exception as exc:
  result={'profile':name,'wall_seconds':round(time.perf_counter()-t,3),'error':str(exc)}
 report['runs'].append(result)
 (root/'asr_repair_real_smoke.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
 print(name,result['wall_seconds'],result['error'],flush=True)
release_model()
