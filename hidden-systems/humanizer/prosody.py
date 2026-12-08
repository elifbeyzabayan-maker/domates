"""Prosody planner: narration script → per-segment delivery plan.

Rule-based, deterministic, documentary register. No LLM, no network.

Each sentence (and each "..."-suspended fragment) becomes a Segment with:
  tone        neutral | serious | curious | tense | surprised | reflective
  pace        speed multiplier around the voice's base speed (0.90–1.04)
  pitch_st    small pitch offset in semitones (|x| <= 0.5; only engines that support it apply it)
  emphasis    at most one word per sentence that carries the main stress
  pause_before_ms / pause_after_ms
  intonation  fall | rise | suspend | level

Design rules (documentary narrator, not audiobook/advert):
  - Variation is small. Pace never moves more than ~10 %, pitch never more than half a semitone.
  - Silence does most of the dramatic work: suspensions ("...") and short punchlines get longer pauses.
  - One emphasis word per sentence at most, and only where the text gives a reason (negation, number,
    contrast, a short punchline).
  - Same input → same plan (seeded jitter), so re-renders are reproducible and cacheable.
"""
from __future__ import annotations

import hashlib
import random
import re
from dataclasses import asdict, dataclass, field

TONES = ('neutral', 'serious', 'curious', 'tense', 'surprised', 'reflective')

SERIOUS_WORDS = {
    'murder', 'murderer', 'killed', 'kill', 'killing', 'death', 'deaths', 'dead', 'die', 'died', 'body',
    'poison', 'disaster', 'sank', 'drowned', 'bottom', 'crushed', 'homicide', 'extermination', 'catastrophe',
    'confession', 'confessed', 'lost', 'victims', 'fire', 'explode', 'explosion',
}
TENSE_WORDS = {'suddenly', 'tonight', 'midnight', 'hours', 'minutes', 'warning', 'fear', 'afraid', 'panic', 'danger'}
NEGATIONS = {'nothing', 'nobody', 'never', 'no', 'none', 'not', "didn't", "wasn't", "won't", "couldn't", "isn't", "weren't"}
CONTRAST_OPENERS = ('but', 'yet', 'and yet', 'still', 'instead', 'except')
FUNCTION_WORDS = {
    'the', 'a', 'an', 'of', 'to', 'in', 'on', 'at', 'by', 'for', 'and', 'or', 'it', 'he', 'she', 'they', 'was', 'were',
    'is', 'are', 'be', 'that', 'this', 'with', 'as', 'his', 'her', 'its', 'their', 'from', 'had', 'has', 'have', 'so',
}
ABBREV = {'mr.', 'mrs.', 'ms.', 'dr.', 'st.', 'prof.', 'gen.', 'col.', 'capt.', 'lt.', 'sgt.', 'jr.', 'sr.', 'co.',
          'u.s.', 'vs.', 'no.', 'mt.', 'ft.', 'me.', 'ill.', 'n.j.', 'ky.', 'la.'}
DASHES = ('—', '–', '-')


@dataclass
class Segment:
    text: str                      # exact text as written (used for captions)
    tokens: list[str]              # whitespace tokens of `text`, in order
    tone: str = 'neutral'
    pace: float = 1.0
    pitch_st: float = 0.0
    emphasis: list[str] = field(default_factory=list)
    pause_before_ms: int = 0
    pause_after_ms: int = 400
    intonation: str = 'fall'
    reasons: list[str] = field(default_factory=list)

    def to_dict(self):
        return asdict(self)


def _word(t: str) -> str:
    return re.sub(r"[^\w']", '', t.lower())


def _end_kind(tok: str) -> str | None:
    low = tok.lower().strip('"\'”’)')
    if tok.endswith('...') or tok.endswith('…'):
        return 'ellipsis'
    if re.search(r'\?["”’)]?$', tok):
        return 'question'
    if re.search(r'!["”’)]?$', tok):
        return 'exclaim'
    if re.search(r'\.["”’)]?$', tok) and low not in ABBREV and not re.fullmatch(r'[A-Z]\.', tok):
        return 'stop'
    return None


def split_segments(text: str) -> list[tuple[list[str], str]]:
    """Whitespace tokens → [(tokens, end_kind)]. A dash token starts a new segment (short breath, no stop)."""
    out, cur = [], []
    for t in text.split():
        if t in DASHES:
            if cur:
                out.append((cur, 'dash'))
            cur = [t]
            continue
        cur.append(t)
        k = _end_kind(t)
        if k:
            out.append((cur, k))
            cur = []
    if cur:
        out.append((cur, 'end'))
    return out


