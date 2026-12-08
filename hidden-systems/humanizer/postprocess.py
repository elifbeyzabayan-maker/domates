"""Audio humanisation for generated (or existing) narration WAVs.

What it does (all gentle, all optional via PostOptions):
  1. Clip safety     : detects clipped runs; restores headroom (never "repairs" by distortion).
  2. Silence control : caps internal silences at `max_pause_ms`; trims leading/trailing silence to a fixed pad.
  3. Volume shaping  : per-segment gain of at most ±0.8 dB from the plan's tone, with 40 ms ramps.
  4. Breaths         : OFF by default. When on, a quiet synthetic breath is placed only inside long pauses
                       before long sentences, at most one per `breath_min_gap_s`.
  5. FFmpeg chain    : high-pass, light warmth/de-harsh EQ, de-esser, 2.5:1 compression.
  6. Loudness        : two-pass EBU R128 (loudnorm, linear) to `target_lufs`, true peak <= `true_peak_db`.

What it does NOT do: pitch shifting, time stretching, reverb. Intonation problems are fixed by regenerating
the segment (narrate.regenerate), not by filtering the waveform.
"""
from __future__ import annotations

import json
import logging
import os
import subprocess
import tempfile
from dataclasses import asdict, dataclass

import numpy as np
import soundfile as sf

log = logging.getLogger('humanizer.post')

TONE_GAIN_DB = {'neutral': 0.0, 'serious': -0.4, 'curious': 0.2, 'tense': -0.2, 'surprised': 0.4, 'reflective': -0.6}
EQ_CHAIN = ('highpass=f=70,'
            'equalizer=f=220:t=q:w=1:g=1.2,'
            'equalizer=f=3200:t=q:w=1.2:g=-1.2,'
            'deesser=i=0.35:m=0.5:f=0.5,'
            'acompressor=threshold=-20dB:ratio=2.5:attack=10:release=180:makeup=1.5')


@dataclass
class PostOptions:
    target_lufs: float = -16.0
    true_peak_db: float = -1.5
    lra: float = 11.0
    max_pause_ms: int = 1300
    edge_pad_ms: int = 100
    volume_shaping: bool = True
    breaths: bool = False
    breath_db: float = -36.0
    breath_min_gap_s: float = 18.0
    eq_compress: bool = True
    loudness: bool = True


def _rms_db(x: np.ndarray) -> float:
    return 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-12)


def clip_runs(a: np.ndarray, thr: float = 0.999, min_run: int = 3) -> int:
    hot = np.abs(a) >= thr
    if not hot.any():
        return 0
    edges = np.diff(np.concatenate([[0], hot.astype(np.int8), [0]]))
    starts, ends = np.where(edges == 1)[0], np.where(edges == -1)[0]
    return int(((ends - starts) >= min_run).sum())


def silences(a: np.ndarray, sr: int, thr_db: float = -45.0, frame_ms: int = 10, min_ms: int = 60) -> list[tuple[float, float]]:
    f = int(sr * frame_ms / 1000)
    n = len(a) // f
    if n == 0:
        return []
    rms = np.sqrt(np.mean(a[: n * f].reshape(n, f) ** 2, axis=1))
    quiet = 20 * np.log10(rms + 1e-12) < thr_db
    out, start = [], None
    for i, q in enumerate(np.append(quiet, False)):
        if q and start is None:
            start = i
        elif not q and start is not None:
            if (i - start) * frame_ms >= min_ms:
                out.append((start * f / sr, i * f / sr))
            start = None
    return out


def cap_silences(a: np.ndarray, sr: int, max_ms: int, pad_ms: int) -> tuple[np.ndarray, int, list[tuple[float, float, float]]]:
    """Shorten internal silences longer than max_ms; pad edges to pad_ms. Returns (audio, n_shortened, cuts[(at, removed_s, )])."""
    sil = silences(a, sr)
    keep = []
    cursor = 0
    cuts = []
    for s, e in sil:
        si, ei = int(s * sr), int(e * sr)
        is_lead = si == 0
        is_tail = ei >= len(a) - int(0.011 * sr)
        if is_lead or is_tail:
            target = pad_ms / 1000
        else:
            target = max_ms / 1000
        if e - s > target + 0.02:
            mid_keep = int(target * sr)
            if is_lead:
                keep.append(a[cursor: max(cursor, ei - mid_keep)][:0])
                cursor = ei - mid_keep
            elif is_tail:
                keep.append(a[cursor: si + mid_keep])
                cursor = len(a)
            else:
                half = mid_keep // 2
                keep.append(a[cursor: si + half])
                cursor = ei - (mid_keep - half)
            cuts.append((round(s, 3), round((e - s) - target, 3)))
    keep.append(a[cursor:])
    return np.concatenate(keep), len(cuts), cuts


def shape_volume(a: np.ndarray, sr: int, segments: list[dict]) -> np.ndarray:
    g = np.ones(len(a), dtype=np.float32)
    ramp = int(0.04 * sr)
    for s in segments:
        db = TONE_GAIN_DB.get(s['plan']['tone'], 0.0)
        if not db:
            continue
        i, j = int(s['start'] * sr), min(len(a), int(s['end'] * sr))
        if j - i < 2 * ramp:
            continue
        lin = 10 ** (db / 20)
        g[i:j] = lin
        g[i:i + ramp] = np.linspace(1, lin, ramp)
        g[j - ramp:j] = np.linspace(lin, 1, ramp)
    return a * g


