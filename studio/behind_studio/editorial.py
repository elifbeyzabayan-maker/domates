"""Script structure review, first-30-seconds check and the retention engine.

Narrative roles may be declared in chunk headers:  ## [ch2] {conflict}   (or inferred by position)
Roles: hook · context · conflict · escalation · turn · consequence · conclusion (the default arc, not a law:
a different order is allowed; missing roles are reported with a reason, not forced).

Timing: if narration exists (episodes/<slug>/audio/<chunk>.json) real alignment times are used, otherwise
words / WPM (default 150) plus the legacy renderer's silent chapter cards.
"""
from __future__ import annotations

import json
import os
import re

from .script import BANNED, TEXTBOOK_OPENERS, parse, sentences

ARC = ["hook", "context", "conflict", "escalation", "turn", "consequence", "conclusion"]
WPM = 150
EXPLAINERS = ["in other words", "simply put", "basically", "to put it simply", "as we mentioned", "as we saw", "as mentioned",
              "it is worth noting", "it's worth noting", "needless to say", "of course,", "let me explain", "to understand this"]
CONNECTIVES = r"^(but|then|that|this|so|and|yet|meanwhile|still|by|within|now|for|at|on|in|when|after|before|two|three|eleven)\b"
STAKES = r"\b(money|war|dollar|gold|oil|empire|power|collapse|millions?|billions?|still|today|every|you|your|world|price|nuclear|lives?|forever|never)\b"
OPEN_LOOP = r"\?|\b(but|until|yet|never|no one|nobody|did not|didn't|not even|still|later|why|without|two days later|it still isn't)\b"
CHANNEL_INTRO = r"\b(welcome|this is behind|on this channel|before we (start|begin)|subscribe|like and)\b"


def roles(md: str) -> dict[str, str]:
    out = {}
    for m in re.finditer(r"^##\s*\[([\w-]+)\][^\n{]*(?:\{(\w+)\})?", md, re.M):
        if m.group(2): out[m.group(1)] = m.group(2)
    return out


def infer_roles(chunks, declared: dict) -> list[str]:
    n = len(chunks); res = []
    for i, c in enumerate(chunks):
        if c.id in declared: res.append(declared[c.id]); continue
        if i == 0: res.append("hook")
        elif c.climax: res.append("turn")
        elif i == n - 1: res.append("conclusion")
        else:
            f = i / max(1, n - 1); res.append("context" if f < 0.3 else "conflict" if f < 0.5 else "escalation" if f < 0.7 else "consequence")
    return res


def facts(s: str) -> set[str]:
    """New-information tokens: names, years, numbers, quoted words."""
    toks = set(re.findall(r"\b(?:1[5-9]\d\d|20[0-2]\d)\b|\$?\d[\d,.]*\s?(?:percent|billion|million|dollars|%)?", s))
    toks |= set(re.findall(r"(?<![.!?]\s)(?<!^)\b[A-Z][a-z]{2,}(?:\s[A-Z][a-z]+)*", s))
    toks |= set(re.findall(r"\"([^\"]{4,40})\"", s))
    return {t.strip() for t in toks if t.strip()}


def _jacc(a: str, b: str) -> float:
    A = {w for w in re.findall(r"[a-z']+", a.lower()) if len(w) > 3}; B = {w for w in re.findall(r"[a-z']+", b.lower()) if len(w) > 3}
    return len(A & B) / max(1, len(A | B))


