"""Pick subscribe-CTA lines that do not repeat recent episodes."""
from __future__ import annotations

import hashlib
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
CFG = os.path.join(HERE, "..", "config", "cta_variants.json")
HISTORY = os.path.join(HERE, "..", "logs", "cta_history.json")


def _load(p, default):
    return json.load(open(p)) if os.path.exists(p) else default


def choose(slug: str, mechanism: str, slot: str = "mid", avoid_last: int = 4, channel: str = "Behind the Event") -> str:
    variants = _load(CFG, {})[slot]
    hist = _load(HISTORY, [])
    recent = {h["i"] for h in hist[-avoid_last * 2:] if h["slot"] == slot}
    # deterministic per slug, skipping recent variants
    start = int(hashlib.sha1(slug.encode()).hexdigest(), 16) % len(variants)
    order = [(start + k) % len(variants) for k in range(len(variants))]
    i = next((k for k in order if k not in recent), order[0])
    if not any(h["slug"] == slug and h["slot"] == slot for h in hist):
        hist.append(dict(slug=slug, slot=slot, i=i)); os.makedirs(os.path.dirname(HISTORY), exist_ok=True)
        json.dump(hist, open(HISTORY, "w"), indent=1)
    else:
        i = next(h["i"] for h in hist if h["slug"] == slug and h["slot"] == slot)
    return variants[i].replace("{mechanism}", mechanism).replace("{channel}", channel)
