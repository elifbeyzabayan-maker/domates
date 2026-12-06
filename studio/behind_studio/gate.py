"""Pre-render self-review gate (A-J). Runs automatically before every render.

Every component gets one status:
  PASS            meets the bar
  AUTO_REVISED    the gate fixed it itself (e.g. switched to the next-best title/thumbnail pair) and re-checked
  NEEDS_REVISION  below the bar; the instruction says what to change. The writer revises and re-runs the gate
  NOT_CHECKED     the input does not exist yet (e.g. no audio, no render plan); says what is missing

The gate NEVER blocks production. After `max_attempts` runs on the same episode, or when the deadline flag is set,
the decision is PROCEED_WITH_FALLBACK: render the best version available, keep the open items in the log, and the
post-publish report checks whether they mattered.

  A topic        topic card verdict (topics.py)
  B research     dossier reliability + depth (research.py)
  C hook         first 30 seconds (editorial.first30)
  D structure    narrative roles, density, transitions, ending (editorial.structure)
  E title        chosen title score (packaging.py)
  F thumbnail    chosen thumbnail QC score (packaging.py / thumb_qc.py)
  G retention    beat gaps, silent cards, long shots (editorial.retention)
  H visual-story every shot anchored to a narrated phrase, no image overuse, enough visual change
  I pacing       narration speed and pauses (voice_qc) or estimated length
  J ending + CTA CTA present, not in the climax, spoken in the audio; ending resolves and calls back
"""
from __future__ import annotations

import json
import os
import re
import time

from . import editorial, script

BAR = 7.0
COMPONENTS = [("A", "topic"), ("B", "research"), ("C", "hook"), ("D", "structure"), ("E", "title"), ("F", "thumbnail"),
              ("G", "retention"), ("H", "visual_story"), ("I", "pacing"), ("J", "ending_cta")]


def _j(p):
    return json.load(open(p)) if p and os.path.exists(p) else None


def _row(score, issues, fix="", status=None, note=""):
    if status is None:
        status = "NOT_CHECKED" if score is None else ("PASS" if score >= BAR else "NEEDS_REVISION")
    return dict(status=status, score=None if score is None else round(float(score), 1), issues=issues, fix=fix, note=note)


def cta_in_audio(md: str, audio_dir: str | None) -> dict:
    """Is every CTA line actually spoken? Looks for its words in the chunk's alignment."""
    out = dict(checked=[], missing=[], not_rendered=[])
    for c in script.parse(md):
        if not c.cta: continue
        p = os.path.join(audio_dir or "", c.id + ".json")
        if not audio_dir or not os.path.exists(p): out["not_rendered"].append(c.id); continue
        spoken = re.sub(r"[^a-z0-9]", "", "".join(json.load(open(p))["alignment"]["characters"]).lower())
        want = re.sub(r"[^a-z0-9]", "", c.cta.lower())
        (out["checked"] if want[:60] in spoken else out["missing"]).append(c.id)
    return out


def visual_story(md: str, plan: list[dict] | None, runtime_s: float | None) -> dict:
    if not plan: return _row(None, [], note="no render plan yet: checked again when the shot list exists")
    issues = []; s = 10.0
    text = re.sub(r"[^a-z0-9 ]", "", " ".join(c.text for c in script.parse(md)).lower())
    unanchored = [p for p in plan if p.get("phrase") and re.sub(r"[^a-z0-9 ]", "", p["phrase"].lower()) not in text]
    if unanchored: s -= min(3, len(unanchored)); issues.append(f"{len(unanchored)} shots cued on phrases not in the script (out of sync)")
    imgs = [p.get("img") for p in plan if p.get("img")]
    over = {i: imgs.count(i) for i in set(imgs) if imgs.count(i) >= 3}
    if over: s -= min(2, len(over)); issues.append(f"images used 3+ times: {over}")
    if runtime_s:
        cpm = 60 * len(plan) / runtime_s
        if cpm < 6: s -= 1.5; issues.append(f"{cpm:.1f} visual changes per minute (aim >= 8 for the archive style)")
    return _row(s, issues, "map each shot to the sentence it illustrates; replace repeated images with new archive material")