# ------------------------------------------------------------------ timing
def timeline(md: str, audio_dir: str | None = None, card_s: float = 2.6, tail_s: float = 0.6) -> list[dict]:
    """Per-sentence start/end seconds in the rendered video (legacy layout: chapter card before each chN)."""
    chunks = parse(md); t = 0.0; out = []
    for c in chunks:
        if c.id.startswith("ch"): out.append(dict(chunk=c.id, kind="card", t0=t, t1=t + card_s, text="")); t += card_s
        al = None
        if audio_dir and os.path.exists(os.path.join(audio_dir, c.id + ".json")):
            al = json.load(open(os.path.join(audio_dir, c.id + ".json")))["alignment"]
        text = "".join(al["characters"]) if al else c.text
        pos = 0
        for s in sentences(c.text):
            k = text.find(s[:25], pos)
            if al and k >= 0:
                s0 = al["character_start_times_seconds"][k]; e_i = min(len(text) - 1, k + len(s) - 1)
                s1 = al["character_end_times_seconds"][e_i]; pos = k + len(s)
            else:
                s0 = pos / WPM * 60 if not al else 0; s1 = s0 + len(s.split()) / WPM * 60; pos += len(s.split())
            out.append(dict(chunk=c.id, kind="speech", t0=t + s0, t1=t + s1, text=s))
        dur = (al["character_end_times_seconds"][-1] if al else len(c.text.split()) / WPM * 60)
        t += dur + tail_s
    return out


# ------------------------------------------------------------------ first 30 seconds
def first30(md: str, audio_dir: str | None = None, render_plan: list | None = None) -> dict:
    tl = [x for x in timeline(md, audio_dir) if x["kind"] == "speech" and x["t0"] < 30]
    text = " ".join(x["text"] for x in tl); low = text.lower(); sents = [x["text"] for x in tl]
    chunks = parse(md); issues = []; s = 10.0
    first = sents[0] if sents else ""
    if re.search(CHANNEL_INTRO, low): s -= 3; issues.append("channel intro / subscribe request inside the first 30 s")
    if any(re.search(p, first.lower()) for p in TEXTBOOK_OPENERS) or any(b in low for b in BANNED): s -= 3; issues.append("generic opener in the first 30 s")
    if not re.search(r"\b(1[5-9]\d\d|20[0-2]\d)\b|\b[A-Z][a-z]+ [A-Z][a-z]+\b|\$\d", " ".join(sents[:2])):
        s -= 2; issues.append("no concrete anchor (date, name, number) in the first two sentences")
    if not re.search(STAKES, low): s -= 2; issues.append("no stakes: nothing says why this matters to the viewer")
    if not re.search(OPEN_LOOP, low): s -= 2; issues.append("no open loop: nothing is left unresolved")
    if first and len(first.split()) > 28: s -= 1; issues.append(f"first sentence is {len(first.split())} words: start faster")
    if first and not re.search(OPEN_LOOP + r"|" + STAKES + r"|\b(decide|decided|future|last|first|only)\b", first.lower()):
        s -= 1; issues.append("first sentence creates no curiosity on its own")
    concl = " ".join(c.text for c in chunks[-2:]) if len(chunks) > 2 else ""
    if concl and _jacc(text, concl) > 0.28: s -= 1.5; issues.append("the opening gives away the ending")
    nums = len(re.findall(r"\d", text))
    if nums > 14: s -= 1; issues.append("too many figures in the opening: one strong number beats five")
    if render_plan:
        if render_plan and render_plan[0].get("kind") in ("chapter", "endcard", "logo"): s -= 2; issues.append("video opens on a title/logo card")
        changes = [p for p in render_plan if p["t0"] < 30]
        if len(changes) < 4: s -= 1; issues.append(f"only {len(changes)} visual changes in the first 30 s")
    words = len(text.split())
    return dict(score=round(max(0, s), 1), words_in_30s=words, sentences=len(sents), first_sentence=first, issues=issues)


