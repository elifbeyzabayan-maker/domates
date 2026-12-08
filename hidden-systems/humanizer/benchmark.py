"""Benchmark: same narration through each variant. Writes WAVs + listening MP3s + metrics.json.

  1  kokoro-original        : one plain request for the whole text (no plan, no post)
  2  kokoro-planned         : prosody plan → per-segment SSML synthesis, assembled (no post)
  3  kokoro-planned-post    : 2 + post-processing
  3b kokoro-local-planned-post : same as 3 on the in-process CPU engine (no server, pitch not applied)
  4  piper-xvits            : evaluated, not run (see docs/humanizer.md)

All listening copies are loudness-matched (-16 LUFS, linear) so loudness does not bias the comparison.
Automatic metrics describe the audio; they do not measure naturalness. Listen.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time

import numpy as np
import soundfile as sf

from . import qc
from .engines import SR, EngineOptions, HangryKokoro, LocalKokoro
from .narrate import narrate
from .postprocess import PostOptions, process, silences
from .prosody import Segment, plan
from .textnorm import speakable_text


def f0_track(a: np.ndarray, sr: int) -> np.ndarray:
    f, hop, lo, hi = int(0.04 * sr), int(0.01 * sr), int(sr / 320), int(sr / 65)
    out = []
    for i in range(0, len(a) - f, hop):
        fr = a[i:i + f] - a[i:i + f].mean()
        if np.dot(fr, fr) < 1e-4:
            continue
        ac = np.correlate(fr, fr, 'full')[f - 1:]
        ac /= ac[0] + 1e-12
        k = int(np.argmax(ac[lo:hi]))
        if ac[lo + k] > 0.5:
            out.append(sr / (lo + k))
    return np.array(out)


def metrics(path: str, seconds_compute: float) -> dict:
    a, sr = sf.read(path, dtype='float32')
    dur = len(a) / sr
    sil = [(s, e) for s, e in silences(a, sr, thr_db=-45, min_ms=150) if s > 0.05 and e < dur - 0.05]
    pauses = [e - s for s, e in sil]
    f0 = f0_track(a, sr)
    st = 12 * np.log2(f0 / np.median(f0)) if len(f0) else np.array([0.0])
    speech = dur - sum(pauses)
    return {
        'audio_s': round(dur, 2), 'compute_s': round(seconds_compute, 2), 'rtf': round(seconds_compute / dur, 3),
        'pauses_n': len(pauses), 'pause_mean_s': round(float(np.mean(pauses)), 2) if pauses else 0,
        'pause_std_s': round(float(np.std(pauses)), 2) if pauses else 0,
        'speech_ratio': round(speech / dur, 3),
        'f0_median_hz': round(float(np.median(f0)), 1) if len(f0) else None,
        'pitch_range_st_p5_p95': round(float(np.percentile(st, 95) - np.percentile(st, 5)), 2),
        'lufs': qc.integrated_lufs(path), 'true_peak_dbtp': qc.true_peak_db(path),
    }


def listening_copy(src: str, dst_mp3: str):
    subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-i', src, '-af',
                    'loudnorm=I=-16:TP=-1.5:LRA=11', '-ar', '44100', '-b:a', '192k', dst_mp3], check=True)


def main(text_file: str, out: str, voice: str = 'bm_george', speed: float = 1.0):
    text = ' '.join(open(text_file).read().split())
    os.makedirs(out, exist_ok=True)
    url = os.environ.get('KOKOROTTS_URL', 'http://localhost:7860')
    hangry = HangryKokoro(url)
    local = LocalKokoro(os.path.join('.kokoro', 'kokoro-v1.0.onnx'), os.path.join('.kokoro', 'voices-v1.0.bin'))
    opts = EngineOptions(voice=voice, base_speed=speed, lang='en-gb' if voice.startswith('b') else 'en-us')
    res = {}

    # warm-up both engines (model load is not part of the per-variant timing)
    w = plan('Warm up.')[0]
    hangry.synthesize(w, opts)
    local.synthesize(w, opts)

    # 1 original: one plain request for the whole text
    t = time.time()
    whole = Segment(text=text, tokens=text.split())
    a1 = hangry.synthesize(whole, EngineOptions(**{**opts.__dict__, 'plain': True}))
    p1 = os.path.join(out, '1-kokoro-original.wav')
    sf.write(p1, a1, SR)
    res['1-kokoro-original'] = metrics(p1, time.time() - t)

    # 2 planned (server, SSML), no post
    t = time.time()
    n2 = narrate(text, hangry, opts)
    p2 = os.path.join(out, '2-kokoro-planned.wav')
    sf.write(p2, n2.audio, SR)
    res['2-kokoro-planned'] = metrics(p2, time.time() - t)

    # 3 planned + post
    t = time.time()
    a3, rep3 = process(n2.audio, SR, n2.segments, PostOptions())
    p3 = os.path.join(out, '3-kokoro-planned-post.wav')
    sf.write(p3, a3, SR)
    res['3-kokoro-planned-post'] = metrics(p3, time.time() - t + n2.seconds_compute)
    res['3-kokoro-planned-post']['post_s'] = round(time.time() - t, 2)

    # 3b local CPU engine, planned + post
    t = time.time()
    n3 = narrate(text, local, opts)
    a3b, _ = process(n3.audio, SR, n3.segments, PostOptions())
    p3b = os.path.join(out, '3b-kokoro-local-planned-post.wav')
    sf.write(p3b, a3b, SR)
    res['3b-kokoro-local-planned-post'] = metrics(p3b, time.time() - t)

    for k in res:
        listening_copy(os.path.join(out, k + '.wav'), os.path.join(out, k + '.mp3'))
        a, sr = sf.read(os.path.join(out, k + '.wav'), dtype='float32')
        res[k]['qc'] = qc.check(a, sr, wav_path=os.path.join(out, k + '.wav'))['overall']
    res['4-piper-xvits'] = {'status': 'not run', 'reason': 'see docs/humanizer.md (no commercially usable English x-vits voice; '
                                                         'existing Piper checkpoints need x-vits training)'}
    res['_plan'] = [s.to_dict() for s in plan(text)]
    res['_text'] = text
    res['_speakable_text'] = speakable_text(text)
    with open(os.path.join(out, 'metrics.json'), 'w') as f:
        json.dump(res, f, indent=2, default=float)
    print(json.dumps({k: v for k, v in res.items() if not k.startswith('_')}, indent=2, default=float))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
