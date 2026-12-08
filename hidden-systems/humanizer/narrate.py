"""Plan → per-segment synthesis → assembly with planned pauses.

Returns the *raw* assembled narration (no EQ/compression; that is postprocess.py) plus
segment boundaries and word timings for captions.

Segments are generated one by one, so a single bad sentence can be regenerated without touching the rest
(`regenerate` argument), which is the only honest way to fix intonation.
"""
from __future__ import annotations

import logging
import re
import time
from dataclasses import dataclass

import numpy as np

from .engines import SR, EngineOptions, fade, trim_edges
from .prosody import DASHES, Segment, plan
from .textnorm import speakable_text

log = logging.getLogger('humanizer.narrate')


@dataclass
class Narration:
    audio: np.ndarray
    sr: int
    segments: list[dict]       # [{index, text, start, end, plan}]
    words: list[dict]          # [{w, s, e}]
    engine: str
    seconds_compute: float


def _room(n: int, seed: int, level: float = 0.0005) -> np.ndarray:
    return (np.random.default_rng(seed).standard_normal(n) * level).astype(np.float32)


def _word_weights(tokens: list[str], engine, lang: str) -> list[float]:
    ph = getattr(engine, 'phonemize', None)
    out = []
    for w in tokens:
        if w in DASHES:
            out.append(0.0)
            continue
        if ph:
            try:
                out.append(len(re.sub(r'\W', '', ph(speakable_text(w), lang))) + 1.0)
                continue
            except Exception:
                pass
        out.append(len(re.sub(r'\W', '', speakable_text(w))) + 1.5)
    return out


def narrate(text: str, engine, opts: EngineOptions, *, lead_ms: int = 80, tail_ms: int = 120,
            cache: dict | None = None) -> Narration:
    """cache: optional {segment_key: audio} to reuse already generated segments (regenerate = drop a key)."""
    t0 = time.time()
    segs: list[Segment] = plan(text)
    seed = len(text)
    pieces = [_room(int(SR * lead_ms / 1000), seed)]
    t = lead_ms / 1000
    out_segs, words = [], []
    for i, seg in enumerate(segs):
        if seg.pause_before_ms and not opts.plain:
            n = int(SR * seg.pause_before_ms / 1000)
            pieces.append(_room(n, seed + i))
            t += n / SR
        key = f'{i}:{seg.text}:{opts}'
        if cache is not None and key in cache:
            a = cache[key]
        else:
            a = engine.synthesize(seg, opts)
            a = fade(trim_edges(a, SR), SR, 10)
            if cache is not None:
                cache[key] = a
        dur = len(a) / SR
        wts = _word_weights(seg.tokens, engine, opts.lang)
        tot = sum(wts) or 1.0
        s = t
        for w, wt in zip(seg.tokens, wts):
            d = dur * wt / tot
            words.append({'w': w, 's': round(s, 3), 'e': round(s + d, 3)})
            s += d
        out_segs.append({'index': i, 'text': seg.text, 'start': round(t, 3), 'end': round(t + dur, 3), 'plan': seg.to_dict()})
        pieces.append(a)
        t += dur
        last = i == len(segs) - 1
        pause = tail_ms if last else (420 if opts.plain else seg.pause_after_ms)
        n = int(SR * pause / 1000)
        pieces.append(_room(n, seed + 1000 + i))
        t += n / SR
    audio = np.concatenate(pieces).astype(np.float32)
    name = getattr(engine, 'name', type(engine).__name__)
    log.info('narrated %d segments, %.1fs audio in %.1fs (%s)', len(segs), len(audio) / SR, time.time() - t0, name)
    return Narration(audio, SR, out_segs, words, name, round(time.time() - t0, 2))
