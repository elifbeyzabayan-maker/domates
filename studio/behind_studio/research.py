"""Source register, claim ledger and research-depth scoring for one episode.

Files (episodes/<slug>/research/):
  sources.json   list of sources (id, url, title, publisher, kind, cls, published, accessed, verification)
  claims.json    list of claims  (id, text, type, sources[], status, note)
  dossier.md     the nine investigative questions, answered (headings are fixed, see QUESTIONS)

Rules enforced here (see docs/research_standards.md):
  * at most FIVE news publishers per episode (primary/academic/archive/official are unlimited)
  * key and disputed claims need >= 2 INDEPENDENT sources; wire copies and syndications of the
    same report count once
  * every source keeps URL + publication date + access date
  * nothing at verification NV reaches the script
"""
from __future__ import annotations

import json
import os
import re
import urllib.parse
from dataclasses import dataclass, field, asdict

NEWS_LIMIT = 5
KINDS = {"primary", "official", "archive", "academic", "book", "news", "reference", "dataset"}
UNLIMITED = {"primary", "official", "archive", "academic", "dataset"}
CLASS = {"A": "primary/official record", "B": "peer-reviewed / university press", "C": "reputable secondary", "D": "lead only"}
VERIFICATION = {"FULL", "SE", "MS", "NV"}
CLAIM_TYPES = {"fact", "interpretation", "disputed"}

QUESTIONS = [
    "What exactly happened?",
    "Who were the main actors?",
    "What did each actor want?",
    "What were the competing interests?",
    "Chronology",
    "Hidden mechanisms",
    "Consequences",
    "Disputed or uncertain",
    "Most compelling underexplored angle",
]

# Wire services: a story carried by many outlets "via Reuters" is ONE source.
WIRE_MARKERS = {"reuters": "Reuters", "associated press": "AP", "(ap)": "AP", "agence france-presse": "AFP", "afp": "AFP"}


@dataclass
class Source:
    id: str
    url: str
    title: str
    publisher: str
    kind: str
    cls: str
    published: str = ""
    accessed: str = ""
    verification: str = "SE"
    origin: str = ""          # original reporter if this is a copy, e.g. "Reuters"
    note: str = ""


@dataclass
class Claim:
    id: str
    text: str
    type: str = "fact"
    sources: list[str] = field(default_factory=list)
    key: bool = False          # carries the story -> needs 2 independent sources
    status: str = "open"       # open | verified | weak | rejected
    note: str = ""


def domain(url: str) -> str:
    h = urllib.parse.urlparse(url).netloc.lower()
    return h[4:] if h.startswith("www.") else h


