"""Per-video optimization report (after publication). Facts and hypotheses are kept apart.

Inputs: memory/videos.json (production attributes + metric snapshots), memory/retention_<key>.json (curve, if
collected), the episode script (to map the curve onto sections). Nothing is estimated: a metric that was not collected
is printed as "not collected" with the route to get it.

Output: episodes/<slug>/performance_report.md + lessons appended to memory (kind=hypothesis unless the
evidence rules in memory.py are met).
"""
from __future__ import annotations

import os
import time

from . import analytics, editorial, memory

ROUTE = {"ctr": "YouTube API (videoThumbnailImpressionsClickRate) or Studio CSV", "impressions": "API or Studio CSV",
         "retention_30s": "API retention curve or Studio retention CSV", "viewed_vs_swiped": "Studio CSV only (Shorts)",
         "returning_viewers": "Studio CSV"}


def section_retention(curve: list[tuple[float, float]], tl: list[dict]) -> list[dict]:
    """Audience kept per script section: drop from section start to end, per minute."""
    if not curve or not tl: return []
    total = tl[-1]["t1"]; out = []
    secs: dict[str, list[float]] = {}
    for x in tl: secs.setdefault(x["chunk"], [x["t0"], x["t1"]]); secs[x["chunk"]][1] = x["t1"]
    for c, (a, b) in secs.items():
        ya, yb = analytics.interp(curve, a / total), analytics.interp(curve, b / total)
        out.append(dict(chunk=c, t0=round(a), t1=round(b), start=round(100 * ya, 1), end=round(100 * yb, 1),
                        drop_per_min=round(100 * (ya - yb) / max(0.1, (b - a) / 60), 1)))
    return out


def build(key: str, slug_dir: str | None = None, record: bool = True) -> dict:
    v = next((x for x in memory.load_videos() if x["key"] == key), None)
    if v is None: raise KeyError(f"{key} not in memory: register it with `register` first")
    fmt = v.get("format", "long"); m = memory.latest(v); metrics = memory.METRICS_LONG if fmt == "long" else memory.METRICS_SHORT
    rel = memory.relative_to_format(key); base = memory.baseline().get(fmt, {})
    curve = analytics.retention_curve(key); md = None; sections = []
    slug_dir = slug_dir or (os.path.join(os.path.dirname(memory.HERE), "episodes", v["slug"]) if v.get("slug") else None)
    if slug_dir and os.path.exists(os.path.join(slug_dir, "script.md")):
        md = open(os.path.join(slug_dir, "script.md")).read()
        audio = os.path.join(slug_dir, "audio")
        sections = section_retention(curve, editorial.timeline(md, audio if os.path.isdir(audio) else None)) if curve else []
    facts, hyps, recs = [], [], []
    for k in metrics:
        if m.get(k) is not None:
            line = f"{k}: {m[k]}"
            if k in rel.get("vs_median", {}): line += f" (x{rel['vs_median'][k]['ratio']} vs median of {rel['n_previous']} earlier {fmt} videos)"
            elif base.get("values", {}).get(k) is not None: line += f" (channel baseline {base['values'][k]}, {base.get('source')})"
            facts.append(line)
    missing = [f"{k}: not collected ({ROUTE.get(k, 'API or Studio CSV')})" for k in metrics if m.get(k) is None]
    strongest = weakest = None
    if len(sections) >= 3:
        body = [s for s in sections if s["chunk"] != "outro"]
        weakest = max(body, key=lambda s: s["drop_per_min"]); strongest = min(body, key=lambda s: s["drop_per_min"])
        hyps.append(f"steepest loss in [{weakest['chunk']}] ({weakest['t0']}-{weakest['t1']} s, -{weakest['drop_per_min']} pts/min): "
                    "check that section's density, transition and visuals")
        recs.append(f"compare [{weakest['chunk']}] with [{strongest['chunk']}] (best hold): reuse what the stronger section does")
    ctr, bctr = m.get("ctr"), base.get("values", {}).get("ctr")
    if ctr is not None and bctr:
        hyps.append(f"CTR {ctr}% vs channel baseline {bctr}%: one video is not evidence; the title/thumbnail approach "
                    f"('{v.get('title_type')}' / '{v.get('thumb_concept')}') is judged only after {memory.MIN_N} videos per approach")
    if m.get("retention_30s") is not None and m["retention_30s"] < 60:
        hyps.append(f"only {m['retention_30s']}% still watching at 30 s: the hook (type '{v.get('hook_type')}') is the first suspect")
    for attr in ("title_type", "thumb_concept", "hook_type", "category"):
        cg = memory.compare_groups(attr, fmt)
        facts += [f"[{attr}] {x}" for x in cg["findings"]]
        if cg["insufficient"] and v.get(attr): recs.append(f"[{attr}] not comparable yet: {', '.join(cg['insufficient'][:3])}")
    res = dict(key=key, format=fmt, date=time.strftime("%Y-%m-%d"), production={k: v.get(k) for k in
               ("slug", "title", "title_type", "thumb_concept", "hook_type", "category", "topic_score", "duration_s", "published")},
               facts=facts, missing=missing, sections=sections, strongest=strongest, weakest=weakest, hypotheses=hyps, recommendations=recs)
    if record:
        for h in hyps: memory.add_lesson(h, "hypothesis", f"report {res['date']} on {key}", fmt, key)
    if slug_dir:
        lines = [f"# Performance report: {v.get('title') or key}", "", f"{fmt} · {res['date']} · key `{key}`", "",
                 "## Production choices"] + [f"- {k}: {x}" for k, x in res["production"].items() if x is not None] + ["",
                 "## Measured (facts)"] + ([f"- {x}" for x in facts] or ["- nothing collected yet"]) + ["", "## Not collected"] + \
                [f"- {x}" for x in missing] + [""]
        if sections:
            lines += ["## Retention by section", "| section | time | start % | end % | loss/min |", "|---|---|---|---|---|"]
            lines += [f"| {s['chunk']} | {s['t0']}-{s['t1']} s | {s['start']} | {s['end']} | {s['drop_per_min']} |" for s in sections] + [""]
        lines += ["## Hypotheses (not conclusions)"] + ([f"- {x}" for x in hyps] or ["- none yet"]) + ["", "## Next actions"] + \
                 ([f"- {x}" for x in recs] or ["- collect metrics after 7 and 28 days"])
        open(os.path.join(slug_dir, "performance_report.md"), "w").write("\n".join(lines) + "\n")
    return res
