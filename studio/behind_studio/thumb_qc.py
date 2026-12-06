"""Automatic thumbnail checks (warnings, never blocking).

  words        headline <= 4 words, label/number <= 12 characters
  mobile       headline cap height >= 9 px at 246x138 (YouTube mobile list size)
  contrast     headline text vs. its local background >= 4.5:1
  signal       one red element present, and red stays a small share of the frame
  source       portrait source resolution / halftone scan warning
  distinct     perceptual hash distance from earlier Behind thumbnails (no template repeats)
  honesty      title/thumbnail promise must exist in claims.json (checked in review.py)
"""
from __future__ import annotations

import json
import os

import numpy as np
from PIL import Image

from . import thumbnail as T

HERE = os.path.dirname(os.path.abspath(__file__))
HASHES = os.path.join(HERE, "..", "logs", "thumbnail_hashes.json")


def dhash(im: Image.Image, n: int = 12) -> int:
    g = np.asarray(im.convert("L").resize((n + 1, n), Image.LANCZOS), dtype=np.int16)
    bits = (g[:, 1:] > g[:, :-1]).flatten()
    return int("".join("1" if b else "0" for b in bits), 2)


def rel_lum(rgb) -> float:
    c = np.asarray(rgb, dtype=float) / 255
    c = np.where(c <= 0.03928, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return float(0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2])


def contrast(a, b) -> float:
    la, lb = sorted((rel_lum(a), rel_lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def evaluate(path: str, spec: dict, slug: str = "", record: bool = True) -> dict:
    im = Image.open(path).convert("RGB"); a = np.asarray(im).astype(int)
    issues = []
    words = spec.get("headline", "").split()
    if len(words) > 4: issues.append(f"headline has {len(words)} words (max 4)")
    for k in ("label", "number"):
        if len(spec.get(k, "")) > 12: issues.append(f"{k} longer than 12 characters")
    # mobile size of the headline: font size after fitting, scaled to 246 px width
    size = 0
    if words:
        if spec["concept"] == "decision":
            f, _ = T.fit_lines([w.upper() for w in words], "head", int(T.W * 0.56) - 64, 3, spec.get("size", 116))
        elif spec["concept"] == "number":
            f, _ = T.fit_lines([w.upper() for w in words], "head", int(T.W * 0.58), 2, spec.get("size", 72))
        else:
            f, _ = T.fit_lines([w.upper() for w in words], "head", 640, 2, spec.get("size", 84))
        size = f.size * 0.72 * 246 / T.W  # cap height ~ 0.72 em
        if size < 9: issues.append(f"headline cap height {size:.1f}px on mobile (< 9 px): fewer words")
    # contrast: paper text vs. median of the text region
    region = {"decision": a[110:640, 40:int(T.W * 0.55)], "number": a[150:600, 40:int(T.W * 0.6)]}.get(spec["concept"], a[110:300, 40:700])
    bg = np.median(region.reshape(-1, 3), axis=0)
    c = contrast(T.PAPER, bg)
    if c < 4.5: issues.append(f"headline/background contrast {c:.1f}:1 (< 4.5)")
    # signal red
    red = (a[..., 0] > 170) & (a[..., 1] < 70) & (a[..., 2] < 70)
    share = float(red.mean())
    if share < 0.002: issues.append("no red signal element visible")
    if share > 0.06: issues.append(f"red covers {share:.0%} of the frame: one accent, not a theme")
    # source quality
    for img in spec.get("images", []):
        src = Image.open(img["path"]); need = {"decision": (int(T.W * 0.62), T.H), "number": (int(T.W * 0.34), T.H)}.get(spec["concept"], (T.W, T.H))
        up = max(need[0] / src.width, need[1] / src.height) * img.get("zoom", 1.0)
        if up > 1.6: issues.append(f"{os.path.basename(img['path'])}: upscaled x{up:.1f}: find a higher-resolution archive copy")
        g = np.asarray(src.convert("L").resize((min(src.width, 600), min(src.height, 600))), dtype=float)
        hf = np.abs(np.diff(g, axis=1)).mean()
        if hf > 22: issues.append(f"{os.path.basename(img['path'])}: looks like a halftone/printed scan (texture {hf:.0f})")
    # distinctiveness
    h = dhash(im); hist = json.load(open(HASHES)) if os.path.exists(HASHES) else {}
    ep_ = slug.split("#")[0]
    dists = {k: bin(h ^ v).count("1") for k, v in hist.items() if k.split("#")[0] != ep_}  # other episodes only
    nearest = min(dists.items(), key=lambda kv: kv[1]) if dists else None
    if nearest and nearest[1] < 22: issues.append(f"too similar to earlier thumbnail '{nearest[0]}' (distance {nearest[1]})")
    if record and slug:
        hist[slug] = h; os.makedirs(os.path.dirname(HASHES), exist_ok=True); json.dump(hist, open(HASHES, "w"), indent=1)
    score = max(0.0, 10 - 1.5 * len(issues))
    return dict(score=round(score, 1), mobile_cap_px=round(size, 1), contrast=round(c, 1), red_share=round(share, 4),
                nearest=nearest, issues=issues)