class Dossier:
    def __init__(self, root: str):
        self.root = root; os.makedirs(root, exist_ok=True)
        self.sources: list[Source] = [Source(**s) for s in self._load("sources.json")]
        self.claims: list[Claim] = [Claim(**c) for c in self._load("claims.json")]

    def _load(self, name):
        p = os.path.join(self.root, name)
        return json.load(open(p)) if os.path.exists(p) else []

    def save(self):
        json.dump([asdict(s) for s in self.sources], open(os.path.join(self.root, "sources.json"), "w"), indent=1, ensure_ascii=False)
        json.dump([asdict(c) for c in self.claims], open(os.path.join(self.root, "claims.json"), "w"), indent=1, ensure_ascii=False)

    # -------------------------------------------------------------- registration
    def news_publishers(self) -> set[str]:
        return {s.publisher for s in self.sources if s.kind == "news"}

    def add_source(self, **kw) -> Source:
        s = Source(id=kw.pop("id", f"S{len(self.sources) + 1:02d}"), **kw)
        if s.kind not in KINDS: raise ValueError(f"kind must be one of {sorted(KINDS)}")
        if s.cls not in CLASS: raise ValueError("cls must be A/B/C/D")
        if s.kind == "news" and s.publisher not in self.news_publishers() and len(self.news_publishers()) >= NEWS_LIMIT:
            raise ValueError(f"news publisher pool is full ({NEWS_LIMIT}): {sorted(self.news_publishers())}. "
                             "Use one of these, or a primary/academic/archive source.")
        if any(x.url == s.url for x in self.sources): return next(x for x in self.sources if x.url == s.url)
        self.sources.append(s); return s

    def add_claim(self, text: str, sources: list[str], type: str = "fact", key: bool = False, note: str = "") -> Claim:
        if type not in CLAIM_TYPES: raise ValueError(type)
        c = Claim(f"C{len(self.claims) + 1:02d}", text, type, sources, key, "open", note)
        self.claims.append(c); return c

    # -------------------------------------------------------------- verification logic
    def by_id(self, sid: str) -> Source | None:
        return next((s for s in self.sources if s.id == sid), None)

    def independent_groups(self, ids: list[str]) -> set[str]:
        """Collapse sources that are copies of the same original reporting."""
        groups = set()
        for sid in ids:
            s = self.by_id(sid)
            if not s: continue
            origin = s.origin
            if not origin:
                low = (s.title + " " + s.note).lower()
                origin = next((v for k, v in WIRE_MARKERS.items() if k in low), "")
            groups.add(origin or (s.publisher if s.kind == "news" else s.url))
        return groups

    def evaluate(self) -> None:
        for c in self.claims:
            srcs = [self.by_id(i) for i in c.sources if self.by_id(i)]
            usable = [s for s in srcs if s.verification != "NV" and s.cls != "D"]
            indep = self.independent_groups([s.id for s in usable])
            need = 2 if (c.key or c.type == "disputed") else 1
            if not usable: c.status = "weak"; c.note = "no usable source (only NV/D)"
            elif len(indep) < need: c.status = "weak"; c.note = f"needs {need} independent sources, has {len(indep)}"
            else: c.status = "verified"; c.note = ""

    # -------------------------------------------------------------- scoring
    def score(self) -> dict:
        self.evaluate()
        issues = []
        dossier_p = os.path.join(self.root, "dossier.md")
        text = open(dossier_p).read() if os.path.exists(dossier_p) else ""
        answered = 0
        for q in QUESTIONS:
            m = re.search(r"^##\s*" + re.escape(q) + r"\s*$(.*?)(?=^##\s|\Z)", text, re.M | re.S | re.I)
            body = (m.group(1) if m else "").strip()
            if len(re.findall(r"\w+", body)) >= 25 and "TODO" not in body: answered += 1
            else: issues.append(f"dossier: '{q}' missing or under 25 words")
        n = len(self.sources)
        prim = sum(s.cls == "A" for s in self.sources); acad = sum(s.cls == "B" for s in self.sources)
        dated = sum(bool(s.published) for s in self.sources)
        full = sum(s.verification == "FULL" for s in self.sources)
        news = self.news_publishers()
        verified = sum(c.status == "verified" for c in self.claims); weak = [c for c in self.claims if c.status != "verified"]
        disputed = sum(c.type == "disputed" for c in self.claims)
        if prim < 3: issues.append(f"only {prim} primary (class A) sources; aim for 3+")
        if n and dated < n: issues.append(f"{n - dated} sources without a publication date")
        if len(news) > NEWS_LIMIT: issues.append("news publisher limit exceeded")
        if not disputed: issues.append("no disputed/uncertain claim recorded: every real story has one")
        for c in weak: issues.append(f"{c.id} {c.status}: {c.note} :: {c.text[:70]}")
        depth = round(10 * (0.45 * answered / len(QUESTIONS) + 0.2 * min(prim, 5) / 5 + 0.1 * min(acad, 3) / 3
                            + 0.15 * (verified / len(self.claims) if self.claims else 0) + 0.1 * min(disputed, 2) / 2), 1)
        reliability = round(10 * ((prim * 1.0 + acad * 0.9 + sum(s.cls == "C" for s in self.sources) * 0.6) / n if n else 0)
                            * (0.7 + 0.3 * (full / n if n else 0)), 1)
        return dict(depth=depth, reliability=reliability, questions_answered=answered, sources=n, primary=prim,
                    academic=acad, news_publishers=sorted(news), claims=len(self.claims), claims_verified=verified,
                    disputed=disputed, issues=issues)

    def script_safe_claims(self) -> list[Claim]:
        self.evaluate(); return [c for c in self.claims if c.status == "verified"]


def new_dossier_md(title: str) -> str:
    body = "\n\n".join(f"## {q}\nTODO" for q in QUESTIONS)
    return f"# Research dossier: {title}\n\nEvery statement cites claim IDs (C01…) from claims.json.\n\n{body}\n"
