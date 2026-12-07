"""Behind Studio CLI.  Run from repo root:  python3 -m studio.behind_studio <command> ...
(or from studio/:  python3 -m behind_studio <command> ...)

  new <slug> "<title>"                 scaffold episodes/<slug>/ (dossier, ledger, script, thumbnail spec)
  research <slug>                      score research depth + source reliability
  lint <slug>                          storytelling QC of episodes/<slug>/script.md
  cta <slug> "<mechanism>"             pick a non-repeating subscribe line (mid + outro)
  voice <slug> [--profile P] [--only a,b] [--into PROJECT_DIR]
                                       narrate with George; --into copies into PROJECT_DIR/build/audio
                                       after backing up what is there
  voice-qc <audio_dir>                 objective narration checks
  thumbnail <slug> [--legacy PROJECT_DIR]
                                       render + QC every spec in thumbnail.json; on failure runs the
                                       episode's legacy tools/thumbnail.py
  brand <PROJECT_DIR> <video> "<cta text>"   add the subscribe identifier at the CTA moment
  review <slug>                        final self-review (writes review.md, logs issues)
  lessons                              most frequent QC issues across episodes

 Performance optimization layer
  topics [--dir topics]                score + rank topic cards (10 criteria, hard gates, memory prior)
  package <slug>                       >= 3 titles x >= 3 thumbnails, pair scoring, chosen pair + Test & compare set
  prerender <slug> [--legacy PROJECT_DIR] [--deadline]
                                       A-J self-review gate (never blocks; writes gate.md)
  produce <slug> [--legacy PROJECT_DIR] [--deadline]
                                       research -> lint -> package -> gate -> legacy render; every optimisation step is
                                       wrapped: if one fails, production continues on the legacy path
  register <key> --slug S --format long|short [--title-type T --thumb C --hook H --category K --published YYYY-MM-DD]
  collect <video_id> [...]             YouTube Analytics API (needs YT_* env); skips cleanly without credentials
  import-csv <file> [--format long|short] [--as-of DATE]     YouTube Studio "Table data.csv"
  import-retention <key> <file> [--duration S]                Studio audience-retention export
  baseline <long|short> key=value ... [--note "..."]           channel-level figures supplied by the editor
  compare <attribute> [--format long|short]                    e.g. thumb_concept, title_type, hook_type, category
  report <key> [--slug S]                                      per-video optimization report + lessons
  insights                                                     findings, hypotheses and mistakes in memory
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
import traceback

from . import (analytics, brand, cta, editorial, gate, memory, packaging, report, research, review, script, thumb_qc,
               thumbnail, topics, voice, voice_qc)

STUDIO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EP = os.path.join(STUDIO, "episodes")


def ep(slug: str, *p: str) -> str:
    return os.path.join(EP, slug, *p)


def _save(slug: str, name: str, data) -> None:
    os.makedirs(ep(slug, "qc"), exist_ok=True)
    json.dump(data, open(ep(slug, "qc", name), "w"), indent=1, default=str)


def cmd_new(slug, title):
    os.makedirs(ep(slug, "research"), exist_ok=True)
    if not os.path.exists(ep(slug, "research", "dossier.md")):
        open(ep(slug, "research", "dossier.md"), "w").write(research.new_dossier_md(title))
    research.Dossier(ep(slug, "research")).save()
    if not os.path.exists(ep(slug, "script.md")):
        shutil.copy(os.path.join(STUDIO, "docs", "templates", "script_template.md"), ep(slug, "script.md"))
    if not os.path.exists(ep(slug, "thumbnail.json")):
        shutil.copy(os.path.join(STUDIO, "docs", "templates", "thumbnail_template.json"), ep(slug, "thumbnail.json"))
    print("created", ep(slug))


def cmd_research(slug):
    r = research.Dossier(ep(slug, "research")).score(); _save(slug, "research.json", r); print(json.dumps(r, indent=1)); return r


def cmd_lint(slug):
    d = research.Dossier(ep(slug, "research"))
    known = {c.id for c in d.script_safe_claims()} if d.claims else None
    r = script.lint(open(ep(slug, "script.md")).read(), known); _save(slug, "script.json", r)
    print(json.dumps(r, indent=1)); return r


def cmd_cta(slug, mechanism):
    out = dict(mid=cta.choose(slug, mechanism, "mid"), outro=cta.choose(slug, mechanism, "outro"))
    print(json.dumps(out, indent=1)); return out


def cmd_voice(slug, profile="behind_v4_raw", only=None, into=None):
    md = open(ep(slug, "script.md")).read(); out = ep(slug, "audio")
    fn = voice.narrate_raw if voice.load_profile(profile).get("mode") == "raw" else voice.narrate
    rep = fn(md, out, profile, only)
    q = voice_qc.evaluate(out); _save(slug, "voice.json", dict(generation=rep, qc=q))
    print(json.dumps(dict(generation=rep, score=q["score"], issues=q["issues"]), indent=1))
    if into:
        dst = os.path.join(into, "build", "audio")
        if os.path.exists(dst):
            bak = dst + ".bak-" + time.strftime("%Y%m%d-%H%M%S"); shutil.copytree(dst, bak); print("backup", bak)
        os.makedirs(dst, exist_ok=True)
        for f in os.listdir(out): shutil.copy(os.path.join(out, f), dst)
        print("copied into", dst)
    return q


def cmd_thumbnail(slug, legacy=None):
    specs = json.load(open(ep(slug, "thumbnail.json")))
    specs = specs if isinstance(specs, list) else [specs]; results = []
    for i, spec in enumerate(specs):
        for im in spec["images"]:
            if not os.path.isabs(im["path"]): im["path"] = ep(slug, im["path"])
        out = ep(slug, "out", f"thumbnail_{i + 1}_{spec['concept']}.jpg")
        try:
            thumbnail.render(spec, out)
            results.append(dict(file=out, **thumb_qc.evaluate(out, spec, f"{slug}#{i + 1}")))
        except Exception as e:  # noqa: BLE001 -> fall back to the episode's legacy thumbnail
            traceback.print_exc()
            if legacy and os.path.exists(os.path.join(legacy, "tools", "thumbnail.py")):
                subprocess.run([sys.executable, "tools/thumbnail.py"], cwd=legacy, check=False)
                results.append(dict(file=os.path.join(legacy, "out", "thumbnail.jpg"), fallback=True, error=str(e)))
            else:
                results.append(dict(error=str(e)))
    _save(slug, "thumbnail.json", results); print(json.dumps(results, indent=1, default=str)); return results


def cmd_brand(project, video, text):
    at = brand.cta_time(project, text)
    if at is None: print("CTA text not found in timeline; video left unchanged"); return None
    out = video.replace(".mp4", "_branded.mp4"); brand.overlay(video, out, at); print("CTA at", round(at, 1), "->", out); return out


def _load(slug, name):
    p = ep(slug, "qc", name); return json.load(open(p)) if os.path.exists(p) else None


def cmd_review(slug):
    th = _load(slug, "thumbnail.json"); best = max(th, key=lambda r: r.get("score", 0)) if th else None
    v = _load(slug, "voice.json")
    notes = json.load(open(ep(slug, "review_notes.json"))) if os.path.exists(ep(slug, "review_notes.json")) else {}
    r = review.review(slug, ep(slug), _load(slug, "research.json"), _load(slug, "script.json"),
                      v["qc"] if v else None, best, notes.get("visuals"), notes)
    print(open(ep(slug, "review.md")).read()); return r


# ------------------------------------------------------------------ optimization layer
TOPICS = os.path.join(STUDIO, "topics")


def _prior(card):
    return memory.category_prior(card.get("category", ""), card.get("format", "long"))


def cmd_topics(folder=TOPICS):
    cards = topics.load_cards(folder); out = []
    for c in cards:
        d = ep(c.get("slug", ""), "qc", "research.json")
        out.append(topics.score(c, json.load(open(d)) if os.path.exists(d) else None, _prior(c)))
    out.sort(key=lambda x: ({"PRODUCE": 0, "SHARPEN": 1}.get(x["verdict"], 2), -x["score"]))
    json.dump(out, open(os.path.join(folder, "_ranking.json"), "w"), indent=1)
    for r in out: print(f"{r['verdict']:8s} {r['score']:5.1f}  {r['slug']:32s} weakest={r['weakest']} {r['gates'] or ''}")
    return out


def topic_for(slug):
    p = os.path.join(TOPICS, slug + ".json")
    if not os.path.exists(p): return None
    c = json.load(open(p)); d = ep(slug, "qc", "research.json")
    return topics.score(c, json.load(open(d)) if os.path.exists(d) else None, _prior(c))


def cmd_package(slug):
    b = json.load(open(ep(slug, "package_brief.json")))
    claims = ep(slug, "research", "claims.json")
    if os.path.exists(claims): b["claims_text"] = json.dumps(json.load(open(claims)))
    assets = {k: (v if os.path.isabs(v) else ep(slug, v)) for k, v in b.get("assets", {}).items()}
    for t in b.get("thumbnails", []):
        for im in t.get("images", []):
            if not os.path.isabs(im["path"]): im["path"] = ep(slug, im["path"])
    pkg = packaging.build(ep(slug), b, assets, packaging.title_prior(b.get("format", "long")))
    for t in pkg["titles"]: print(f"title {t['score']:4.1f} [{t['type']}] {t['title']}  {t['issues'] or ''}")
    for t in pkg["thumbnails"]: print(f"thumb {t.get('score', 0):4.1f} [{t['concept']}] {t.get('issues') or ''}")
    print("chosen:", pkg["chosen"]); print("issues:", pkg["issues"]); return pkg


def cmd_prerender(slug, legacy=None, deadline=False):
    plan = editorial.legacy_render_plan(legacy) if legacy else None
    res = gate.run(ep(slug), topic_for(slug), plan, deadline)
    print(open(ep(slug, "gate.md")).read()); return res


def _safe(name, fn, *a, log=None):
    try:
        return fn(*a)
    except Exception as e:  # noqa: BLE001  an optimisation step must never stop production
        msg = f"{name} failed: {type(e).__name__}: {e} -> continuing"; print("WARN", msg)
        if log is not None: log.append(msg)
        return None


def cmd_produce(slug, legacy=None, deadline=False):
    log: list[str] = []
    _safe("research", cmd_research, slug, log=log); _safe("lint", cmd_lint, slug, log=log)
    if os.path.exists(ep(slug, "package_brief.json")): _safe("package", cmd_package, slug, log=log)
    g = _safe("prerender", cmd_prerender, slug, legacy, deadline, log=log)
    decision = (g or {}).get("decision", "PROCEED_WITH_FALLBACK")
    if decision == "REVISE_THEN_RERUN" and not deadline:
        print("Gate: revise the listed items, then run `produce` again (the second run proceeds regardless).")
        return dict(decision=decision, warnings=log)
    if legacy and os.path.exists(os.path.join(legacy, "tools", "render.py")):
        r = subprocess.run([sys.executable, "tools/render.py"], cwd=legacy, check=False)
        log.append(f"legacy render exit {r.returncode}")
    return dict(decision=decision, warnings=log)


def cmd_report(key, slug=None):
    r = report.build(key, ep(slug) if slug else None)
    print(json.dumps({k: r[k] for k in ("facts", "missing", "hypotheses", "recommendations")}, indent=1)); return r


def _kv(items):
    out = {}
    for x in items:
        k, v = x.split("=", 1)
        try: out[k] = float(v)
        except ValueError: out[k] = v
    return out


def main(argv):
    if not argv or argv[0] in ("-h", "--help"): print(__doc__); return
    c, a = argv[0], argv[1:]
    opt = lambda k, d=None: a[a.index(k) + 1] if k in a else d  # noqa: E731
    if c == "new": cmd_new(a[0], a[1])
    elif c == "research": cmd_research(a[0])
    elif c == "lint": cmd_lint(a[0])
    elif c == "cta": cmd_cta(a[0], a[1])
    elif c == "voice": cmd_voice(a[0], opt("--profile", "behind_v4_raw"), (opt("--only") or "").split(",") if opt("--only") else None, opt("--into"))
    elif c == "voice-qc": print(json.dumps(voice_qc.evaluate(a[0]), indent=1))
    elif c == "thumbnail": cmd_thumbnail(a[0], opt("--legacy"))
    elif c == "brand": cmd_brand(a[0], a[1], a[2])
    elif c == "review": cmd_review(a[0])
    elif c == "lessons": print("\n".join(f"{n:3d}  {k}" for k, n in review.lessons()))
    elif c == "topics": cmd_topics(opt("--dir", TOPICS))
    elif c == "package": cmd_package(a[0])
    elif c == "prerender": cmd_prerender(a[0], opt("--legacy"), "--deadline" in a)
    elif c == "produce": print(json.dumps(cmd_produce(a[0], opt("--legacy"), "--deadline" in a), indent=1))
    elif c == "register":
        v = memory.upsert_video(a[0], slug=opt("--slug"), format=opt("--format", "long"), title=opt("--title"), title_type=opt("--title-type"),
                                thumb_concept=opt("--thumb"), hook_type=opt("--hook"), category=opt("--category"), published=opt("--published"))
        print(json.dumps(v, indent=1))
    elif c == "collect":
        st = analytics.credentials_status()
        if not st["api"]: print(f"YouTube API not configured (missing {st['missing']}): use import-csv. Nothing collected, nothing estimated.")
        for vid in [x for x in a if not x.startswith("--")]: print(json.dumps(analytics.collect_video(vid), indent=1, default=str))
    elif c == "import-csv": print("stored", analytics.import_studio_csv(a[0], opt("--format"), opt("--as-of")))
    elif c == "import-retention": print(len(analytics.import_retention_csv(a[0], a[1], float(opt("--duration")) if opt("--duration") else None)), "points")
    elif c == "baseline":
        vals = _kv([x for x in a[1:] if "=" in x and not x.startswith("--")]); memory.set_baseline(a[0], vals, "manual", opt("--note", ""))
        print(json.dumps(memory.baseline(), indent=1))
    elif c == "compare": print(json.dumps(memory.compare_groups(a[0], opt("--format", "long")), indent=1))
    elif c == "report": cmd_report(a[0], opt("--slug"))
    elif c == "insights":
        for l in memory.lessons(): print(f"{l['date']} {l['kind']:10s} [{l['scope']}] {l['text']}")
    else: print(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
