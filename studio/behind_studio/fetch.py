"""Source acquisition ladder: cheapest reliable method first.

  1. Direct HTTP request (stdlib urllib, cached on disk)
  2. HTML parsing (stdlib html.parser -> readable text, title, publish date)
  3. Official APIs (Wikipedia/Commons, Internet Archive, LoC, FRUS, Federal Register,
     CIA Reading Room search page, GDELT) - see `api_*` helpers
  4. Firecrawl  - only if FIRECRAWL_API_KEY is set and the page needs JS rendering
  5. Browserless - only if BROWSERLESS_TOKEN is set and Firecrawl is unavailable
  6. Apify / RapidAPI - NOT wired in: no source in our workflow needs them yet
     (see docs/research_standards.md, "Tool evaluation").

Every fetch checks robots.txt, never sends credentials to sites, never tries to
pass paywalls/CAPTCHAs/logins, and records the attempt in an access log so the
episode's limitations stay visible.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
from dataclasses import dataclass, field, asdict
from html.parser import HTMLParser

UA = "BehindStudioResearch/1.0 (documentary research; respects robots.txt)"
CACHE_DIR = os.environ.get("BEHIND_FETCH_CACHE", os.path.join(os.path.expanduser("~"), ".cache", "behind_fetch"))
PAYWALL_MARKERS = ("subscribe to continue", "to continue reading", "create a free account", "you've reached your limit",
                   "this content is for subscribers", "captcha", "are you a robot", "access denied")


@dataclass
class FetchResult:
    url: str
    ok: bool
    method: str                     # http | firecrawl | browserless | cache
    status: int | None = None
    title: str = ""
    text: str = ""
    published: str = ""             # ISO date if found in page metadata
    note: str = ""                  # why it failed / what was skipped
    fetched_at: str = field(default_factory=lambda: time.strftime("%Y-%m-%d"))

    def brief(self) -> dict:
        d = asdict(self); d["text"] = d["text"][:300]; return d


# ------------------------------------------------------------------ robots.txt
_robots: dict[str, urllib.robotparser.RobotFileParser | None] = {}


def robots_allows(url: str) -> bool:
    p = urllib.parse.urlparse(url)
    base = f"{p.scheme}://{p.netloc}"
    if base not in _robots:
        rp = urllib.robotparser.RobotFileParser()
        try:
            req = urllib.request.Request(base + "/robots.txt", headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=15) as r:
                rp.parse(r.read().decode("utf-8", "ignore").splitlines())
            _robots[base] = rp
        except urllib.error.HTTPError as e:
            # 4xx: no robots file -> allowed. 5xx: be conservative but do not block research.
            _robots[base] = None if e.code < 500 else None
        except Exception:
            _robots[base] = None
    rp = _robots[base]
    return True if rp is None else rp.can_fetch(UA, url)


# ------------------------------------------------------------------ HTML parsing
class _Readable(HTMLParser):
    SKIP = {"script", "style", "noscript", "nav", "footer", "header", "aside", "form", "svg"}
    BLOCK = {"p", "div", "br", "li", "h1", "h2", "h3", "h4", "tr", "section", "article", "blockquote"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out: list[str] = []; self.skip = 0; self.title = ""; self._in_title = False; self.meta: dict[str, str] = {}

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in self.SKIP: self.skip += 1
        if tag == "title": self._in_title = True
        if tag == "meta":
            k = (a.get("property") or a.get("name") or a.get("itemprop") or "").lower()
            if k and a.get("content"): self.meta[k] = a["content"]
        if tag == "time" and a.get("datetime") and "time" not in self.meta: self.meta["time"] = a["datetime"]
        if tag in self.BLOCK: self.out.append("\n")

    def handle_endtag(self, tag):
        if tag in self.SKIP and self.skip: self.skip -= 1
        if tag == "title": self._in_title = False
        if tag in self.BLOCK: self.out.append("\n")

    def handle_data(self, data):
        if self._in_title: self.title += data
        elif not self.skip: self.out.append(data)


DATE_KEYS = ("article:published_time", "datepublished", "date", "dc.date", "pubdate", "og:published_time", "time")


def parse_html(html: str) -> tuple[str, str, str]:
    p = _Readable(); p.feed(html)
    text = re.sub(r"[ \t]+", " ", "".join(p.out))
    text = re.sub(r"\n\s*\n+", "\n\n", text).strip()
    pub = next((p.meta[k] for k in DATE_KEYS if k in p.meta), "")
    m = re.match(r"\d{4}-\d{2}-\d{2}", pub or "")
    return p.title.strip(), text, (m.group(0) if m else pub[:25])


# ------------------------------------------------------------------ cache
def _cache_path(url: str) -> str:
    os.makedirs(CACHE_DIR, exist_ok=True)
    return os.path.join(CACHE_DIR, hashlib.sha1(url.encode()).hexdigest() + ".json")


def _cache_get(url: str, max_age_days: float) -> FetchResult | None:
    p = _cache_path(url)
    if os.path.exists(p) and time.time() - os.path.getmtime(p) < max_age_days * 86400:
        d = json.load(open(p)); d["method"] = "cache"; return FetchResult(**d)
    return None


def _cache_put(r: FetchResult) -> None:
    if r.ok: json.dump(asdict(r), open(_cache_path(r.url), "w"))


# ------------------------------------------------------------------ rungs
def http_get(url: str, accept: str = "text/html,application/json;q=0.9,*/*;q=0.5", timeout: int = 30,
             retries: int = 4, binary: bool = False):
    """GET with polite backoff on 429/503 (honours Retry-After). Never retries 401/403/451."""
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": accept, "Accept-Encoding": "gzip"})
    for attempt in range(retries + 1):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read()
                if r.headers.get("Content-Encoding") == "gzip": raw = gzip.decompress(raw)
                if binary: return r.status, r.headers.get("Content-Type", ""), raw
                cs = r.headers.get_content_charset() or "utf-8"
                return r.status, r.headers.get("Content-Type", ""), raw.decode(cs, "ignore")
        except urllib.error.HTTPError as e:
            if e.code not in (429, 502, 503, 504) or attempt == retries: raise
            wait = e.headers.get("Retry-After")
            time.sleep(min(60, float(wait)) if wait and wait.isdigit() else 5 * 2 ** attempt)
    raise RuntimeError("unreachable")


def download(url: str, path: str) -> str:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    data = http_get(url, accept="image/*,*/*", binary=True, timeout=60)[2]   # fetch first: no empty file on failure
    if len(data) < 1000: raise RuntimeError(f"suspiciously small download ({len(data)} bytes): {url}")
    open(path, "wb").write(data); return path


def _firecrawl(url: str) -> FetchResult | None:
    key = os.environ.get("FIRECRAWL_API_KEY")
    if not key: return None
    body = json.dumps({"url": url, "formats": ["markdown"], "onlyMainContent": True}).encode()
    req = urllib.request.Request("https://api.firecrawl.dev/v1/scrape", data=body, method="POST",
                                 headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    try:
        d = json.load(urllib.request.urlopen(req, timeout=90))["data"]
        md = d.get("metadata", {})
        return FetchResult(url, True, "firecrawl", 200, md.get("title", ""), d.get("markdown", ""),
                           (md.get("publishedTime") or md.get("article:published_time") or "")[:10])
    except Exception as e:  # noqa: BLE001
        return FetchResult(url, False, "firecrawl", note=f"firecrawl failed: {e}")


def _browserless(url: str) -> FetchResult | None:
    tok = os.environ.get("BROWSERLESS_TOKEN")
    if not tok: return None
    req = urllib.request.Request(f"https://production-sfo.browserless.io/content?token={tok}",
                                 data=json.dumps({"url": url}).encode(), method="POST",
                                 headers={"Content-Type": "application/json"})
    try:
        html = urllib.request.urlopen(req, timeout=90).read().decode("utf-8", "ignore")
        t, txt, pub = parse_html(html)
        return FetchResult(url, True, "browserless", 200, t, txt, pub)
    except Exception as e:  # noqa: BLE001
        return FetchResult(url, False, "browserless", note=f"browserless failed: {e}")


def looks_js_only(text: str) -> bool:
    return len(text) < 600 or "enable javascript" in text.lower()


def looks_paywalled(text: str) -> bool:
    low = text.lower()[:4000]
    return any(m in low for m in PAYWALL_MARKERS)


def fetch(url: str, *, allow_render: bool = True, max_age_days: float = 30, log: list | None = None) -> FetchResult:
    """Fetch a page via the cheapest rung that works. Never bypasses access controls."""
    c = _cache_get(url, max_age_days)
    if c:
        if log is not None: log.append(c.brief())
        return c
    if not robots_allows(url):
        r = FetchResult(url, False, "http", note="robots.txt disallows this URL; not fetched")
        if log is not None: log.append(r.brief())
        return r
    try:
        status, ctype, body = http_get(url)
        if "json" in ctype:
            r = FetchResult(url, True, "http", status, "", body, "")
        elif "html" in ctype or body.lstrip().startswith("<"):
            t, txt, pub = parse_html(body)
            r = FetchResult(url, True, "http", status, t, txt, pub)
        else:
            r = FetchResult(url, True, "http", status, "", body, "", note=f"non-HTML content: {ctype}")
    except urllib.error.HTTPError as e:
        r = FetchResult(url, False, "http", e.code, note=f"HTTP {e.code}")
    except Exception as e:  # noqa: BLE001
        r = FetchResult(url, False, "http", note=f"{type(e).__name__}: {e}")

    if r.ok and looks_paywalled(r.text):
        r.ok = False; r.note = "paywall/login/CAPTCHA detected; not bypassed. Use an archive copy or another source."
    elif allow_render and (not r.ok and r.status not in (401, 402, 403, 451) or r.ok and looks_js_only(r.text)):
        # JS-heavy page: escalate only if a renderer is configured. 401/402/403/451 = access control -> stop.
        for rung in (_firecrawl, _browserless):
            alt = rung(url)
            if alt and alt.ok and not looks_paywalled(alt.text):
                r = alt; break
            if alt and not alt.ok: r.note += f"; {alt.note}"
    _cache_put(r)
    if log is not None: log.append(r.brief())
    return r


# ------------------------------------------------------------------ official APIs (free, no key)
def _json(url: str) -> dict:
    return json.loads(http_get(url, accept="application/json")[2])


def api_wikipedia_summary(title: str) -> dict:
    """Lead-finding only (class D). Gives the article's references to chase."""
    return _json("https://en.wikipedia.org/api/rest_v1/page/summary/" + urllib.parse.quote(title.replace(" ", "_")))


