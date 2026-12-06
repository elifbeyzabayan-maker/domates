"""Vertical Short renderer (1080x1920): archive stills + type cards, cued on narrated phrases, word captions from alignment.

Low-cost companion to the long-form pipeline: one narration chunk, reuses the episode's verified assets and the
thumbnail design system (archive duotone, paper type, one red signal, BEHIND tab).

  python3 -m behind_studio.short_render <episode_dir> [--preview S]
Plan: <episode_dir>/short_plan.json  [{"cue": "phrase in narration", "kind": "image|card|number|list|end", ...}, ...]
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw

from . import thumbnail as T

W, H, FPS = 1080, 1920, 30
RED = (214, 40, 40)


def _words(al: dict) -> list[tuple[str, float, float]]:
    ch, S, E = al["characters"], al["character_start_times_seconds"], al["character_end_times_seconds"]
    out, cur, t0 = [], "", None
    for c, s, e in zip(ch, S, E):
        if c.isspace():
            if cur: out.append((cur, t0, prev_e)); cur = ""
            continue
        if not cur: t0 = s
        cur += c; prev_e = e
    if cur: out.append((cur, t0, prev_e))
    return out


def cue_times(plan: list[dict], words: list[tuple[str, float, float]]) -> list[float]:
    norm = [re.sub(r"[^a-z0-9$]", "", w.lower()) for w, _, _ in words]; ts = []
    for i, p in enumerate(plan):
        key = [re.sub(r"[^a-z0-9$]", "", w.lower()) for w in p["cue"].split()]
        hit = next((words[j][1] for j in range(len(norm)) if norm[j:j + len(key)] == key), None)
        if hit is None: raise ValueError(f"cue not in narration: {p['cue']!r}")
        ts.append(0.0 if i == 0 else hit - 0.08)
    return ts


def text_center(d: ImageDraw.ImageDraw, y: int, s: str, f, fill, stroke=0) -> tuple[int, int, int, int]:
    b = d.textbbox((0, 0), s, font=f); w = b[2] - b[0]; x = (W - w) // 2 - b[0]
    d.text((x, y), s, font=f, fill=fill, stroke_width=stroke, stroke_fill=T.INK)
    return (x + b[0], y + b[1], x + b[2], y + b[3])


def fit(s: str, kind: str, maxw: int, size: int):
    while size > 30:
        f = T.font(kind, size)
        if ImageDraw.Draw(Image.new("RGB", (1, 1))).textlength(s, font=f) <= maxw: return f
        size -= 4
    return T.font(kind, size)


class Shot:
    def __init__(self, spec: dict, base: str):
        self.s = spec; self.img = None
        if spec.get("img"):
            src = Image.open(os.path.join(base, spec["img"])).convert("RGB")
            fx, fy = spec.get("focus", [0.5, 0.35]); z = spec.get("zoom", 1.0)
            scale = max(W * 1.18 * z / src.width, H * 1.18 * z / src.height)
            big = src.resize((int(src.width * scale), int(src.height * scale)), Image.LANCZOS)
            self.img = T.archive_tone(big, target=big.size); self.focus = (fx, fy)

    def frame(self, u: float) -> Image.Image:
        """u = 0..1 progress through the shot (slow push-in on images, type pops in)."""
        s = self.s
        if self.img is not None:
            k = 1.0 + 0.06 * u; bw, bh = self.img.size  # slow push-in
            cw = min(bw, int(bw / (1.18 * k))); chh = min(bh, int(cw * H / W))
            cx = int(self.focus[0] * bw); cy = int(self.focus[1] * bh)
            x0 = max(0, min(bw - cw, cx - cw // 2)); y0 = max(0, min(bh - chh, cy - chh // 2))
            im = self.img.crop((x0, y0, x0 + cw, y0 + chh)).resize((W, H), Image.LANCZOS)
            shade = Image.new("L", (W, H)); sd = ImageDraw.Draw(shade)
            for y in range(H): sd.line([(0, y), (W, y)], fill=int(170 * max(0, (y - H * 0.45) / (H * 0.55)) ** 1.3))
            im = Image.composite(Image.new("RGB", (W, H), T.INK), im, shade)
        else:
            im = Image.new("RGB", (W, H), T.INK)
        d = ImageDraw.Draw(im)
        if s.get("label"):
            f = T.font("mono", 54); b = d.textbbox((0, 0), s["label"], font=f); w = b[2] - b[0]
            x = (W - w) // 2; y = 300
            d.rectangle([x - 22, y - 14, x + w + 22, y + (b[3] - b[1]) + 30], fill=RED); d.text((x - b[0], y), s["label"], font=f, fill=T.PAPER)
        if s["kind"] in ("card", "image") and s.get("headline"):
            y = s.get("y", 1240 if self.img is not None else 760)
            for i, line in enumerate(s["headline"].split("|")):
                f = fit(line, "head", W - 140, s.get("size", 132)); r = text_center(d, y, line, f, s.get("color") and tuple(s["color"]) or T.PAPER, 5 if self.img is not None else 0)
                if s.get("strike") == i: d.line([(r[0] - 20, (r[1] + r[3]) // 2), (r[2] + 20, (r[1] + r[3]) // 2 - 8)], fill=RED, width=16)
                y = r[3] + 34
            if s.get("sub"): text_center(d, y + 10, s["sub"], T.font("mono", 50), (225, 215, 195), 5 if self.img is not None else 0)
        if s["kind"] == "number":
            f = T.font("head", 330); r = text_center(d, 640, s["number"], f, T.PAPER)
            if u > 0.35: d.line([(r[0] - 30, (r[1] + r[3]) // 2 + 20), (r[2] + 30, (r[1] + r[3]) // 2 - 30)], fill=RED, width=26)
            text_center(d, 470, s.get("label_top", ""), T.font("mono", 58), (200, 190, 170))
        if s["kind"] == "list":
            items = s["items"]; n = min(len(items), 1 + int(u * len(items) * 1.25)); y = 620
            for i, it in enumerate(items[:n]):
                f = fit(it, "head", W - 160, 104); col = RED if i == len(items) - 1 else T.PAPER
                r = text_center(d, y, it, f, col); y = r[3] + 70
        if s["kind"] == "end":
            f = T.font("tab", 120); b = d.textbbox((0, 0), "BEHIND", font=f); w = b[2] - b[0]
            x = (W - w) // 2; y = 760
            d.rectangle([x - 40, y - 30, x + w + 40, y + (b[3] - b[1]) + 50], fill=T.PAPER); d.text((x - b[0], y - b[1] + 10), "BEHIND", font=f, fill=T.INK)
            text_center(d, y + 230, "THE EVENT", T.font("mono", 64), T.PAPER)
            text_center(d, y + 340, "Follow for more decisions", T.font("mono", 44), (200, 190, 170))
            text_center(d, y + 400, "made behind closed doors", T.font("mono", 44), (200, 190, 170))
        # BEHIND tab, top left
        f = T.font("tab", 44); d.rectangle([60, 120, 60 + int(d.textlength("BEHIND", font=f)) + 36, 120 + 70], fill=T.PAPER)
        d.text((78, 128), "BEHIND", font=f, fill=T.INK)
        return im


def captions(words, t: float, group: int = 3) -> str | None:
    idx = next((i for i, (_, a, b) in enumerate(words) if a - 0.05 <= t <= b + 0.25), None)
    if idx is None: return None
    g0 = idx - idx % group
    return " ".join(w for w, _, _ in words[g0:g0 + group])


def render(ep_dir: str, preview: float | None = None) -> str:
    plan = json.load(open(os.path.join(ep_dir, "short_plan.json")))
    al = json.load(open(os.path.join(ep_dir, "audio", "short.json")))["alignment"]; words = _words(al)
    audio = os.path.join(ep_dir, "audio", "short.mp3")
    total = al["character_end_times_seconds"][-1] + 1.6
    starts = cue_times(plan, words) + [total]
    base = os.path.join(ep_dir, plan[0].get("assets", "../nixon-gold-window/assets")) if plan[0].get("assets") else os.path.join(ep_dir, "..", "nixon-gold-window", "assets")
    shots = [Shot(p, base) for p in plan]
    end = min(preview or total, total); out = os.path.join(ep_dir, "out", "preview.mp4" if preview else "short.mp4")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    cf = T.font("head", 74)
    p = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-i", audio, "-af", f"apad=pad_dur=2", "-t", f"{end:.2f}", "-c:v", "libx264", "-crf", "19", "-preset", "medium",
                          "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    for n in range(int(end * FPS)):
        t = n / FPS; i = max(k for k in range(len(shots)) if starts[k] <= t)
        u = (t - starts[i]) / max(0.1, starts[i + 1] - starts[i])
        im = shots[i].frame(u)
        if i > 0 and t - starts[i] < 0.12:  # short crossfade between shots
            im = Image.blend(shots[i - 1].frame(1.0), im, (t - starts[i]) / 0.12)
        cap = captions(words, t) if plan[i]["kind"] != "end" else None
        if cap:
            d = ImageDraw.Draw(im); text_center(d, 1560, cap, fit(cap, "head", W - 120, 74), T.PAPER, 6)
        p.stdin.write(im.tobytes())
    p.stdin.close(); p.wait()
    return out


if __name__ == "__main__":
    a = sys.argv[1:]
    print(render(a[0], float(a[a.index("--preview") + 1]) if "--preview" in a else None))
