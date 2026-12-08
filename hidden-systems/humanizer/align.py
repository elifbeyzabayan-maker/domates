"""Sentence-level alignment for an EXISTING narration WAV.

With a script: plan the script into segments, then map segment boundaries onto the pauses actually present
in the audio (ordered nearest-match on expected positions). Fast, no models, works offline.

Without a script: optional ASR via `faster-whisper` (if installed AND its model is available locally;
set HUMANIZER_ASR_MODEL to a local model directory). Returns word timestamps that are grouped into sentences.
If ASR is unavailable this is reported, not guessed.

Alignment only tells WHERE sentences are. Fixing intonation inside a sentence requires regenerating that
sentence with a TTS engine; filters cannot change how a sentence was intoned.
"""
from __future__ import annotations

import logging
import os
import re

import numpy as np

from .postprocess import silences
from .prosody import plan

log = logging.getLogger('humanizer.align')


def align_with_script(audio: np.ndarray, sr: int, script: str) -> dict:
    segs = plan(script)
    sil = [(a, b) for a, b in silences(audio, sr, thr_db=-42, min_ms=120)]
    dur = len(audio) / sr
    lead = sil[0][1] if sil and sil[0][0] == 0 else 0.0
    tail = dur - sil[-1][0] if sil and sil[-1][1] >= dur - 0.02 else 0.0
    inner = [(a, b) for a, b in sil if a > 0.01 and b < dur - 0.02]
    speech_start, speech_end = lead, dur - tail
    weights = np.array([max(1, len(re.sub(r'\W', '', s.text))) + s.pause_after_ms / 60 for s in segs], dtype=float)
    expected = speech_start + np.cumsum(weights)[:-1] / weights.sum() * (speech_end - speech_start)
    used, bounds = -1, []
    for e in expected:
        best, bd = None, 1e9
        for k in range(used + 1, len(inner)):
            mid = (inner[k][0] + inner[k][1]) / 2
            d = abs(mid - e) - 0.25 * min(1.0, inner[k][1] - inner[k][0])  # prefer longer pauses
            if d < bd:
                best, bd = k, d
        if best is None:
            bounds.append((e, e))
            continue
        used = best
        bounds.append(inner[best])
    out, t = [], speech_start
    for i, s in enumerate(segs):
        end = bounds[i][0] if i < len(bounds) else speech_end
        out.append({'index': i, 'text': s.text, 'start': round(t, 3), 'end': round(end, 3), 'plan': s.to_dict()})
        if i < len(bounds):
            t = bounds[i][1]
    dev = float(np.mean([abs((b[0] + b[1]) / 2 - e) for b, e in zip(bounds, expected)])) if len(bounds) else 0.0
    return {'method': 'script+silence', 'segments': out, 'mean_boundary_shift_s': round(dev, 3),
            'confidence': 'high' if dev < 0.6 else 'medium' if dev < 1.5 else 'low'}


def transcribe(wav_path: str) -> dict | None:
    """Optional ASR. Returns {'text', 'words':[{w,s,e}]} or None if unavailable."""
    model_dir = os.environ.get('HUMANIZER_ASR_MODEL')
    try:
        from faster_whisper import WhisperModel  # type: ignore
    except Exception:
        log.info('ASR unavailable: faster-whisper not installed')
        return None
    if not model_dir or not os.path.isdir(model_dir):
        log.info('ASR unavailable: set HUMANIZER_ASR_MODEL to a local faster-whisper model directory')
        return None
    m = WhisperModel(model_dir, device='auto', compute_type='int8')
    segs, _ = m.transcribe(wav_path, word_timestamps=True)
    words = [{'w': w.word.strip(), 's': w.start, 'e': w.end} for s in segs for w in (s.words or [])]
    return {'text': ' '.join(w['w'] for w in words), 'words': words}


def align_without_script(wav_path: str) -> dict:
    tr = transcribe(wav_path)
    if tr is None:
        return {'method': 'none', 'segments': [], 'error': 'no script and no local ASR model; cannot align'}
    out, cur = [], []
    for w in tr['words']:
        cur.append(w)
        if re.search(r'[.!?]$', w['w']):
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    segs = [{'index': i, 'text': ' '.join(x['w'] for x in g), 'start': g[0]['s'], 'end': g[-1]['e'],
             'plan': plan(' '.join(x['w'] for x in g))[0].to_dict()} for i, g in enumerate(out)]
    return {'method': 'asr', 'segments': segs, 'transcript': tr['text']}