# ------------------------------------------------------------------ structure
def structure(md: str) -> dict:
    chunks = parse(md); decl = roles(md); rl = infer_roles(chunks, decl)
    issues = []; s = 10.0; seen: set[str] = set(); per = []
    present = [r for r in ARC if r in rl]
    missing = [r for r in ARC if r not in rl]
    if missing: issues.append(f"arc roles not covered: {missing} (fine if deliberate; declare roles with {{role}})")
    order = [ARC.index(r) for r in rl if r in ARC]
    if order and order != sorted(order): issues.append(f"roles out of the default order: {rl} (check it is deliberate)")
    if "conflict" not in rl[: max(2, int(len(rl) * 0.5))] and not any(re.search(r"\b(wanted|against|refused|feared|but)\b", c.text, re.I) for c in chunks[:3]):
        s -= 2; issues.append("no conflict in the first half: who wants what, against whom?")
    prev_last = ""
    for c, role in zip(chunks, rl):
        new = facts(c.text) - seen; seen |= facts(c.text)
        wc = max(1, len(c.text.split())); dens = 100 * len(new) / wc
        per.append(dict(chunk=c.id, role=role, words=wc, new_facts=len(new), density=round(dens, 1)))
        if role not in ("hook", "conclusion") and wc > 60 and dens < 2.5:
            s -= 1; issues.append(f"[{c.id}] adds little new information ({len(new)} new facts in {wc} words)")
        exp = [e for e in EXPLAINERS if e in c.text.lower()]
        if exp: s -= 0.5; issues.append(f"[{c.id}] unnecessary explanation markers: {exp}")
        first = sentences(c.text)[0] if c.text else ""
        backref = re.search(r"\b(that|this|these|those|it|he|she|they|his|their|the same|meanwhile|to see why|to understand)\b", " ".join(first.lower().split()[:7]))
        if prev_last and first and _jacc(first, prev_last) < 0.04 and not re.search(CONNECTIVES, first.lower()) and not backref and role != "conclusion":
            issues.append(f"[{c.id}] abrupt transition: first line does not connect to the previous section")
        prev_last = " ".join(sentences(c.text)[-2:])
    # redundancy across sections
    ss = [(c.id, x) for c in chunks for x in sentences(c.text) if len(x.split()) > 6]
    for i in range(len(ss)):
        for j in range(i + 1, len(ss)):
            if ss[i][0] != ss[j][0] and _jacc(ss[i][1], ss[j][1]) > 0.5:
                s -= 0.5; issues.append(f"repeats itself: [{ss[i][0]}] and [{ss[j][0]}]: '{ss[j][1][:60]}…'")
    # encyclopedic predictability: sections that all open on a date
    date_starts = sum(bool(re.match(r"^(in|by|on)\s+(\w+\s)?(1[5-9]\d\d|20[0-2]\d)", (sentences(c.text) or [""])[0].lower())) for c in chunks)
    if date_starts >= max(3, len(chunks) // 2): s -= 2; issues.append(f"{date_starts} sections open with a date: reads like an encyclopedia timeline")
    # ending
    body = [x for x in sentences(" ".join(c.text for c in chunks)) if x not in {c.cta for c in chunks}]
    last = body[-1] if body else ""
    if last.endswith("?"): s -= 1.5; issues.append("ends on a question instead of a conclusion")
    hook = chunks[0].text if chunks else ""
    callback = _jacc(hook, " ".join(body[-3:])) > 0.08
    if not callback: issues.append("ending does not call back to the opening question/moment")
    return dict(score=round(max(0, s), 1), roles=rl, sections=per, callback=callback, issues=issues)


# ------------------------------------------------------------------ retention engine
def retention(md: str, audio_dir: str | None = None, render_plan: list | None = None, max_gap: float = 40.0) -> dict:
    tl = timeline(md, audio_dir); issues = []; s = 10.0
    speech = [x for x in tl if x["kind"] == "speech"]
    seen: set[str] = set(); beats = []
    for x in speech:
        nf = facts(x["text"]) - seen; seen |= facts(x["text"])
        turn = re.search(r"\b(but|then|until|instead|never|not|no one|nobody|only|first time|secret|absent|without)\b|\?", x["text"].lower())
        if nf or turn: beats.append(x["t0"])
    gaps = [(a, b) for a, b in zip(beats, beats[1:]) if b - a > max_gap]
    for a, b in gaps: s -= 1.5; issues.append(f"{b - a:.0f} s without a new fact or turn ({a:.0f}-{b:.0f} s)")
    total = tl[-1]["t1"] if tl else 0
    silent = [x for x in tl if x["kind"] == "card"]
    dead = sum(x["t1"] - x["t0"] for x in silent)
    if dead > 8: s -= 1; issues.append(f"{len(silent)} silent chapter cards = {dead:.0f} s without narration ({100 * dead / max(1, total):.0f}% of runtime): shorten cards to ~1.2 s or narrate over them")
    chunk_len = {}
    for x in speech: chunk_len[x["chunk"]] = chunk_len.get(x["chunk"], 0) + (x["t1"] - x["t0"])
    for c, d in chunk_len.items():
        if d > 120: s -= 0.5; issues.append(f"[{c}] runs {d:.0f} s: long sections need an internal turn or a visual chapter change")
    vis = {}
    if render_plan:
        long_shots = [p for p in render_plan if p["t1"] - p["t0"] > 12 and p.get("kind") not in ("endcard",)]
        for p in long_shots[:6]: issues.append(f"shot '{p.get('kind')}:{p.get('img') or p.get('text', '')[:20]}' holds {p['t1'] - p['t0']:.0f} s")
        s -= min(2, 0.4 * len(long_shots))
        kinds = [p.get("kind") for p in render_plan]
        runs = max((len(list(g)) for _, g in __import__("itertools").groupby(kinds)), default=0)
        if runs >= 4: s -= 0.5; issues.append(f"{runs} consecutive shots of the same type: vary the visual pattern")
        imgs = [p.get("img") for p in render_plan if p.get("img")]
        reuse = {i: imgs.count(i) for i in set(imgs) if imgs.count(i) >= 3}
        if reuse: issues.append(f"images reused 3+ times: {reuse}")
        vis = dict(shots=len(render_plan), changes_per_min=round(60 * len(render_plan) / max(1, total), 1), long_shots=len(long_shots), reuse=reuse)
    return dict(score=round(max(0, s), 1), runtime_s=round(total, 1), beats=len(beats), beat_gaps=len(gaps),
                silent_card_s=round(dead, 1), visual=vis, issues=issues)


def legacy_render_plan(project_dir: str, md: str | None = None) -> list[dict] | None:
    """Estimate shot timings of a legacy production (tools/render.py PLAN) without audio: phrase position x WPM."""
    p = os.path.join(project_dir, "tools", "render.py")
    if not os.path.exists(p): return None
    src = open(p).read(); m = re.search(r"^PLAN = \[.*?^\]", src, re.S | re.M)
    if not m: return None
    ns: dict = {"GOLD": 0, "RED": 0, "GREY": 0, "WHITE": 0, "cr": lambda k: k}
    exec(m.group(0), ns)  # noqa: S102  (trusted repo code: the plan literal only)
    md = md or open(os.path.join(project_dir, "script.md")).read()
    chunks = {c.id: c.text for c in parse(md)}; out = []; t = 0.0
    for cid, chap, shots in ns["PLAN"]:
        if chap: out.append(dict(kind="chapter", t0=t, t1=t + 2.6)); t += 2.6
        text = chunks.get(cid, ""); norm = re.sub(r"[^a-z0-9 ]", "", text.lower()); words = norm.split()
        starts = []
        for phrase, sh in shots:
            k = norm.find(re.sub(r"[^a-z0-9 ]", "", phrase.lower())); starts.append(len(norm[:max(0, k)].split()) / WPM * 60)
        starts[0] = 0.0; dur = len(words) / WPM * 60
        for i, (phrase, sh) in enumerate(shots):
            a = starts[i]; b = starts[i + 1] if i + 1 < len(shots) else dur + 0.6
            out.append(dict(kind=sh.get("kind"), img=sh.get("img"), phrase=phrase, text=sh.get("text") or sh.get("headline") or "", t0=t + a, t1=t + b))
        t += dur + 0.6
    return out