COMMONS_THUMB = 1280   # one of Wikimedia's standard thumbnail steps (https://w.wiki/GHai)


def api_commons_search(query: str, limit: int = 10) -> list[dict]:
    q = urllib.parse.urlencode({"action": "query", "generator": "search", "gsrnamespace": 6, "gsrsearch": query,
                                "gsrlimit": limit, "prop": "imageinfo", "iiprop": "url|size|extmetadata",
                                "iiurlwidth": COMMONS_THUMB, "format": "json"})
    pages = _json("https://commons.wikimedia.org/w/api.php?" + q).get("query", {}).get("pages", {})
    out = []
    for p in pages.values():
        ii = p["imageinfo"][0]; md = ii.get("extmetadata", {})
        g = lambda k: re.sub(r"<[^>]+>", "", md.get(k, {}).get("value", ""))  # noqa: E731
        # Wikimedia throttles non-standard thumbnail widths (429). Small originals are fetched directly.
        url = ii["url"] if (ii.get("width") or 0) <= COMMONS_THUMB else (ii.get("thumburl") or ii["url"])
        out.append(dict(title=p["title"], url=url, original=ii["url"], page=ii.get("descriptionurl"),
                        license=g("LicenseShortName"), artist=g("Artist"), date=g("DateTimeOriginal"),
                        width=ii.get("width"), height=ii.get("height")))
    return out


