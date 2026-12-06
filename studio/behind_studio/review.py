"""Final self-review before an episode is marked complete.

Aggregates every QC report into the ten editorial questions, decides
SHIP / SHIP_WITH_WARNINGS / FIX_FIRST, writes episodes/<slug>/review.md and appends every
issue to logs/qc_log.jsonl so recurring problems become rules (see `lessons()`).

It NEVER blocks production on its own: FIX_FIRST means "correct what is listed, then ship";
if fixes cannot be made before the slot, the publish step ships the best available version and
the issues stay in the log.
"""
from __future__ import annotations

import json
import os
import time
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(HERE, "..", "logs", "qc_log.jsonl")

QUESTIONS = [
    ("opening", "Is the opening immediately intriguing?"),
    ("narrative", "Does the story have a clear narrative and meaningful turning points?"),
    ("sources", "Are all important claims supported by reliable sources?"),
    ("originality", "Does the script sound original rather than AI-generated?"),
    ("voice", "Does the voice sound natural and consistent with the established narrator?"),
    ("visuals", "Do the visuals support the story rather than merely decorate it?"),
    ("thumbnail", "Is the thumbnail compelling, distinctive and readable on mobile?"),
    ("cta", "Is the subscription CTA included naturally?"),
    ("repetition", "Are there repetitive scenes, unnecessary pauses or generic phrases?"),
    ("payoff", "Would a viewer have a meaningful reason to watch until the end?"),
]


def _pick(issues: list[str], *keys: str) -> list[str]:
    return [i for i in issues if any(k in i.lower() for k in keys)]


def review(slug: str, out_dir: str, research: dict | None, script: dict | None, voice: dict | None,
           thumb: dict | None, visuals: dict | None = None, notes: dict | None = None) -> dict:
    notes = notes or {}
    si = (script or {}).get("issues", []); ss = (script or {}).get("scores", {})
    rows = {}

    def row(k, score, issues, note=""):
        rows[k] = dict(score=None if score is None else round(score, 1), issues=issues, note=note)

    row("opening", ss.get("opening"), _pick(si, "opening", "first two"))
    row("narrative", ss.get("narrative"), _pick(si, "climax", "named person", "ending", "over 32 words", "8-minute floor"))
    if research:
        row("sources", min(research["reliability"], research["depth"]),
            [i for i in research["issues"] if "weak" in i or "primary" in i or "date" in i])
    else:
        row("sources", None, ["no research dossier attached"])
    row("originality", ss.get("originality"), _pick(si, "generic", "questions", "monotone", "intensifier", "so/now"))
    row("voice", (voice or {}).get("score"), (voice or {}).get("issues", ["voice QC not run"]) if voice else ["voice QC not run"])
    row("visuals", (visuals or {}).get("score"), (visuals or {}).get("issues", []),
        "manual/visual check: see contact sheet" if not visuals else "")
    row("thumbnail", (thumb or {}).get("score"), (thumb or {}).get("issues", ["thumbnail QC not run"]) if thumb else ["thumbnail QC not run"])
    row("cta", ss.get("cta"), _pick(si, "cta"))
    row("repetition", None, _pick(si, "repeated", "start with") + [i for i in (voice or {}).get("issues", []) if "pause" in i])
    row("payoff", notes.get("payoff_score"), notes.get("payoff_issues", []), notes.get("payoff_note", "editor's judgement"))

    scored = [r["score"] for r in rows.values() if r["score"] is not None]
    overall = round(sum(scored) / len(scored), 1) if scored else 0.0
    hard = [k for k, r in rows.items() if r["score"] is not None and r["score"] < 6]
    verdict = "FIX_FIRST" if hard else ("SHIP_WITH_WARNINGS" if any(r["issues"] for r in rows.values()) else "SHIP")
    result = dict(slug=slug, date=time.strftime("%Y-%m-%d"), overall=overall, verdict=verdict, weakest=hard, rows=rows)

    os.makedirs(out_dir, exist_ok=True)
    lines = [f"# Self-review: {slug}", "", f"**Verdict:** {verdict} · overall {overall}/10 · {result['date']}", "",
             "A technically successful render is not a good video. Every row below is checked; weaknesses are listed, not hidden.",
             "Automatic scores detect symptoms (stock phrases, rushed pauses, unreadable text). A 10 means no symptom was found, not that the work is excellent: the editor rows (payoff, visuals) carry the judgement.", ""]
    for k, q in QUESTIONS:
        r = rows[k]; s = "n/a" if r["score"] is None else f"{r['score']}/10"
        lines.append(f"## {q}\n**{s}**" + (f" · {r['note']}" if r["note"] else ""))
        lines += [f"- {i}" for i in r["issues"]] or ["- no issues found by the automatic checks"]
        lines.append("")
    open(os.path.join(out_dir, "review.md"), "w").write("\n".join(lines))
    json.dump(result, open(os.path.join(out_dir, "review.json"), "w"), indent=1)

    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    with open(LOG, "a") as f:
        for k, r in rows.items():
            for i in r["issues"]:
                f.write(json.dumps(dict(date=result["date"], slug=slug, area=k, issue=i)) + "\n")
    return result


def lessons(top: int = 15) -> list[tuple[str, int]]:
    """Most frequent issue patterns across episodes: feed these back into the style guide and linters."""
    if not os.path.exists(LOG): return []
    c = Counter()
    for line in open(LOG):
        d = json.loads(line); c[(d["area"], d["issue"].split(":")[0][:60])] += 1
    return [(f"{a}: {i}", n) for (a, i), n in c.most_common(top)]
