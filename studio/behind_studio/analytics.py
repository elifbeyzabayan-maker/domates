"""Analytics collection: never blocks production, never fabricates.

Sources, in order:
 1. YouTube Analytics API v2 + Data API v3 (OAuth). Needs env YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN
    (scope https://www.googleapis.com/auth/yt-analytics.readonly + youtube.readonly) and YT_CHANNEL_ID (optional, default MINE).
 2. YouTube Studio CSV exports (Analytics > Advanced mode > Export > CSV): `import_studio_csv` maps the usual columns.
    This is also the only route for metrics the API does not expose (Shorts "viewed vs swiped away", returning viewers in some regions).
 3. Manual JSON (`memory.add_metrics(..., source="manual")`).

Unavailable metric -> absent (None), with the reason in the collection log. Every call is wrapped; failures are logged
to memory/collect_log.jsonl and the function returns what it has.
"""
from __future__ import annotations

import csv
import io
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request

from . import memory

TOKEN_URL = "https://oauth2.googleapis.com/token"
YTA = "https://youtubeanalytics.googleapis.com/v2/reports"
YTD = "https://www.googleapis.com/youtube/v3"
CORE = ["views", "estimatedMinutesWatched", "averageViewDuration", "averageViewPercentage", "subscribersGained",
        "likes", "comments", "shares"]
PACKAGING = ["videoThumbnailImpressions", "videoThumbnailImpressionsClickRate"]
MAP = {"views": "views", "averageViewDuration": "avd_s", "averageViewPercentage": "apv", "subscribersGained": "subscribers_gained",
       "likes": "likes", "comments": "comments", "shares": "shares", "videoThumbnailImpressions": "impressions",
       "videoThumbnailImpressionsClickRate": "ctr"}


def _log(event: str, **kw) -> None:
    with open(os.path.join(memory.DIR, "collect_log.jsonl"), "a") as f:
        f.write(json.dumps(dict(t=time.strftime("%Y-%m-%d %H:%M"), event=event, **kw)) + "\n")


def credentials_status() -> dict:
    need = ["YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN"]
    missing = [k for k in need if not os.environ.get(k)]
    return dict(api=not missing, missing=missing)


class YouTubeAPI:
    def __init__(self):
        st = credentials_status()
        if not st["api"]: raise RuntimeError(f"YouTube API credentials missing: {st['missing']}")
        self.channel = os.environ.get("YT_CHANNEL_ID", "MINE"); self._tok = None; self._exp = 0

    def token(self) -> str:
        if self._tok and time.time() < self._exp - 60: return self._tok
        body = urllib.parse.urlencode(dict(client_id=os.environ["YT_CLIENT_ID"], client_secret=os.environ["YT_CLIENT_SECRET"],
                                           refresh_token=os.environ["YT_REFRESH_TOKEN"], grant_type="refresh_token")).encode()
        d = json.load(urllib.request.urlopen(urllib.request.Request(TOKEN_URL, data=body), timeout=30))
        self._tok, self._exp = d["access_token"], time.time() + d.get("expires_in", 3600); return self._tok

    def get(self, url: str, params: dict) -> dict:
        req = urllib.request.Request(url + "?" + urllib.parse.urlencode(params), headers={"Authorization": f"Bearer {self.token()}"})
        return json.load(urllib.request.urlopen(req, timeout=60))

    def report(self, metrics: list[str], video: str, start: str, end: str, dims: str | None = None, extra: dict | None = None) -> dict:
        ids = "channel==MINE" if self.channel == "MINE" else f"channel=={self.channel}"
        p = dict(ids=ids, startDate=start, endDate=end, metrics=",".join(metrics), filters=f"video=={video}")
        if dims: p["dimensions"] = dims
        p.update(extra or {})
        return self.get(YTA, p)

    def video_meta(self, vid: str) -> dict:
        d = self.get(YTD + "/videos", dict(part="snippet,contentDetails", id=vid))["items"][0]
        dur = d["contentDetails"]["duration"]; m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", dur)
        secs = sum(int(x or 0) * k for x, k in zip(m.groups(), (3600, 60, 1)))
        return dict(title=d["snippet"]["title"], published=d["snippet"]["publishedAt"][:10], duration_s=secs,
                    format="short" if secs <= 180 and "#shorts" in (d["snippet"].get("description", "") + d["snippet"]["title"]).lower() or secs <= 60 else "long")


def _rows(rep: dict) -> list[dict]:
    names = [h["name"] for h in rep.get("columnHeaders", [])]
    return [dict(zip(names, r)) for r in rep.get("rows", [])]