def api_internet_archive(query: str, rows: int = 20) -> list[dict]:
    q = urllib.parse.urlencode({"q": query, "fl[]": ["identifier", "title", "date", "mediatype", "licenseurl"],
                                "rows": rows, "output": "json"}, doseq=True)
    return _json("https://archive.org/advancedsearch.php?" + q)["response"]["docs"]


def api_loc(query: str, kind: str = "photos") -> list[dict]:
    """Library of Congress JSON API (kind: photos | newspapers | search)."""
    d = _json(f"https://www.loc.gov/{kind}/?" + urllib.parse.urlencode({"q": query, "fo": "json", "c": 25}))
    return [dict(title=r.get("title"), date=r.get("date"), url=r.get("url"), rights=r.get("rights"))
            for r in d.get("results", [])]


def api_federal_register(term: str) -> list[dict]:
    d = _json("https://www.federalregister.gov/api/v1/documents.json?" + urllib.parse.urlencode({"conditions[term]": term, "per_page": 20}))
    return [dict(title=r["title"], date=r["publication_date"], url=r["html_url"], type=r["type"]) for r in d.get("results", [])]


def api_gdelt(query: str, maxrecords: int = 50) -> list[dict]:
    """Recent news discovery (2015+). Used to find WHICH outlets cover a modern event, not as evidence."""
    d = _json("https://api.gdeltproject.org/api/v2/doc/doc?" + urllib.parse.urlencode(
        {"query": query, "mode": "artlist", "format": "json", "maxrecords": maxrecords}))
    return d.get("articles", [])


def frus_url(volume: str, doc: str) -> str:
    """history.state.gov (Foreign Relations of the United States) - primary, class A."""
    return f"https://history.state.gov/historicaldocuments/{volume}/{doc}"


def cia_reading_room_search(query: str) -> str:
    return "https://www.cia.gov/readingroom/search/site/" + urllib.parse.quote(query)
