"""Topic Intelligence: score a topic BEFORE any production money is spent.

A topic card (topics/<slug>.json or a dict) holds the editor's ratings (0-5, each with a one-line reason)
for ten criteria, plus the premise. The module adds automatic signals and hard gates:

  * specificity: a year, a named person and a decision verb in the premise; generic framings penalised
  * hard gates: no central question / no conflict / sources < 2 -> REJECT regardless of ratings
  * research link: if the episode dossier exists, its measured reliability replaces the 'sources' rating
  * performance memory: once enough videos exist (see memory.MIN_N), the category's measured CTR and
    retention move the score up or down; with too little data the prior is ignored, never guessed

Verdict: PRODUCE (>= 80) · SHARPEN (65-79: keep the subject, find a sharper angle) · REJECT (< 65 or a hard gate).
The bar is deliberately high: at a 0.8% channel CTR, an average topic is not good enough.
"""
from __future__ import annotations

import json
import os
import re

CRITERIA = {  # weight (sums to 100), what a 5 means
    "audience_interest": (12, "a broad audience already cares about the people, place or consequence"),
    "curiosity": (14, "there is a question most viewers cannot answer and want to"),
    "relevance": (8, "it explains a mechanism or power structure still operating today"),
    "storytelling": (12, "named actors, a decision, escalation and a turn exist in the record"),
    "engagement": (8, "emotional and intellectual stakes: money, war, betrayal, a moral dilemma"),
    "discovery": (10, "people search for it, or it attaches to recurring news"),
    "competition": (8, "5 = no strong video on this angle; 1 = saturated by large channels"),
    "sources": (10, "primary records and scholarship are reachable"),
    "thumbnail": (9, "one strong archival face, object or number can carry it"),
    "hook": (9, "a concrete opening moment with a contradiction exists"),
}
PRODUCE_FROM, REJECT_BELOW = 80, 65
GENERIC = [r"\bhistory of\b", r"\bthe story of\b", r"\bexplained\b", r"\beverything you need\b", r"\brise and fall\b",
           r"\ba brief\b", r"\boverview\b", r"\bintroduction to\b", r"\b(top|\d+) (facts|things)\b", r"\bbiography\b"]
DECISION_VERBS = r"\b(decid\w*|order\w*|cho\w*|refus\w*|sign\w*|clos\w*|nationali[sz]\w*|embargo\w*|invad\w*|default\w*|devalu\w*|flood\w*|cut\w*|seiz\w*|veto\w*|betray\w*|ban\w*|sold|bought|forced|abandon\w*|stopp\w*|launch\w*|approv\w*)\b"


def specificity(card: dict) -> tuple[float, list[str]]:
    text = " ".join([card.get("premise", ""), card.get("central_question", ""), card.get("working_title", "")])
    notes = []; s = 0.0
    if re.search(r"\b1[5-9]\d\d\b|\b20[0-2]\d\b", text): s += 1
    else: notes.append("no year/date in the premise")
    if card.get("actors") or re.search(r"\b[A-Z][a-z]+ [A-Z][a-z]+\b", text): s += 1
    else: notes.append("no named actor")
    if re.search(DECISION_VERBS, text, re.I): s += 1
    else: notes.append("no decision/action verb: a subject, not a story")
    gen = [g for g in GENERIC if re.search(g, text, re.I)]
    if gen: s -= 1.5; notes.append(f"generic framing: {gen}")
    return s, notes  # -1.5 .. 3


def score(card: dict, dossier_score: dict | None = None, memory_prior: dict | None = None) -> dict:
    r = dict(card.get("ratings", {})); issues = []; gates = []
    missing = [k for k in CRITERIA if k not in r]
    if missing: issues.append(f"unrated criteria (scored 0): {missing}")
    if dossier_score:  # measured beats guessed
        r["sources"] = round(min(5, dossier_score["reliability"] / 2), 1)
    base = sum(w * float(r.get(k, 0)) / 5 for k, (w, _) in CRITERIA.items())
    spec, notes = specificity(card); issues += notes
    total = base + 3 * spec - 4  # specificity: -8.5 .. +5
    prior_note = ""
    if memory_prior and memory_prior.get("n", 0) >= memory_prior.get("min_n", 5):
        adj = max(-8, min(8, memory_prior["delta"]))
        total += adj; prior_note = f"performance prior {adj:+.1f} from {memory_prior['n']} videos in '{card.get('category')}'"
    elif memory_prior:
        prior_note = f"performance prior ignored: n={memory_prior.get('n', 0)} < {memory_prior.get('min_n', 5)}"
    if not card.get("central_question"): gates.append("no central question")
    if not card.get("conflict"): gates.append("no conflict / competing interests stated")
    if float(r.get("sources", 0)) < 2: gates.append("sources < 2: cannot be verified to Behind standards")
    if min(float(r.get("curiosity", 0)), float(r.get("hook", 0))) < 2: gates.append("curiosity or hook < 2: nothing makes a stranger click")
    total = round(max(0, min(100, total)), 1)
    verdict = "REJECT" if gates or total < REJECT_BELOW else ("SHARPEN" if total < PRODUCE_FROM else "PRODUCE")
    weakest = sorted(((float(r.get(k, 0)), k) for k in CRITERIA))[:3]
    return dict(slug=card.get("slug"), score=total, verdict=verdict, gates=gates, issues=issues, prior=prior_note,
                weakest=[k for _, k in weakest], format=card.get("format", "long"))


def rank(cards: list[dict], prior_fn=None) -> list[dict]:
    out = [score(c, None, prior_fn(c) if prior_fn else None) for c in cards]
    return sorted(out, key=lambda x: (x["verdict"] != "PRODUCE", -x["score"]))


def load_cards(folder: str) -> list[dict]:
    return [json.load(open(os.path.join(folder, f))) for f in sorted(os.listdir(folder)) if f.endswith(".json") and not f.startswith("_")]
