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
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
import traceback

from . import brand, cta, research, review, script, thumb_qc, thumbnail, voice, voice_qc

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


def cmd_voice(slug, profile="behind_v2", only=None, into=None):
    md = open(ep(slug, "script.md")).read(); out = ep(slug, "audio")
    rep = voice.narrate(md, out, profile, only)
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


def main(argv):
    if not argv or argv[0] in ("-h", "--help"): print(__doc__); return
    c, a = argv[0], argv[1:]
    opt = lambda k, d=None: a[a.index(k) + 1] if k in a else d  # noqa: E731
    if c == "new": cmd_new(a[0], a[1])
    elif c == "research": cmd_research(a[0])
    elif c == "lint": cmd_lint(a[0])
    elif c == "cta": cmd_cta(a[0], a[1])
    elif c == "voice": cmd_voice(a[0], opt("--profile", "behind_v2"), (opt("--only") or "").split(",") if opt("--only") else None, opt("--into"))
    elif c == "voice-qc": print(json.dumps(voice_qc.evaluate(a[0]), indent=1))
    elif c == "thumbnail": cmd_thumbnail(a[0], opt("--legacy"))
    elif c == "brand": cmd_brand(a[0], a[1], a[2])
    elif c == "review": cmd_review(a[0])
    elif c == "lessons": print("\n".join(f"{n:3d}  {k}" for k, n in review.lessons()))
    else: print(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