def run(slug_dir: str, topic: dict | None = None, plan: list[dict] | None = None, deadline: bool = False, max_attempts: int = 2) -> dict:
    md = open(os.path.join(slug_dir, "script.md")).read()
    qc = lambda n: _j(os.path.join(slug_dir, "qc", n))  # noqa: E731
    audio = os.path.join(slug_dir, "audio")
    audio = audio if os.path.isdir(audio) and any(f.endswith(".json") for f in os.listdir(audio)) else None
    rows: dict[str, dict] = {}

    # A topic
    if topic: rows["topic"] = _row(topic["score"] / 10, topic.get("gates", []) + topic.get("issues", [])[:3],
                                   "sharpen the angle: a named decision-maker, a date, a contradiction" if topic["verdict"] != "PRODUCE" else "",
                                   note=f"{topic['verdict']} {topic['score']}/100")
    else: rows["topic"] = _row(None, [], note="no topic card (topics/<slug>.json)")
    # B research
    r = qc("research.json")
    rows["research"] = _row(min(r["reliability"], r["depth"]) if r else None, [i for i in (r or {}).get("issues", [])][:5],
                            "add primary sources for the weakest claims; mark disputed points" , note="" if r else "run: research <slug>")
    # C, D, G editorial
    f30 = editorial.first30(md, audio, plan); st = editorial.structure(md); ret = editorial.retention(md, audio, plan)
    rows["hook"] = _row(f30["score"], f30["issues"], "open on the concrete moment: a name, a date, a contradiction, no channel intro")
    rows["structure"] = _row(st["score"], st["issues"], "cut low-information sections; bridge abrupt transitions; end by answering the opening")
    rows["retention"] = _row(ret["score"], ret["issues"], "a new fact or turn every 30-40 s; shorten silent cards; split long shots")
    # E, F packaging (auto-revision: next-best pair)
    pkg = _j(os.path.join(slug_dir, "package.json"))
    if pkg and pkg.get("chosen"):
        titles = {t["title"]: t for t in pkg["titles"]}; thumbs = {t["concept"]: t for t in pkg["thumbnails"]}
        chosen = pkg["chosen"]; status_t = status_f = None
        ok = [p for p in pkg["pairs"] if titles[p["title"]]["score"] >= BAR and thumbs[p["thumb"]].get("score", 0) >= BAR]
        if (titles[chosen["title"]]["score"] < BAR or thumbs[chosen["thumb"]].get("score", 0) < BAR) and ok:
            new = ok[0]
            if new["title"] != chosen["title"]: status_t = "AUTO_REVISED"
            if new["thumb"] != chosen["thumb"]: status_f = "AUTO_REVISED"
            pkg["chosen"] = new; pkg.setdefault("revisions", []).append(dict(date=time.strftime("%Y-%m-%d"), from_=chosen, to=new))
            json.dump(pkg, open(os.path.join(slug_dir, "package.json"), "w"), indent=1); chosen = new
        t = titles[chosen["title"]]; th = thumbs[chosen["thumb"]]
        rows["title"] = _row(t["score"], t["issues"], "write a specific title: named actor or number, a gap, <= 60 chars", status_t if status_t and t["score"] >= BAR else None,
                             note=f"'{t['title']}' ({t['type']})")
        rows["thumbnail"] = _row(th.get("score"), th.get("issues", []), "fewer words, bigger type, one red signal, sharper source image",
                                 status_f if status_f and th.get("score", 0) >= BAR else None, note=f"concept: {th['concept']}")
    else:
        rows["title"] = _row(None, [], note="no package.json: run `package <slug>`")
        rows["thumbnail"] = _row(None, [], note="no package.json: run `package <slug>`")
    # H visual-story
    rows["visual_story"] = visual_story(md, plan, ret["runtime_s"])
    # I pacing
    v = qc("voice.json"); lint = qc("script.json") or script.lint(md)
    if v and audio:
        rows["pacing"] = _row(v["qc"]["score"], v["qc"]["issues"], "regenerate the flagged chunks; adjust para/beat pauses", note=f"{v['qc'].get('mean_wpm')} wpm")
    else:
        issues = [i for i in lint["issues"] if "minute" in i or "floor" in i or "monotone" in i]
        rows["pacing"] = _row(10 - 1.5 * len(issues), issues, "", note=f"estimate only ({lint.get('est_minutes')} min, no narration yet)")
    # J ending + CTA
    cs = cta_in_audio(md, audio); chunks = script.parse(md); iss = []; s = 10.0
    mids = [c for c in chunks if c.cta and c.id != chunks[-1].id]
    if not mids: s -= 4; iss.append("no mid-video subscribe CTA")
    if not chunks[-1].cta and "subscribe" not in chunks[-1].text.lower(): s -= 2; iss.append("no closing subscribe line in the outro")
    if any(c.cta and c.climax for c in chunks): s -= 4; iss.append("CTA inside the climax chunk")
    if cs["missing"]: s -= 3; iss.append(f"CTA not found in the narration audio of {cs['missing']}")
    if not st["callback"]: s -= 1; iss.append("ending does not call back to the opening")
    iss += [i for i in lint["issues"] if "cta" in i.lower()]
    rows["ending_cta"] = _row(s, iss, "move the CTA after the first payoff, away from the climax; close on the opening image",
                              note=f"CTA spoken in audio: {cs['checked'] or 'not rendered yet'}")

    # attempt bookkeeping + decision (never blocks)
    hist_p = os.path.join(slug_dir, "qc", "gate_history.jsonl"); os.makedirs(os.path.dirname(hist_p), exist_ok=True)
    prior = [json.loads(l) for l in open(hist_p) if l.strip()] if os.path.exists(hist_p) else []
    attempt = 1 + sum(1 for h in prior if h["decision"] == "REVISE_THEN_RERUN")  # clean runs do not use up attempts
    open_items = [k for k, r in rows.items() if r["status"] == "NEEDS_REVISION"]
    if not open_items: decision = "PROCEED"
    elif deadline or attempt >= max_attempts: decision = "PROCEED_WITH_FALLBACK"
    else: decision = "REVISE_THEN_RERUN"
    res = dict(slug=os.path.basename(slug_dir.rstrip("/")), date=time.strftime("%Y-%m-%d %H:%M"), attempt=attempt, decision=decision,
               open_items=open_items, components={f"{L} {k}": rows[k] for L, k in COMPONENTS})
    with open(hist_p, "a") as f: f.write(json.dumps(dict(date=res["date"], attempt=attempt, decision=decision, open=open_items,
                                                          scores={k: r["score"] for k, r in rows.items()})) + "\n")
    json.dump(res, open(os.path.join(slug_dir, "qc", "gate.json"), "w"), indent=1)
    lines = [f"# Pre-render gate: {res['slug']}", "", f"**Decision:** {decision} · attempt {attempt} · {res['date']}", "",
             "The gate never stops production. REVISE_THEN_RERUN means: fix the listed items and run it again; after "
             f"{max_attempts} attempts (or on deadline) the best version renders and the open items stay logged.", "",
             "| | Component | Status | Score | Note |", "|---|---|---|---|---|"]
    for L, k in COMPONENTS:
        r = rows[k]; lines.append(f"| {L} | {k} | {r['status']} | {r['score'] if r['score'] is not None else '-'} | {r['note']} |")
    lines.append("")
    for L, k in COMPONENTS:
        r = rows[k]
        if r["issues"] or r["status"] == "NEEDS_REVISION":
            lines.append(f"## {L} {k}: {r['status']}"); lines += [f"- {i}" for i in r["issues"]]
            if r["status"] == "NEEDS_REVISION" and r["fix"]: lines.append(f"- **Fix:** {r['fix']}")
            lines.append("")
    open(os.path.join(slug_dir, "gate.md"), "w").write("\n".join(lines))
    return res
