"""Performance memory: what each published video was (topic, title, thumbnail, hook, structure)
and how it performed. Long-form and Shorts are NEVER mixed.

Files (studio/memory/):
  videos.json     one record per video: production attributes + metric snapshots (each with date and source)
  baseline.json   channel-level figures (e.g. supplied by the editor), kept separate from per-video data
  lessons.jsonl   findings that passed the evidence rules, plus hypotheses clearly marked as such

Evidence rules:
  * a group comparison needs >= MIN_N videos per group (default 5) of the SAME format
  * CTR: impressions-weighted, Wilson 90% intervals; a difference counts only if the intervals do not overlap
  * retention (APV/AVD): Welch t on video-level values, |t| >= 1.83 (approximately p < 0.1) and n >= MIN_N
  * anything below that is reported as "insufficient data", never as a conclusion
  * no value is ever filled in: missing metrics stay None
"""
from __future__ import annotations

import json
import math
import os
import statistics
import time

HERE = os.path.dirname(os.path.abspath(__file__))
DIR = os.environ.get("BEHIND_MEMORY_DIR", os.path.join(HERE, "..", "memory"))
MIN_N = int(os.environ.get("BEHIND_MIN_N", "5"))
FORMATS = ("long", "short")
METRICS_LONG = ["impressions", "ctr", "views", "avd_s", "apv", "retention_30s", "subscribers_gained", "returning_viewers",
                "likes", "comments", "shares"]
METRICS_SHORT = ["views", "viewed_vs_swiped", "apv", "avd_s", "completion", "subscribers_gained", "likes", "comments", "shares"]


def _p(name): os.makedirs(DIR, exist_ok=True); return os.path.join(DIR, name)


def load_videos() -> list[dict]:
    p = _p("videos.json"); return json.load(open(p)) if os.path.exists(p) else []


def save_videos(v: list[dict]) -> None:
    tmp = _p("videos.json.tmp"); json.dump(v, open(tmp, "w"), indent=1, ensure_ascii=False); os.replace(tmp, _p("videos.json"))


def upsert_video(key: str, **attrs) -> dict:
    """key = YouTube video id or episode slug. attrs: slug, format, category, title, title_type, thumb_concept,
    hook_type, structure, duration_s, published, topic_score, ..."""
    if attrs.get("format") and attrs["format"] not in FORMATS: raise ValueError("format must be 'long' or 'short'")
    vs = load_videos(); v = next((x for x in vs if x["key"] == key), None)
    if v is None: v = dict(key=key, metrics=[]); vs.append(v)
    v.update({k: val for k, val in attrs.items() if val is not None}); save_videos(vs); return v


def add_metrics(key: str, metrics: dict, source: str, window: str = "lifetime", as_of: str | None = None) -> None:
    """Store a snapshot. Only keys with real values are stored; source is mandatory (api | studio_csv | manual)."""
    if source not in ("api", "studio_csv", "manual"): raise ValueError("source must be api, studio_csv or manual")
    clean = {k: v for k, v in metrics.items() if v is not None and v != ""}
    vs = load_videos(); v = next((x for x in vs if x["key"] == key), None)
    if v is None: v = dict(key=key, metrics=[]); vs.append(v)
    v["metrics"].append(dict(as_of=as_of or time.strftime("%Y-%m-%d"), window=window, source=source, values=clean))
    save_videos(vs)


def latest(v: dict, window: str = "lifetime") -> dict:
    snaps = [m for m in v.get("metrics", []) if m["window"] == window]
    return snaps[-1]["values"] if snaps else {}


def set_baseline(fmt: str, values: dict, source: str, note: str = "") -> None:
    p = _p("baseline.json"); b = json.load(open(p)) if os.path.exists(p) else {}
    b[fmt] = dict(values=values, source=source, note=note, as_of=time.strftime("%Y-%m-%d")); json.dump(b, open(p, "w"), indent=1)


def baseline() -> dict:
    p = _p("baseline.json"); return json.load(open(p)) if os.path.exists(p) else {}


# ------------------------------------------------------------------ statistics
def wilson(clicks: float, n: float, z: float = 1.645) -> tuple[float, float]:
    if n <= 0: return (0.0, 1.0)
    p = clicks / n; d = 1 + z * z / n; c = p + z * z / (2 * n); m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((c - m) / d, (c + m) / d)


def welch_t(a: list[float], b: list[float]) -> float | None:
    if len(a) < 2 or len(b) < 2: return None
    va, vb = statistics.variance(a), statistics.variance(b)
    se = math.sqrt(va / len(a) + vb / len(b))
    return None if se == 0 else (statistics.mean(a) - statistics.mean(b)) / se


