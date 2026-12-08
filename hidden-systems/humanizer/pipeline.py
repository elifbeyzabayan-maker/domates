"""End-to-end jobs. No manual approval between steps; every job writes its artefacts to one folder:

  original.wav   raw engine output (assembled with planned pauses, no EQ/compression/loudness)
  processed.wav  humanised master
  plan.json      prosody plan per segment
  words.json     word timings (for captions), on processed.wav's timeline
  qc.json        quality-control report of processed.wav
  report.json    timings, engine, options, post-processing report
"""
from __future__ import annotations

import json
import logging
import os
import time
from dataclasses import asdict

import numpy as np
import soundfile as sf

from . import qc as qcmod
from .align import align_with_script, align_without_script, transcribe
from .engines import EngineOptions, make_engine
from .narrate import narrate
from .postprocess import PostOptions, process, segments_after_cuts

log = logging.getLogger('humanizer.pipeline')
_ENGINES: dict = {}


def engine(kind: str | None):
    key = kind or 'auto'
    if key not in _ENGINES:
        _ENGINES[key] = make_engine(kind)
    return _ENGINES[key]


def _shift_words(words: list[dict], cuts: list) -> list[dict]:
    out = []
    for w in words:
        sh = sum(r for at, r in cuts if at < w['s'])
        out.append({**w, 's': round(w['s'] - sh, 3), 'e': round(w['e'] - sh, 3)})
    return out


def _write(out_dir: str, name: str, obj) -> None:
    with open(os.path.join(out_dir, name), 'w') as f:
        json.dump(obj, f, indent=2, default=float)


def tts_job(text: str, out_dir: str, *, engine_kind: str | None = None, opts: EngineOptions | None = None,
            post: PostOptions | None = None, postprocess: bool = True, asr_check: bool = False) -> dict:
    os.makedirs(out_dir, exist_ok=True)
    opts = opts or EngineOptions()
    post = post or PostOptions()
    eng = engine(engine_kind)
    t0 = time.time()
    nar = narrate(text, eng, opts)
    sf.write(os.path.join(out_dir, 'original.wav'), nar.audio, nar.sr, subtype='PCM_16')
    t_synth = time.time() - t0
    segs, words, prep = nar.segments, nar.words, None
    out_audio = nar.audio
    if postprocess:
        t1 = time.time()
        out_audio, prep = process(nar.audio, nar.sr, nar.segments, post)
        segs = segments_after_cuts(nar.segments, prep['silence_cuts'])
        words = _shift_words(nar.words, prep['silence_cuts'])
        prep['seconds'] = round(time.time() - t1, 2)
    proc_path = os.path.join(out_dir, 'processed.wav')
    sf.write(proc_path, out_audio, nar.sr, subtype='PCM_16')
    tr = transcribe(proc_path) if asr_check else None
    q = qcmod.check(out_audio, nar.sr, segments=segs, wav_path=proc_path, target_lufs=post.target_lufs,
                    transcript=tr['text'] if tr else None, script=text if tr else None)
    _write(out_dir, 'plan.json', [s['plan'] for s in nar.segments])
    _write(out_dir, 'words.json', words)
    _write(out_dir, 'qc.json', q)
    rep = {'engine': nar.engine, 'engine_options': asdict(opts), 'postprocess': prep,
           'seconds_synthesis': round(t_synth, 2), 'seconds_total': round(time.time() - t0, 2),
           'audio_seconds': round(len(out_audio) / nar.sr, 2), 'segments': segs, 'qc_overall': q['overall']}
    _write(out_dir, 'report.json', rep)
    log.info('job %s: %s, QC %s', out_dir, nar.engine, q['overall'])
    return {'out_dir': out_dir, 'words': words, 'segments': segs, 'qc': q, 'report': rep}


def existing_job(wav_path: str, out_dir: str, *, script: str | None = None, post: PostOptions | None = None) -> dict:
    """Humanise an already generated WAV. Saves original + processed separately. Never changes intonation."""
    os.makedirs(out_dir, exist_ok=True)
    post = post or PostOptions()
    a, sr = sf.read(wav_path, dtype='float32', always_2d=False)
    if a.ndim > 1:
        a = a.mean(axis=1)
    sf.write(os.path.join(out_dir, 'original.wav'), a, sr, subtype='PCM_16')
    al = align_with_script(a, sr, script) if script else align_without_script(wav_path)
    segs = al.get('segments') or None
    out, prep = process(a, sr, segs, post)
    proc = os.path.join(out_dir, 'processed.wav')
    sf.write(proc, out, sr, subtype='PCM_16')
    segs2 = segments_after_cuts(segs, prep['silence_cuts']) if segs else None
    q = qcmod.check(out, sr, segments=segs2, wav_path=proc, target_lufs=post.target_lufs)
    regen = [s['index'] for s in (segs2 or []) if any(
        o.get('segment') == s['index'] for o in q.get('voice_consistency', {}).get('outliers', []))]
    rep = {'alignment': {k: v for k, v in al.items() if k != 'segments'}, 'postprocess': prep, 'qc_overall': q['overall'],
           'segments': segs2, 'suggest_regenerate_segments': regen,
           'note': 'Filters do not change intonation. Regenerate flagged segments with a TTS engine if needed.'}
    _write(out_dir, 'qc.json', q)
    _write(out_dir, 'report.json', rep)
    return {'out_dir': out_dir, 'qc': q, 'report': rep}


def batch(jobs: list[dict], retries: int = 2) -> list[dict]:
    """jobs: [{type:'tts', text, out_dir, ...} | {type:'existing', wav, out_dir, script?}]. Retries each failed job."""
    results = []
    for j in jobs:
        for attempt in range(1, retries + 2):
            try:
                if j.get('type', 'tts') == 'tts':
                    r = tts_job(j['text'], j['out_dir'], engine_kind=j.get('engine'),
                                opts=EngineOptions(**j.get('options', {})), post=PostOptions(**j.get('post', {})),
                                postprocess=j.get('postprocess', True))
                else:
                    r = existing_job(j['wav'], j['out_dir'], script=j.get('script'), post=PostOptions(**j.get('post', {})))
                results.append({'ok': True, 'out_dir': j['out_dir'], 'qc': r['qc']['overall']})
                break
            except Exception as e:  # noqa: BLE001
                log.exception('job failed (attempt %d): %s', attempt, j.get('out_dir'))
                if attempt > retries:
                    results.append({'ok': False, 'out_dir': j.get('out_dir'), 'error': str(e)})
                else:
                    time.sleep(2 * attempt)
    return results


def peak_normalised(a: np.ndarray) -> np.ndarray:
    p = float(np.max(np.abs(a))) if len(a) else 0
    return a / p * 0.89 if p > 0 else a
