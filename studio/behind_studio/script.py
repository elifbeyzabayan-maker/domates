"""Script parsing + automatic storytelling QC.

Script format (compatible with the existing production/<slug>/script.md):
  ## [chunk_id]            one narration chunk (= one TTS request)
  ## [chunk_id] !climax    marks the narrative climax: no CTA allowed here
  VISUAL: ...              production note, never read aloud
  CTA: ...                 subscribe line, read aloud (prefix stripped)
  ... [C03] [C07]          claim references to claims.json, stripped before TTS

The linter does not judge taste; it catches the measurable symptoms of
"generic AI documentary": stock phrases, question spam, monotone sentence length,
textbook openings, repetition, unsupported numbers, a missing or badly placed CTA.
"""
from __future__ import annotations

import re
import statistics
from collections import Counter
from dataclasses import dataclass, field

# Phrases that mark text as generic/AI-written. Keep lowercase. Grow this list from qc_log.
BANNED = [
    "in this video", "in today's video", "let's dive in", "dive into", "delve", "buckle up", "fast forward to",
    "little did they know", "the rest is history", "changed the world forever", "sent shockwaves",
    "shockwaves through", "a tale as old as time", "in a world where", "it's no secret", "game-changer", "game changer",
    "at the end of the day", "the stage was set", "plot twist", "but here's the thing", "here's the kicker",
    "what happened next will", "you won't believe", "shocking truth", "nobody is talking about", "the untold story",
    "tapestry", "testament to", "unravel", "navigate the complexities", "pivotal moment", "a pivotal", "intricate web",
    "stood at a crossroads", "a perfect storm", "ever-evolving", "it is important to note", "it's important to note",
    "in conclusion", "to sum up", "throughout history", "since the dawn of", "make no mistake", "one thing is clear",
    "only time will tell", "the world held its breath", "a chilling reminder", "a stark reminder", "the answer may surprise you",
    "here's the key", "stranger than either", "the answer is stranger", "this is where the story",
    "takes a turn", "but there's a catch", "here's where it gets", "it gets worse", "the truth is", "what most people don't know",
    "so, what", "the real story", "hidden in plain sight", "a story of", "one man's", "against all odds",
    "smash that", "don't forget to like", "hit the bell", "like and subscribe",
]
TEXTBOOK_OPENERS = [r"^(the|in) (history|story) of", r"^throughout history", r"^for centuries", r"^since ancient",
                    r"^in the \d{2}(th|st|nd|rd) century", r"^(today|in this video),? we", r"^have you ever wondered",
                    r"^imagine a world", r"^welcome (back )?to"]
STOP = set("the a an and or of to in on for with at by from that this it is was were be as are his her their its but not".split())


@dataclass
class Chunk:
    id: str
    text: str                       # narration exactly as it will be read
    climax: bool = False
    cta: str = ""
    claims: list[str] = field(default_factory=list)
    visuals: list[str] = field(default_factory=list)


def parse(md: str) -> list[Chunk]:
    chunks: list[Chunk] = []; cur = None
    for line in md.splitlines():
        m = re.match(r"^##\s*\[([\w-]+)\]\s*(!climax)?", line)
        if m:
            cur = Chunk(m.group(1), "", bool(m.group(2))); chunks.append(cur); continue
        if cur is None or not line.strip(): continue
        s = line.strip()
        if s.startswith("VISUAL:"): cur.visuals.append(s[7:].strip()); continue
        if s.startswith("CTA:"): s = s[4:].strip(); cur.cta = clean(s)
        cur.claims += re.findall(r"\[(C\d+)\]", s)
        cur.text = (cur.text + " " + clean(s)).strip()
    return chunks


def clean(s: str) -> str:
    return re.sub(r"\s*\[C\d+\]", "", s).strip()


def sentences(text: str) -> list[str]:
    return [x.strip() for x in re.split(r"(?<=[.!?…])\s+(?=[A-Z\"'‘“])", text) if x.strip()]