def compare_groups(attr: str, fmt: str = "long", window: str = "lifetime", min_n: int = MIN_N) -> dict:
    """Compare videos grouped by a production attribute (e.g. thumb_concept) within ONE format."""
    groups: dict[str, list[dict]] = {}
    for v in load_videos():
        if v.get("format") != fmt or not v.get(attr): continue
        groups.setdefault(str(v[attr]), []).append(latest(v, window))
    out = {"attribute": attr, "format": fmt, "groups": {}, "findings": [], "insufficient": []}
    for g, rows in groups.items():
        imp = sum(r.get("impressions", 0) or 0 for r in rows if r.get("ctr") is not None)
        clk = sum((r.get("impressions", 0) or 0) * r["ctr"] / 100 for r in rows if r.get("ctr") is not None)
        apv = [r["apv"] for r in rows if r.get("apv") is not None]
        out["groups"][g] = dict(n=len(rows), impressions=imp, ctr=round(100 * clk / imp, 2) if imp else None,
                                ctr_ci=[round(100 * x, 2) for x in wilson(clk, imp)] if imp else None,
                                apv_mean=round(statistics.mean(apv), 1) if apv else None, apv=apv)
        if len(rows) < min_n: out["insufficient"].append(f"{g}: n={len(rows)} < {min_n}")
    ok = {g: d for g, d in out["groups"].items() if d["n"] >= min_n}
    names = sorted(ok)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            A, B = ok[a], ok[b]
            if A["ctr_ci"] and B["ctr_ci"] and (A["ctr_ci"][0] > B["ctr_ci"][1] or B["ctr_ci"][0] > A["ctr_ci"][1]):
                hi, lo = (a, b) if A["ctr"] > B["ctr"] else (b, a)
                out["findings"].append(f"CTR: '{hi}' beats '{lo}' ({ok[hi]['ctr']}% vs {ok[lo]['ctr']}%, 90% intervals do not overlap)")
            t = welch_t(A["apv"], B["apv"])
            if t is not None and abs(t) >= 1.83 and len(A["apv"]) >= min_n and len(B["apv"]) >= min_n:
                hi, lo = (a, b) if t > 0 else (b, a)
                out["findings"].append(f"APV: '{hi}' retains better than '{lo}' ({ok[hi]['apv_mean']}% vs {ok[lo]['apv_mean']}%, t={abs(t):.2f})")
    for d in out["groups"].values(): d.pop("apv")
    return out


def relative_to_format(key: str, window: str = "lifetime", min_prev: int = 3) -> dict:
    """One video against the median of EARLIER videos of the same format."""
    vs = load_videos(); v = next(x for x in vs if x["key"] == key); fmt = v.get("format")
    prev = [x for x in vs if x.get("format") == fmt and x["key"] != key and (x.get("published") or "") < (v.get("published") or "9")]
    cur = latest(v, window); out = {"format": fmt, "n_previous": len(prev), "vs_median": {}}
    if len(prev) < min_prev:
        out["note"] = f"only {len(prev)} earlier {fmt} videos: comparison withheld (need {min_prev})"; return out
    for m in (METRICS_LONG if fmt == "long" else METRICS_SHORT):
        vals = [latest(x, window).get(m) for x in prev]; vals = [x for x in vals if x is not None]
        if cur.get(m) is not None and len(vals) >= min_prev:
            med = statistics.median(vals); out["vs_median"][m] = dict(value=cur[m], median=med, ratio=round(cur[m] / med, 2) if med else None)
    return out


def category_prior(category: str, fmt: str = "long", min_n: int = MIN_N) -> dict:
    """Score adjustment for topic scoring: category APV/CTR vs. format average, only with enough data."""
    rows = [latest(v) for v in load_videos() if v.get("format") == fmt]
    cat = [latest(v) for v in load_videos() if v.get("format") == fmt and v.get("category") == category]
    n = len(cat); res = dict(n=n, min_n=min_n, delta=0.0)
    if n < min_n or len(rows) < min_n * 2: return res
    def mean(rs, k):
        x = [r[k] for r in rs if r.get(k) is not None]; return statistics.mean(x) if x else None
    d = 0.0
    for k, w in (("ctr", 2.0), ("apv", 0.15)):
        a, b = mean(cat, k), mean(rows, k)
        if a is not None and b: d += w * (a - b) if k == "ctr" else w * (a - b)
    res["delta"] = round(d, 1); return res


# ------------------------------------------------------------------ lessons
def add_lesson(text: str, kind: str, evidence: str, scope: str = "long", key: str | None = None) -> None:
    """kind: finding (passed evidence rules) | hypothesis (plausible, not proven) | mistake (process error to avoid)."""
    if kind not in ("finding", "hypothesis", "mistake"): raise ValueError(kind)
    with open(_p("lessons.jsonl"), "a") as f:
        f.write(json.dumps(dict(date=time.strftime("%Y-%m-%d"), kind=kind, scope=scope, text=text, evidence=evidence, key=key),
                           ensure_ascii=False) + "\n")


def lessons(scope: str | None = None, kind: str | None = None) -> list[dict]:
    p = _p("lessons.jsonl")
    if not os.path.exists(p): return []
    out = [json.loads(l) for l in open(p) if l.strip()]
    return [l for l in out if (not scope or l["scope"] in (scope, "both")) and (not kind or l["kind"] == kind)]