def _pick_emphasis(words: list[str], raw: list[str], kind: str, after_ellipsis: bool) -> tuple[list[str], str | None]:
    content = [(i, w) for i, w in enumerate(words) if w and w not in FUNCTION_WORDS]
    if not content:
        return [], None
    for i, w in content:
        if w in NEGATIONS and w not in ('no', 'not'):
            return [raw[i]], 'negation'
    if after_ellipsis and len(words) <= 3:
        return [raw[content[-1][0]]], 'punchline'
    for i, w in content:
        if re.fullmatch(r'\d[\d,.]*', w) and not re.fullmatch(r'1[1-9]\d\d|20\d\d', w):
            return [raw[i]], 'number'
    joined = ' '.join(words[:2])
    if any(joined.startswith(c) for c in CONTRAST_OPENERS) and len(content) >= 2:
        return [raw[content[0][0]]], 'contrast'
    return [], None


def plan(text: str, *, base_pause_ms: int = 360) -> list[Segment]:
    text = ' '.join(text.split())
    rnd = random.Random(hashlib.sha256(text.encode()).hexdigest())
    raw_segments = split_segments(text)
    segs: list[Segment] = []
    prev_kind = None
    prev_len = 0
    for idx, (toks, kind) in enumerate(raw_segments):
        spoken = [t for t in toks if t not in DASHES]
        words = [_word(t) for t in spoken]
        n = len([w for w in words if w])
        wset = set(words)
        s = Segment(text=' '.join(toks), tokens=list(toks))
        reasons = s.reasons
        last = idx == len(raw_segments) - 1

        # tone
        if kind == 'question':
            s.tone, s.intonation = 'curious', 'rise'
            reasons.append('question')
        elif wset & SERIOUS_WORDS:
            s.tone = 'serious'
            reasons.append('serious vocabulary')
        elif wset & TENSE_WORDS or kind == 'ellipsis':
            s.tone = 'tense'
            reasons.append('tension cue' if wset & TENSE_WORDS else 'suspension')
        if n <= 5 and prev_len >= 10 and kind in ('stop', 'exclaim', 'end') and s.tone != 'curious' and prev_kind != 'ellipsis':
            s.tone = 'surprised' if wset & NEGATIONS else s.tone if s.tone != 'neutral' else 'surprised'
            reasons.append('short line after long one')
        if last and kind in ('stop', 'end') and s.tone in ('neutral',):
            s.tone = 'reflective'
            reasons.append('closing line')

        # intonation
        if kind == 'ellipsis':
            s.intonation = 'suspend'
        elif kind == 'dash':
            s.intonation = 'level'

        # pace
        pace = {'neutral': 1.0, 'serious': 0.95, 'curious': 0.98, 'tense': 0.97, 'surprised': 0.93, 'reflective': 0.94}[s.tone]
        if n <= 4:
            pace -= 0.03
            reasons.append('short phrase slower')
        if n >= 22:
            pace += 0.02
        if re.match(r'^(January|February|March|April|May|June|July|August|September|October|November|December|Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)\b', s.text):
            pace -= 0.02
            reasons.append('date line, set the scene')
        pace *= 1 + rnd.uniform(-0.012, 0.012)
        s.pace = round(min(1.04, max(0.88, pace)), 3)  # narrate may add a small short-fragment compensation

        # pitch (tiny; only applied by engines that support it)
        s.pitch_st = {'neutral': 0.0, 'serious': -0.3, 'curious': 0.3, 'tense': -0.15, 'surprised': 0.2, 'reflective': -0.25}[s.tone]

        # emphasis
        s.emphasis, why = _pick_emphasis(words, spoken, kind, prev_kind == 'ellipsis')
        if why:
            reasons.append(f'emphasis: {why}')

        # pauses
        after = {'stop': base_pause_ms, 'exclaim': base_pause_ms + 40, 'question': base_pause_ms + 140,
                 'ellipsis': base_pause_ms + 280, 'dash': 220, 'end': 120}[kind]
        if s.tone in ('serious', 'reflective') and kind == 'stop':
            after += 90
        if n <= 4 and kind in ('stop', 'exclaim'):
            after += 100  # let a punchline land
        after += rnd.randint(-60, 60) if kind != 'end' else 0
        s.pause_after_ms = max(80, after)
        if prev_kind == 'ellipsis':
            s.pause_before_ms = 0  # the suspension pause already happened
        segs.append(s)
        prev_kind = kind
        prev_len = n
    return segs


def plan_dict(text: str) -> list[dict]:
    return [s.to_dict() for s in plan(text)]
