"""Title & Thumbnail Intelligence.

For every video: >= 3 title concepts, >= 3 thumbnail concepts, every title x thumbnail pair scored,
the strongest pair selected, runners-up kept for YouTube Studio "Test & compare".

Brief (episodes/<slug>/package_brief.json), written from the dossier:
  {"actor": "Nixon", "actor_full": "Richard Nixon", "date": "15 AUG 1971", "date_spoken": "1971",
   "decision": "ended the gold standard", "object": "gold", "number": "$35", "number_meaning": "an ounce of gold",
   "hidden_actor": "Connally", "contradiction": "the diplomats weren't invited", "consequence": "money with nothing behind it",
   "mechanism": "the gold window", "titles": [...optional editor titles...], "thumbnails": [...optional specs...],
   "claims_text": "auto-filled from claims.json"}

Title archetypes (tracked in memory as title_type so performance can be compared later):
  hidden_decision · contradiction · consequence · mechanism · question
"""
from __future__ import annotations

import itertools
import json
import os
import re

from . import thumb_qc, thumbnail

CLICKBAIT = ["shocking", "you won't believe", "insane", "destroyed", "exposed", "secret they", "nobody talks", "gone wrong",
             "the truth about", "what happened next", "mind-blowing", "!!", "?!", "they don't want you"]
STOP = set("the a an of to in on and or for with at by from was were is are it its this that how why what who did does do "
           "be as his her their into than then nobody no not".split())