def lint(md: str, known_claims: set[str] | None = None) -> dict:
    chunks = parse(md)
    full = " ".join(c.text for c in chunks); low = full.lower()
    sents = sentences(full); words = re.findall(r"[A-Za-z']+", full)
    issues: list[str] = []; scores: dict[str, float] = {}

    # 1. opening
    first = sents[0] if sents else ""
    concrete = bool(re.search(r"\b(1[0-9]{3}|20[0-9]{2})\b|\b[A-Z][a-z]+ [A-Z][a-z]+\b|\$|\d", " ".join(sents[:2])))
    textbook = any(re.search(p, first.lower()) for p in TEXTBOOK_OPENERS)
    if textbook: issues.append(f"opening is a textbook/generic opener: '{first[:80]}'")
    if not concrete: issues.append("first two sentences contain no date, name or number: open on a concrete event or decision")
    scores["opening"] = 10 - 5 * textbook - 4 * (not concrete)

    # 2. stock phrases
    hits = [p for p in BANNED if p in low]
    for p in hits: issues.append(f"generic phrase: '{p}'")

    # 3. rhetorical questions
    q = sum(s.endswith("?") for s in sents); qrate = q / max(1, len(sents))
    if qrate > 0.08: issues.append(f"too many questions: {q} of {len(sents)} sentences ({qrate:.0%}); keep under 8%")

    # 4. sentence rhythm (monotony = AI tell; very long = hard for TTS)
    lens = [len(s.split()) for s in sents]
    sd = statistics.pstdev(lens) if len(lens) > 2 else 0; mean = statistics.mean(lens) if lens else 0
    long_ = [s for s in sents if len(s.split()) > 32]
    if sd < 5: issues.append(f"monotone sentence length (sd {sd:.1f} words); mix short punches with longer explanations")
    for s in long_[:5]: issues.append(f"sentence over 32 words (hard to narrate): '{s[:70]}…'")

    # 5. repetition: repeated 4-grams and over-used content words
    toks = [w.lower() for w in words]
    grams = Counter(tuple(toks[i:i + 4]) for i in range(len(toks) - 3))
    rep = [" ".join(g) for g, n in grams.items() if n >= 3 and not set(g) <= STOP]
    for r in rep[:6]: issues.append(f"repeated phrase x3+: '{r}'")
    so_starts = sum(bool(re.match(r"^(so|and so|now),? ", s_.lower())) for s_ in sents)
    if so_starts > max(3, len(sents) // 25): issues.append(f"{so_starts} sentences start with 'So/Now': a narrator crutch")
    starts = Counter(" ".join(s.split()[:2]).lower() for s in sents)
    for st, n in starts.items():
        if n >= 4 and len(sents) > 20: issues.append(f"{n} sentences start with '{st}'")

    # 6. empty drama: intensifiers with no information
    drama = len(re.findall(r"\b(incredibly|unbelievabl\w+|shocking\w*|stunning\w*|forever|everything changed|truly|massive)\b", low))
    if drama > 4: issues.append(f"{drama} empty intensifiers (shocking/forever/massive…)")

    # 7. people: named actors present early
    names = re.findall(r"\b[A-Z][a-z]+ (?:[A-Z][a-z]+ )?[A-Z][a-z]+\b", " ".join(c.text for c in chunks[:2]))
    if len(chunks) > 2 and not names: issues.append("no named person in the first two chunks: introduce an actor with an interest")

    # 8. numbers must be traceable
    unsourced = [c.id for c in chunks if re.search(r"\d|percent|billion|million", c.text) and not c.claims]
    if known_claims is not None:
        bad = sorted({x for c in chunks for x in c.claims if x not in known_claims})
        if bad: issues.append(f"claim refs not in claims.json / not verified: {bad}")
        if unsourced: issues.append(f"chunks with figures but no [C##] claim reference: {unsourced}")

    # 9. CTA
    cta_chunks = [c for c in chunks if c.cta]
    cta_pos = None
    if not cta_chunks: issues.append("no CTA: add one 'CTA:' line (see config/cta_variants.json)")
    else:
        c0 = cta_chunks[0]; idx = chunks.index(c0)
        before = sum(len(c.text.split()) for c in chunks[:idx]) + c0.text.find(c0.cta) / max(1, len(c0.text)) * len(c0.text.split())
        cta_pos = round(before / max(1, len(words)), 2)
        if cta_pos < 0.15: issues.append(f"CTA at {cta_pos:.0%}: too early, the viewer has no reason to care yet (aim 20-45%)")
        if 0.6 < cta_pos < 0.9: issues.append(f"CTA at {cta_pos:.0%}: lands in the second-act tension (aim 20-45% or the outro)")
        if c0.climax: issues.append("CTA placed inside the climax chunk")
        if len(cta_chunks) > 2: issues.append("more than two CTAs")
        if any(p in c0.cta.lower() for p in ("smash", "hit the bell", "like and subscribe")): issues.append("CTA uses generic YouTube phrasing")
        if len(c0.cta.split()) > 30: issues.append("CTA longer than 30 words")
    if not any(c.climax for c in chunks): issues.append("no chunk marked !climax: mark the turning point so pacing/CTA rules can apply")

    # 10. ending: should land a consequence, not a question or a summary
    last = sents[-1] if sents else ""
    pre_cta = [s for s in sents if s not in {c.cta for c in cta_chunks}]
    ending = pre_cta[-1] if pre_cta else last
    if re.match(r"^(in conclusion|to sum up|so,? in the end)", ending.lower()): issues.append("ending is a summary formula")

    scores["originality"] = max(0, 10 - 1.2 * len(hits) - 2 * (qrate > 0.08) - 1.5 * (sd < 5) - 0.5 * len(rep) - 0.5 * (drama > 4))
    scores["narrative"] = max(0, 10 - 3 * (not names and len(chunks) > 2) - 2 * (not any(c.climax for c in chunks))
                              - 1 * len(long_[:3]) - 2 * textbook)
    scores["cta"] = 0 if not cta_chunks else (10 - 4 * cta_chunks[0].climax - 3 * (len(cta_chunks) > 2))
    if len(words) < 1100: issues.append(f"{len(words)} words (~{len(words)/150:.1f} min): below the 8-minute floor (~1,150 words)")
    return dict(words=len(words), sentences=len(sents), chunks=len(chunks), mean_sentence=round(mean, 1),
                sentence_sd=round(sd, 1), questions=q, cta_position=cta_pos, est_minutes=round(len(words) / 150, 1),
                characters=len(full), scores={k: round(v, 1) for k, v in scores.items()}, issues=issues)