def _breath(sr: int, ms: int, db: float, seed: int) -> np.ndarray:
    n = int(sr * ms / 1000)
    rng = np.random.default_rng(seed)
    w = rng.standard_normal(n)
    # pinkish + band-limit 350–2200 Hz via FFT mask
    spec = np.fft.rfft(w)
    f = np.fft.rfftfreq(n, 1 / sr)
    mask = ((f > 350) & (f < 2200)) / np.sqrt(np.maximum(f, 1))
    x = np.fft.irfft(spec * mask, n)
    env = np.concatenate([np.linspace(0, 1, int(n * 0.6)) ** 1.5, np.linspace(1, 0, n - int(n * 0.6)) ** 2])
    x = x * env
    x = x / (np.sqrt(np.mean(x ** 2)) + 1e-12) * 10 ** (db / 20)
    return x.astype(np.float32)


def add_breaths(a: np.ndarray, sr: int, segments: list[dict], opts: PostOptions) -> tuple[np.ndarray, list[float]]:
    out = a.copy()
    placed, last = [], -1e9
    for prev, seg in zip(segments, segments[1:]):
        gap = seg['start'] - prev['end']
        words = len(seg['text'].split())
        if gap < 0.55 or words < 12 or seg['start'] - last < opts.breath_min_gap_s:
            continue
        b = _breath(sr, 300, opts.breath_db, int(seg['start'] * 1000))
        end = int((seg['start'] - 0.12) * sr)
        start = end - len(b)
        if start <= int(prev['end'] * sr) + int(0.12 * sr):
            continue
        out[start:end] += b
        placed.append(round(seg['start'], 2))
        last = seg['start']
    return out, placed


def _ffmpeg(args: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-y', *args], capture_output=True, text=True)


def loudnorm(in_wav: str, out_wav: str, sr: int, opts: PostOptions, pre: str = '') -> dict:
    base = f'loudnorm=I={opts.target_lufs}:TP={opts.true_peak_db}:LRA={opts.lra}'
    chain1 = (pre + ',' if pre else '') + base + ':print_format=json'
    r = _ffmpeg(['-i', in_wav, '-af', chain1, '-f', 'null', '-'])
    txt = r.stderr
    m = json.loads(txt[txt.rindex('{'): txt.rindex('}') + 1])
    chain2 = (pre + ',' if pre else '') + base + (
        f':measured_I={m["input_i"]}:measured_TP={m["input_tp"]}:measured_LRA={m["input_lra"]}'
        f':measured_thresh={m["input_thresh"]}:offset={m["target_offset"]}:linear=true')
    r2 = _ffmpeg(['-i', in_wav, '-af', chain2, '-ar', str(sr), '-c:a', 'pcm_f32le', out_wav])
    if r2.returncode != 0:
        raise RuntimeError(r2.stderr[-600:])
    return {'input_lufs': float(m['input_i']), 'input_tp': float(m['input_tp'])}


def process(audio: np.ndarray, sr: int, segments: list[dict] | None, opts: PostOptions | None = None) -> tuple[np.ndarray, dict]:
    opts = opts or PostOptions()
    rep: dict = {'options': asdict(opts)}
    a = audio.astype(np.float32).copy()
    rep['clipped_runs_in'] = clip_runs(a)
    peak = float(np.max(np.abs(a))) if len(a) else 0.0
    if peak > 0.98:
        a *= 0.89 / peak
        rep['headroom_restored_from_peak'] = round(peak, 3)
    if segments and opts.volume_shaping:
        a = shape_volume(a, sr, segments)
    if segments and opts.breaths:
        a, rep['breaths_at_s'] = add_breaths(a, sr, segments, opts)
    a, n_cut, cuts = cap_silences(a, sr, opts.max_pause_ms, opts.edge_pad_ms)
    rep['silences_shortened'] = n_cut
    rep['silence_cuts'] = cuts
    if not (opts.eq_compress or opts.loudness):
        return a, rep
    with tempfile.TemporaryDirectory() as d:
        i, o = os.path.join(d, 'in.wav'), os.path.join(d, 'out.wav')
        sf.write(i, a, sr, subtype='FLOAT')
        pre = EQ_CHAIN if opts.eq_compress else ''
        if opts.loudness:
            rep['loudness'] = loudnorm(i, o, sr, opts, pre)
        else:
            r = _ffmpeg(['-i', i, '-af', pre, '-c:a', 'pcm_f32le', o])
            if r.returncode != 0:
                raise RuntimeError(r.stderr[-600:])
        out, _ = sf.read(o, dtype='float32')
    rep['clipped_runs_out'] = clip_runs(out)
    return out, rep


def segments_after_cuts(segments: list[dict], cuts: list) -> list[dict]:
    """Shift segment times to account for removed silence (for QC/alignment after processing)."""
    res = []
    for s in segments:
        shift = sum(r for at, r in cuts if at < s['start'])
        res.append({**s, 'start': round(s['start'] - shift, 3), 'end': round(s['end'] - shift, 3)})
    return res