def content_words(s: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9$']+", s.lower()) if w not in STOP and len(w) > 1}


# ------------------------------------------------------------------ titles
SMALL = set("a an the of to in on and or for at by from with as but".split())


def tcase(s: str) -> str:
    """YouTube title case: capitalise every word except short function words (not the first)."""
    ws = s.split()
    return " ".join(w if (w[:1].isupper() or w[:1] in "$0123456789") else (w if i and w.lower() in SMALL else w[:1].upper() + w[1:])
                    for i, w in enumerate(ws))


def generate_titles(b: dict) -> list[dict]:
    """Deterministic fallback concepts from the brief. Editor-written titles in b['titles'] come first."""
    out = [dict(title=t["title"], type=t.get("type", "editor")) if isinstance(t, dict) else dict(title=t, type="editor")
           for t in b.get("titles", [])]
    g = lambda k: b.get(k, "")  # noqa: E731
    if len(out) >= 3 and not b.get("auto_titles"):
        return out  # templates fill slots mechanically and can imply things the research does not say (e.g. who gave an order)
    cands = []
    if g("hidden_actor") and g("actor") and g("object"):
        cands.append((f"The Man Behind {g('actor')}'s {g('object')} Decision", "hidden_decision"))
    if g("contradiction"): cands.append((f"The Weekend {g('contradiction')}", "contradiction"))
    if g("actor") and g("decision"): cands.append((f"Why {g('actor')} {g('decision')}", "question"))
    if g("consequence") and g("date_spoken"): cands.append((f"How {g('date_spoken')} Gave Us {g('consequence')}", "consequence"))
    if g("mechanism"): cands.append((f"Who Closed {g('mechanism')}?", "mechanism"))
    for t, ty in cands:
        t = tcase(t)
        if t.lower() not in {o["title"].lower() for o in out}: out.append(dict(title=t, type=ty))
    return out


STAKES = r"\b(dollar|money|gold|oil|war|empire|bank|price|world|nuclear|debt|crash|collapse|power|million|billion)s?\b"


def score_title(t: str, b: dict) -> dict:
    """Graded, not pass/fail: a clean but generic title lands around 6, a specific + gap + stakes title near 10."""
    issues = []; s = 5.0; n = len(t); low = t.lower()
    specific = bool(re.search(r"\b1[5-9]\d\d\b|\b20[0-2]\d\b|\$\d", t)) or bool(re.search(r"\b[A-Z][a-z]+\b", t[1:]))
    if specific: s += 1.5
    else: issues.append("no name, date or number: generic")
    gap = bool(re.search(r"\?|\b(why|how|who|behind|really|the (man|weekend|day|night|deal|decision|price))\b", low)) or "n't" in low
    if gap: s += 1.5
    else: issues.append("no curiosity gap (question, hidden actor, or unresolved claim)")
    if re.search(STAKES, low): s += 1
    else: issues.append("no stakes word: why should a stranger care?")
    if 28 <= n <= 50: s += 1
    elif n > 60: s -= 2; issues.append(f"{n} chars: truncated on mobile (keep <= 60)")
    elif n < 25: s -= 0.5; issues.append("very short: may not carry a specific promise")
    if len(re.findall(r"\b[A-Z][a-z]+\b", t)) >= 2 and re.search(r"\b(?!(?:a|an|the|of|to|in|on|and|or|for|at|by|from|with|as|but)\b)[a-z]{4,}\b", t):
        s -= 1; issues.append("inconsistent capitalisation")
    jar = [j for j in b.get("jargon", []) if j.lower() in low]
    if jar: s -= 1; issues.append(f"insider term a stranger may not know: {jar}")
    bait = [c for c in CLICKBAIT if c in low]
    if bait: s -= 4; issues.append(f"clickbait wording: {bait}")
    if sum(w.isupper() and len(w) > 2 for w in t.split()) > 1: s -= 1.5; issues.append("more than one ALL-CAPS word")
    if re.search(r"\b(history of|explained|overview|everything)\b", low): s -= 2; issues.append("encyclopedic framing")
    if low.startswith(("why ", "how ")) and not t.endswith("?") and not gap: s -= 0.5
    # honesty: every content word must appear in the verified claims/dossier text (no promise the video cannot keep)
    ref = (b.get("claims_text", "") + " " + json.dumps(b)).lower()
    unsupported = [w for w in content_words(t) if w not in ref and not w.isdigit() and w not in HONEST_FRAME]
    if unsupported and b.get("claims_text"): s -= 0.75 * len(unsupported); issues.append(f"words not backed by research: {unsupported}")
    return dict(score=round(max(0, min(10, s)), 1), issues=issues)


HONEST_FRAME = {"really", "gave", "us", "man", "weekend", "who", "closed", "day", "behind", "stopped", "being", "lost", "decision"}


# ------------------------------------------------------------------ thumbnails
def generate_thumbnails(b: dict, assets: dict[str, str]) -> list[dict]:
    """Three distinct concepts by default. assets: {'actor': path, 'hidden_actor': path, 'object': path}"""
    out = list(b.get("thumbnails", []))
    have = {s["concept"] for s in out}
    if "decision" not in have and assets.get("actor"):
        out.append(dict(concept="decision", label=b.get("date", ""), headline=b.get("thumb_decision", b.get("decision", "")).upper(),
                        images=[dict(path=assets["actor"], focus=[0.5, 0.32])]))
    if "faultline" not in have and assets.get("actor") and assets.get("hidden_actor"):
        out.append(dict(concept="faultline", number=b.get("hidden_date", b.get("date", "")), headline=b.get("thumb_faultline", "THE REAL DECISION"),
                        seam=[650, 610], number_y=0.86, number_size=84,
                        images=[dict(path=assets["hidden_actor"], focus=[0.5, 0.3], zoom=1.35), dict(path=assets["actor"], focus=[0.55, 0.3], zoom=1.15)]))
    if "number" not in have and b.get("number"):
        out.append(dict(concept="number", number=b["number"], label=b.get("number_meaning", "").upper(),
                        headline=b.get("thumb_number", ""), images=[dict(path=assets.get("actor"), focus=[0.5, 0.3])] if assets.get("actor") else []))
    return out


def thumb_text(spec: dict) -> str:
    return " ".join(str(spec.get(k, "")) for k in ("headline", "label", "number"))


# ------------------------------------------------------------------ pairing
FIT = {("hidden_decision", "faultline"), ("contradiction", "decision"), ("consequence", "number"), ("question", "number"),
       ("mechanism", "decision"), ("question", "decision")}


def pair_score(title: dict, tq: dict, thumb: dict, jargon: list[str] | None = None) -> dict:
    tw, hw = content_words(title["title"]), content_words(thumb_text(thumb))
    overlap = len(tw & hw) / max(1, min(len(tw), len(hw)))
    notes = []; comp = 8.0  # neutral; +1 adds information, +1 concept fit
    if overlap > 0.34: comp -= 6 * overlap; notes.append(f"thumbnail repeats the title ({sorted(tw & hw)})")
    adds = bool(re.search(r"\d", thumb_text(thumb))) and not re.search(r"\d", title["title"])
    if adds: notes.append("thumbnail adds the date/number the title withholds"); comp += 1
    if title["title"].endswith("?") and thumb.get("headline", "").endswith("?"): comp -= 2; notes.append("two questions compete")
    if (title.get("type"), thumb.get("concept")) in FIT: comp += 1; notes.append("image concept tells the same story as the title type")
    jar = [j for j in (jargon or []) if j.lower() in thumb_text(thumb).lower()]
    if jar: comp -= 1.5; notes.append(f"thumbnail text uses insider term {jar}")
    total = 0.42 * title["score"] + 0.42 * tq["score"] + 0.16 * min(10, comp)
    return dict(score=round(total, 2), complementarity=round(min(10, comp), 1), notes=notes)


def title_prior(fmt: str = "long") -> dict:
    """Score bonus per title archetype from measured CTR, only for archetypes with >= MIN_N videos. Empty otherwise."""
    from . import memory
    g = {k: d for k, d in memory.compare_groups("title_type", fmt)["groups"].items() if d["n"] >= memory.MIN_N and d["ctr"] is not None}
    if len(g) < 2: return {}
    mean = sum(d["ctr"] for d in g.values()) / len(g)
    return {k: round(max(-1.5, min(1.5, d["ctr"] - mean)), 1) for k, d in g.items()}


def build(slug_dir: str, brief: dict, assets: dict[str, str], prior: dict | None = None) -> dict:
    """Render all thumbnail concepts, score titles and pairs, write package.json. Never raises on a single concept."""
    titles = generate_titles(brief)
    for t in titles:
        t.update(score_title(t["title"], brief))
        if prior and t["type"] in prior: t["score"] = round(t["score"] + prior[t["type"]], 1); t["prior"] = prior[t["type"]]
    thumbs = []
    for i, spec in enumerate(generate_thumbnails(brief, assets)):
        out = os.path.join(slug_dir, "out", f"thumb_{i + 1}_{spec['concept']}.jpg")
        try:
            thumbnail.render(spec, out); q = thumb_qc.evaluate(out, spec, f"{os.path.basename(slug_dir)}#{spec['concept']}")
            thumbs.append(dict(spec=spec, file=out, **q))
        except Exception as e:  # noqa: BLE001
            thumbs.append(dict(spec=spec, error=f"{type(e).__name__}: {e}", score=0, issues=["render failed"]))
    pairs = []
    for t, th in itertools.product(titles, [x for x in thumbs if not x.get("error")]):
        ps = pair_score(t, th, th["spec"], brief.get("jargon")); pairs.append(dict(title=t["title"], title_type=t["type"], thumb=th["spec"]["concept"], **ps))
    pairs.sort(key=lambda p: -p["score"])
    issues = []
    if len(titles) < 3: issues.append(f"only {len(titles)} title concepts (need 3): add editor titles to the brief")
    if len([x for x in thumbs if not x.get("error")]) < 3: issues.append("fewer than 3 thumbnail concepts rendered")
    chosen = pairs[0] if pairs else None
    ab = []  # Test & compare set: best title with up to 3 different thumbnail concepts
    if chosen:
        ab = [p for p in pairs if p["title"] == chosen["title"]][:3]
    pkg = dict(titles=titles, thumbnails=[{k: v for k, v in x.items() if k != "spec"} | {"concept": x["spec"]["concept"],
               "text": thumb_text(x["spec"]).strip()} for x in thumbs], pairs=pairs[:12], chosen=chosen, test_and_compare=ab, issues=issues)
    json.dump(pkg, open(os.path.join(slug_dir, "package.json"), "w"), indent=1, default=str)
    return pkg
