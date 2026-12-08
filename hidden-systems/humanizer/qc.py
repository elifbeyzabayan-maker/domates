"""Automated quality control for narration audio.

Checks (each returns ok | warn | fail with numbers):
  clipping, loudness (integrated vs target, per-segment spread), abrupt cuts, excessive silence,
  unnatural pauses (between segments), voice consistency (per-segment median F0 + spectral centroid),
  words (missing/duplicated) when a transcript is available (optional ASR).
"""
from __future__ import annotations

import difflib
import json
import re
import subprocess

import numpy as np

from .postprocess import clip_runs, silences


def integrated_lufs(wav_path: str) -> float | None:
    r = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', wav_path, '-af', 'ebur128=peak=true', '-f', 'null', '-'],
                       capture_output=True, text=True)
    m = re.findall(r'I:\s+(-?[\d.]+) LUFS', r.stderr)
    return float(m[-1]) if m else None


def true_peak_db(wav_path: str) -> float | None:
    r = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', wav_path, '-af', 'ebur128=peak=true', '-f', 'null', '-'],
                       capture_output=True, text=True)
    m = re.findall(r'Peak:\s+(-?[\d.]+|-inf) dBFS', r.stderr)
    return float(m[-1]) if m and m[-1] != '-inf' else None


def _f0_median(x: np.ndarray, sr: int, fmin: float = 65, fmax: float = 320) -> float | None:
    """Median F0 over voiced frames (normalised autocorrelation). Enough to spot a voice drift, not a pitch tracker."""
    f = int(0.04 * sr)
    hop = int(0.02 * sr)
    lo, hi = int(sr / fmax), int(sr / fmin)
    vals = []
    for i in range(0, len(x) - f, hop):
        fr = x[i:i + f] - x[i:i + f].mean()
        e = np.dot(fr, fr)
        if e < 1e-4:
            continue
        ac = np.correlate(fr, fr, 'full')[f - 1:]
        ac = ac / (ac[0] + 1e-12)
        seg = ac[lo:hi]
        if len(seg) == 0:
            continue
        k = int(np.argmax(seg))
        if seg[k] > 0.5:
            vals.append(sr / (lo + k))
    return float(np.median(vals)) if len(vals) >= 5 else None


def _centroid(x: np.ndarray, sr: int) -> float:
    spec = np.abs(np.fft.rfft(x * np.hanning(len(x)))) if len(x) else np.zeros(1)
    f = np.fft.rfftfreq(len(x), 1 / sr) if len(x) else np.zeros(1)
    return float((spec * f).sum() / (spec.sum() + 1e-12))