def collect_video(vid: str, start: str = "2020-01-01", end: str | None = None) -> dict:
    """Collect one video via the API. Returns {'stored': bool, 'missing': [...], 'error': ...}. Never raises."""
    end = end or time.strftime("%Y-%m-%d"); out = dict(video=vid, stored=False, missing=[])
    try:
        api = YouTubeAPI()
    except Exception as e:  # noqa: BLE001
        _log("skip_no_credentials", video=vid, reason=str(e)); out["error"] = str(e); return out
    vals: dict = {}
    try:
        meta = api.video_meta(vid); memory.upsert_video(vid, **meta)
        r = _rows(api.report(CORE, vid, start, end)); vals.update({MAP[k]: v for k, v in (r[0] if r else {}).items() if k in MAP})
        try:
            r = _rows(api.report(PACKAGING, vid, start, end)); vals.update({MAP[k]: v for k, v in (r[0] if r else {}).items() if k in MAP})
        except urllib.error.HTTPError as e:
            out["missing"] += ["impressions", "ctr"]; _log("metric_unavailable", video=vid, metrics=PACKAGING, code=e.code)
        try:  # audience retention curve (long-form)
            r = _rows(api.report(["audienceWatchRatio", "relativeRetentionPerformance"], vid, start, end, "elapsedVideoTimeRatio"))
            curve = [(float(x["elapsedVideoTimeRatio"]), float(x["audienceWatchRatio"])) for x in r]
            if curve:
                json.dump(curve, open(os.path.join(memory.DIR, f"retention_{vid}.json"), "w"))
                if meta["duration_s"]:
                    vals["retention_30s"] = round(100 * interp(curve, min(1.0, 30 / meta["duration_s"])), 1)
        except urllib.error.HTTPError as e:
            out["missing"].append("retention_curve"); _log("metric_unavailable", video=vid, metrics=["retention"], code=e.code)
        try:
            r = _rows(api.report(["views"], vid, start, end, "insightTrafficSourceType"))
            vals["traffic_sources"] = {x["insightTrafficSourceType"]: x["views"] for x in r}
        except urllib.error.HTTPError:
            out["missing"].append("traffic_sources")
        if meta["format"] == "short": out["missing"].append("viewed_vs_swiped (Studio CSV only)")
        out["missing"].append("returning_viewers (Studio CSV)")
        memory.add_metrics(vid, vals, "api"); out["stored"] = True; out["values"] = vals
    except Exception as e:  # noqa: BLE001
        out["error"] = f"{type(e).__name__}: {e}"; _log("collect_error", video=vid, error=out["error"])
        if vals: memory.add_metrics(vid, vals, "api"); out["stored"] = True
    return out


def interp(curve: list[tuple[float, float]], x: float) -> float:
    pts = sorted(curve)
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if x0 <= x <= x1: return y0 + (y1 - y0) * (x - x0) / (x1 - x0 or 1)
    return pts[-1][1] if x > pts[-1][0] else pts[0][1]


# ------------------------------------------------------------------ YouTube Studio CSV
STUDIO_COLS = {  # lower-cased header fragment -> memory key
    "impressions click-through rate": "ctr", "impressions": "impressions", "views": "views",
    "average view duration": "avd_s", "average percentage viewed": "apv", "subscribers gained": "subscribers_gained",
    "subscribers": "subscribers_gained", "stayed to watch": "viewed_vs_swiped", "viewed vs. swiped away": "viewed_vs_swiped",
    "returning viewers": "returning_viewers", "likes": "likes", "comments added": "comments", "shares": "shares",
    "duration": "duration_s", "video publish time": "published", "content": "key", "video title": "title",
}


def _num(v: str):
    v = (v or "").strip().replace(",", "").replace("%", "")
    if not v or v in ("-", "—"): return None
    if re.match(r"^\d+:\d{2}(:\d{2})?$", v):
        parts = [int(x) for x in v.split(":")]; return sum(p * 60 ** i for i, p in enumerate(reversed(parts)))
    try: return float(v)
    except ValueError: return v


def import_studio_csv(path_or_text: str, fmt: str | None = None, as_of: str | None = None) -> list[str]:
    """Import a Studio 'Table data.csv'. fmt forces long/short; otherwise duration <= 60 s -> short. Returns stored keys."""
    text = open(path_or_text, encoding="utf-8-sig").read() if os.path.exists(path_or_text) else path_or_text
    rows = list(csv.DictReader(io.StringIO(text))); stored = []
    for row in rows:
        rec: dict = {}
        for h, v in row.items():
            hl = (h or "").lower().strip()
            k = next((key for frag, key in STUDIO_COLS.items() if hl.startswith(frag)), None)
            if k and k not in rec: rec[k] = _num(v) if k not in ("key", "title", "published") else (v or "").strip()
        key = rec.pop("key", None)
        if not key or key.lower() == "total": continue
        f = fmt or ("short" if (rec.get("duration_s") or 999) <= 60 else "long")
        memory.upsert_video(key, format=f, title=rec.pop("title", None), published=(rec.pop("published", None) or "")[:12] or None,
                            duration_s=rec.pop("duration_s", None))
        memory.add_metrics(key, rec, "studio_csv", as_of=as_of); stored.append(key)
    _log("studio_csv_import", rows=len(stored))
    return stored


def import_retention_csv(video_key: str, path: str, duration_s: float | None = None) -> list[tuple[float, float]]:
    """Two columns: position (ratio 0-1, percent, or seconds) and audience retention (% or ratio)."""
    rows = [r for r in csv.reader(open(path, encoding="utf-8-sig")) if r and re.match(r"^[\d.:,%]+$", r[0].strip())]
    pts = []
    for r in rows:
        x, y = _num(r[0]), _num(r[1])
        if x is None or y is None: continue
        if duration_s and x > 1.5: x = x / duration_s
        elif x > 1.5: x = x / 100
        pts.append((float(x), float(y) / 100 if y > 1.5 else float(y)))
    json.dump(pts, open(os.path.join(memory.DIR, f"retention_{video_key}.json"), "w"))
    return pts


def retention_curve(video_key: str) -> list[tuple[float, float]] | None:
    p = os.path.join(memory.DIR, f"retention_{video_key}.json")
    return [tuple(x) for x in json.load(open(p))] if os.path.exists(p) else None
