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
from .align import align_with_script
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


MAX_GROUP_WORDS = 35
CALM = {'neutral', 'serious', 'reflective'}


def _kind(seg: Segment) -> str:
    t = seg.tokens[-1] if seg.tokens else ''
    if t.endswith('...') or t.endswith('…'):
        return 'ellipsis'
    if t.rstrip('"”’)').endswith('?'):
        return 'question'
    return 'stop'


def group_segments(segs: list[Segment]) -> list[list[Segment]]:
    """Kokoro speaks isolated short inputs noticeably slower and with a fresh pitch reset (measured ~20 % slower
    per word). So consecutive plain sentences of the same tone are synthesised together; separate requests are
    kept only where the plan needs a boundary: suspension (...), question, short punchline, tone change."""
    groups: list[list[Segment]] = []
    for seg in segs:
        n = len(seg.tokens)
        if groups:
            g = groups[-1]
            prev = g[-1]
            words = sum(len(x.tokens) for x in g) + n
            if (_kind(prev) == 'stop' and _kind(seg) == 'stop' and prev.tone in CALM and seg.tone in CALM
                    and len(prev.tokens) >= 5 and n >= 5 and words <= MAX_GROUP_WORDS and prev.pause_after_ms < 450
                    and not seg.pause_before_ms and prev.tokens[-1] not in ('—', '–', '-')):
                g.append(seg)
                continue
        groups.append([seg])
    return groups


def _merge(g: list[Segment]) -> Segment:
    if len(g) == 1:
        return g[0]
    return Segment(text=' '.join(x.text for x in g), tokens=[t for x in g for t in x.tokens], tone=g[0].tone,
                   pace=round(sum(x.pace for x in g) / len(g), 3), pitch_st=round(sum(x.pitch_st for x in g) / len(g), 2),
                   emphasis=[], pause_before_ms=g[0].pause_before_ms, pause_after_ms=g[-1].pause_after_ms,
                   intonation=g[-1].intonation, reasons=['grouped'])


def _short_comp(seg: Segment) -> float:
    """Small speed-up for fragments that must stay separate (isolated short inputs are read too slowly)."""
    n = len([t for t in seg.tokens if t not in DASHES])
    return 1.08 if n <= 3 else 1.04 if n <= 6 else 1.0


def narrate(text: str, engine, opts: EngineOptions, *, lead_ms: int = 80, tail_ms: int = 120,
            cache: dict | None = None, grouping: bool = True) -> Narration:
    """cache: optional {segment_key: audio} to reuse already generated segments (regenerate = drop a key)."""
    t0 = time.time()
    planned: list[Segment] = plan(text)
    if opts.plain:
        groups = [planned]  # original Kokoro: the whole text in ONE request, no plan applied
    else:
        groups = group_segments(planned) if grouping else [[x] for x in planned]
    segs: list[Segment] = []
    for g in groups:
        m = _merge(g)
        if grouping and not opts.plain and len(g) == 1:
            m = Segment(**{**m.to_dict(), 'pace': round(m.pace * _short_comp(m), 3)})
        segs.append(m)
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
        if len(groups[i]) > 1:
            # place each sentence on the pauses actually present in the grouped audio
            al = align_with_script(a, SR, seg.text)['segments']
            spans = [(x['start'], x['end']) for x in al] if len(al) == len(groups[i]) else None
        else:
            spans = None
        parts = [(x.tokens, sp) for x, sp in zip(groups[i], spans)] if spans else [(seg.tokens, (0.0, dur))]
        for toks, (ps, pe) in parts:
            wts = _word_weights(toks, engine, opts.lang)
            tot = sum(wts) or 1.0
            s = t + ps
            for w, wt in zip(toks, wts):
                d = (pe - ps) * wt / tot
                words.append({'w': w, 's': round(s, 3), 'e': round(s + d, 3)})
                s += d
        out_segs.append({'index': i, 'text': seg.text, 'start': round(t, 3), 'end': round(t + dur, 3), 'plan': seg.to_dict(),
                         'sentences': [x.text for x in groups[i]]})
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
