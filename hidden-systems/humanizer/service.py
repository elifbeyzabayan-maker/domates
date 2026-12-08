"""HTTP service for the humaniser.

Run:  uvicorn humanizer.service:app --host 0.0.0.0 --port 8090
Env:  HUMANIZER_DATA (job folder root, default ./humanizer-data), KOKOROTTS_URL (optional GPU/CPU kokoroTTS server),
      KOKORO_DIR (local kokoro-onnx model folder for CPU fallback), HUMANIZER_API_KEY (optional bearer token).

Endpoints
  GET  /health                      engine in use, versions
  POST /plan        {text}          prosody plan
  POST /tts         {text, voice?, speed?, engine?, postprocess?, post?}         → job result (sync)
  POST /process     multipart: wav file (+ optional script text)                 → job result (sync)
  POST /batch       {jobs:[...]}    queued, returns batch id; GET /batch/{id} for status
  GET  /files/{job}/{name}          download original.wav / processed.wav / *.json
Every job keeps original and processed audio separately. No manual approval between steps.
"""
from __future__ import annotations

import logging
import os
import threading
import uuid

from fastapi import BackgroundTasks, Depends, FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .engines import EngineOptions
from .pipeline import batch, engine, existing_job, tts_job
from .postprocess import PostOptions
from .prosody import plan_dict

logging.basicConfig(level=logging.INFO, format='%(asctime)s %(name)s %(levelname)s %(message)s')
DATA = os.path.abspath(os.environ.get('HUMANIZER_DATA', 'humanizer-data'))
os.makedirs(DATA, exist_ok=True)
app = FastAPI(title='Narration Humanizer', version='1.0')
_lock = threading.Lock()          # one synthesis at a time per process (CPU-bound; scale with replicas)
_batches: dict[str, dict] = {}
ALLOWED = {'original.wav', 'processed.wav', 'plan.json', 'words.json', 'qc.json', 'report.json'}


def auth(authorization: str | None = Header(default=None)):
    key = os.environ.get('HUMANIZER_API_KEY')
    if key and authorization != f'Bearer {key}':
        raise HTTPException(401, 'unauthorized')


class PlanReq(BaseModel):
    text: str = Field(min_length=1, max_length=50000)


class TTSReq(BaseModel):
    text: str = Field(min_length=1, max_length=50000)
    voice: str = 'bm_george'
    speed: float = Field(0.95, ge=0.5, le=2)
    engine: str | None = None             # hangry | local | None (auto)
    plain: bool = False
    apply_pitch: bool = True
    postprocess: bool = True
    post: dict = {}


class BatchReq(BaseModel):
    jobs: list[dict]


def _public(r: dict, job: str) -> dict:
    return {'job': job, 'qc': r['qc'], 'report': r['report'],
            'files': {n: f'/files/{job}/{n}' for n in sorted(ALLOWED) if os.path.exists(os.path.join(DATA, job, n))}}


@app.get('/health')
def health():
    e = engine(os.environ.get('HUMANIZER_ENGINE') or None)
    return {'ok': True, 'engine': getattr(e, 'name', '?'), 'kokorotts_url': os.environ.get('KOKOROTTS_URL') or None}


@app.post('/plan', dependencies=[Depends(auth)])
def plan_ep(r: PlanReq):
    return plan_dict(r.text)


@app.post('/tts', dependencies=[Depends(auth)])
def tts_ep(r: TTSReq):
    job = uuid.uuid4().hex[:12]
    lang = 'en-gb' if r.voice.startswith('b') else 'en-us'
    with _lock:
        res = tts_job(r.text, os.path.join(DATA, job), engine_kind=r.engine,
                      opts=EngineOptions(voice=r.voice, base_speed=r.speed, lang=lang, plain=r.plain, apply_pitch=r.apply_pitch),
                      post=PostOptions(**r.post), postprocess=r.postprocess)
    return _public(res, job)


@app.post('/process', dependencies=[Depends(auth)])
async def process_ep(wav: UploadFile = File(...), script: str | None = Form(default=None)):
    job = uuid.uuid4().hex[:12]
    d = os.path.join(DATA, job)
    os.makedirs(d, exist_ok=True)
    src = os.path.join(d, 'upload.wav')
    with open(src, 'wb') as f:
        f.write(await wav.read())
    try:
        import soundfile as sf
        sf.info(src)
    except Exception:
        raise HTTPException(400, 'upload is not a readable audio file (WAV/FLAC/OGG)')
    with _lock:
        res = existing_job(src, d, script=script)
    return _public(res, job)


def _run_batch(bid: str, jobs: list[dict]):
    _batches[bid]['status'] = 'running'
    for j in jobs:
        j['out_dir'] = os.path.join(DATA, bid, j.get('name') or uuid.uuid4().hex[:8])
    with _lock:
        _batches[bid]['results'] = batch(jobs)
    _batches[bid]['status'] = 'done'


@app.post('/batch', dependencies=[Depends(auth)])
def batch_ep(r: BatchReq, bg: BackgroundTasks):
    bid = 'b' + uuid.uuid4().hex[:11]
    _batches[bid] = {'status': 'queued', 'count': len(r.jobs)}
    bg.add_task(_run_batch, bid, r.jobs)
    return {'batch': bid, 'status_url': f'/batch/{bid}'}


@app.get('/batch/{bid}', dependencies=[Depends(auth)])
def batch_status(bid: str):
    if bid not in _batches:
        raise HTTPException(404)
    return _batches[bid]


@app.get('/files/{job}/{name}', dependencies=[Depends(auth)])
def files(job: str, name: str):
    if name not in ALLOWED or not job.isalnum():
        raise HTTPException(404)
    p = os.path.join(DATA, job, name)
    if not os.path.exists(p):
        raise HTTPException(404)
    return FileResponse(p)