def check(audio: np.ndarray, sr: int, *, segments: list[dict] | None = None, wav_path: str | None = None,
          target_lufs: float = -16.0, transcript: str | None = None, script: str | None = None) -> dict:
    res: dict = {}

    def put(name, status, **kw):
        res[name] = {'status': status, **kw}

    # clipping
    n = clip_runs(audio)
    peak = float(np.max(np.abs(audio))) if len(audio) else 0
    put('clipping', 'fail' if n else ('warn' if peak > 0.99 else 'ok'), clipped_runs=n, sample_peak=round(peak, 3))

    # loudness
    if wav_path:
        lufs, tp = integrated_lufs(wav_path), true_peak_db(wav_path)
        st = 'ok'
        if lufs is None or abs(lufs - target_lufs) > 1.5:
            st = 'warn'
        if tp is not None and tp > -1.0:
            st = 'fail'
        put('loudness', st, integrated_lufs=lufs, target=target_lufs, true_peak_dbtp=tp)
    if segments:
        dbs = []
        for s in segments:
            x = audio[int(s['start'] * sr): int(s['end'] * sr)]
            if len(x) > sr * 0.3:
                dbs.append(20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-12))
        spread = float(np.std(dbs)) if dbs else 0.0
        put('loudness_consistency', 'ok' if spread < 2.0 else 'warn' if spread < 3.5 else 'fail',
            segment_rms_std_db=round(spread, 2))

    # abrupt cuts: sudden onset/offset energy at segment edges, and global sample jumps
    abrupt = []
    if segments:
        q, w = int(0.003 * sr), int(0.001 * sr)
        for s in segments:
            i, j = int(s['start'] * sr), int(s['end'] * sr)
            # instant onset: quiet just before, loud within 1 ms
            if q <= i and i + w < len(audio) and np.max(np.abs(audio[i - q:i])) < 0.01 and np.max(np.abs(audio[i:i + w])) > 0.15:
                abrupt.append({'at': s['start'], 'edge': 'start'})
            # instant offset: loud in the last 1 ms, quiet right after
            if w <= j and j + q < len(audio) and np.max(np.abs(audio[j - w:j])) > 0.15 and np.max(np.abs(audio[j:j + q])) < 0.01:
                abrupt.append({'at': s['end'], 'edge': 'end'})
    # a sample jump is a click only where it is not explained by loud speech around it
    clicks = []
    if len(audio) > 1:
        w = int(0.01 * sr)
        for i in np.where(np.abs(np.diff(audio)) > 0.5)[0][:200]:
            local = audio[max(0, i - w): i - 2]
            if len(local) and np.sqrt(np.mean(local ** 2)) < 0.03:
                clicks.append(round(i / sr, 3))
    put('abrupt_cuts', 'ok' if not abrupt and not clicks else 'warn', edges=abrupt[:10], clicks_at_s=clicks[:10])

    # excessive silence
    sil = silences(audio, sr)
    dur = len(audio) / sr
    long_internal = [(round(a, 2), round(b - a, 2)) for a, b in sil if b - a > 1.5 and a > 0.01 and b < dur - 0.02]
    lead = sil[0][1] if sil and sil[0][0] == 0 else 0
    tail = dur - sil[-1][0] if sil and sil[-1][1] >= dur - 0.02 else 0
    st = 'ok' if not long_internal and lead < 0.6 and tail < 0.8 else 'warn'
    put('silence', st, long_internal=long_internal, lead_s=round(lead, 2), tail_s=round(tail, 2))

    # unnatural pauses between segments
    if segments and len(segments) > 1:
        odd = []
        for a, b in zip(segments, segments[1:]):
            gap = b['start'] - a['end']
            kind_stop = re.search(r'[.!?]["”’)]?$', a['text'].strip()) is not None
            if gap > 1.4 or (kind_stop and gap < 0.15):
                odd.append({'after': a['text'][-30:], 'gap_s': round(gap, 2)})
        put('pauses', 'ok' if not odd else 'warn', unnatural=odd)

    # voice consistency
    if segments:
        f0s, cents = [], []
        for s in segments:
            x = audio[int(s['start'] * sr): int(s['end'] * sr)]
            if len(x) < sr * 0.8:
                continue
            f0 = _f0_median(x, sr)
            if f0:
                f0s.append((s['index'], f0))
            if len(x) >= sr * 3:  # spectral brightness depends on phoneme content; only meaningful on longer audio
                cents.append((s['index'], _centroid(x, sr)))
        drift = []
        if f0s:
            med = np.median([v for _, v in f0s])
            for i, v in f0s:
                st_dev = 12 * np.log2(v / med)
                if abs(st_dev) > 3:
                    drift.append({'segment': i, 'f0_semitones_from_median': round(float(st_dev), 2)})
        if cents:
            cm = np.median([v for _, v in cents])
            for i, v in cents:
                if len(cents) >= 3 and abs(v / cm - 1) > 0.4:
                    drift.append({'segment': i, 'centroid_ratio': round(float(v / cm), 2)})
        put('voice_consistency', 'ok' if not drift else 'warn', median_f0_hz=round(float(np.median([v for _, v in f0s])), 1) if f0s else None,
            outliers=drift)

    # words (needs a transcript from ASR)
    if transcript is not None and script is not None:
        norm = lambda t: re.findall(r"[a-z0-9']+", t.lower())
        a, b = norm(script), norm(transcript)
        sm = difflib.SequenceMatcher(a=a, b=b, autojunk=False)
        missing, extra = [], []
        for op, i1, i2, j1, j2 in sm.get_opcodes():
            if op in ('delete', 'replace'):
                missing += a[i1:i2]
            if op in ('insert', 'replace'):
                extra += b[j1:j2]
        wer = (len(missing) + len(extra)) / max(1, len(a))
        put('words', 'ok' if wer < 0.05 else 'warn' if wer < 0.15 else 'fail', missing=missing[:20], extra=extra[:20], approx_wer=round(wer, 3))
    else:
        put('words', 'skipped', reason='no ASR transcript available')

    worst = 'ok'
    for v in res.values():
        if v['status'] == 'fail':
            worst = 'fail'
        elif v['status'] == 'warn' and worst == 'ok':
            worst = 'warn'
    res['overall'] = worst
    return res


def dumps(r: dict) -> str:
    return json.dumps(r, indent=2, default=float)
