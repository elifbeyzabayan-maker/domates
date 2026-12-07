"""Archive-style video renderer for Behind: vertical Shorts (1080x1920) and long-form (1920x1080).

Archive stills + type cards, cued on narrated phrases; word captions from the ElevenLabs alignment; the thumbnail design
system (archive duotone, paper type, one red signal, BEHIND tab). Chapters are labels on the first shot of a section:
no silent chapter cards (retention finding on the USSR video).

  python3 -m behind_studio.short_render <episode_dir> [--plan short_plan.json] [--preview S]

Plan JSON: {"size": "short"|"long", "assets": "../x/assets", "chunks": ["hook", "ch1", ...],
            "shots": [{"chunk": "ch1", "cue": "phrase in narration", "kind": "image|card|number|list|split|quote|end", ...}]}
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys

from PIL import Image, ImageDraw

from . import thumbnail as T

W, H, FPS = 1080, 1920, 30
RED = (214, 40, 40)
DIM = (225, 215, 195)
GAP = 0.7  # seconds of room tone between narration chunks


def _words(al: dict, offset: float = 0.0) -> list[tuple[str, float, float]]:
    ch, S, E = al["characters"], al["character_start_times_seconds"], al["character_end_times_seconds"]
    out, cur, t0, pe = [], "", 0.0, 0.0
    for c, s, e in zip(ch, S, E):
        if c.isspace():
            if cur: out.append((cur, t0 + offset, pe + offset)); cur = ""
            continue
        if not cur: t0 = s
        cur += c; pe = e
    if cur: out.append((cur, t0 + offset, pe + offset))
    return out


def _n(w: str) -> str:
    return re.sub(r"[^a-z0-9$]", "", w.lower())


def cue_times(shots: list[dict], words_by_chunk: dict, chunk_start: dict) -> list[float]:
    """Shot start = first word of its cue phrase (a section's first shot starts in the gap before the section)."""
    ts = []
    for i, p in enumerate(shots):
        ws = words_by_chunk[p["chunk"]]; norm = [_n(w) for w, _, _ in ws]; key = [_n(w) for w in p["cue"].split()]
        hit = next((ws[j][1] for j in range(len(norm)) if norm[j:j + len(key)] == key), None)
        if hit is None: raise ValueError(f"cue not in narration of [{p['chunk']}]: {p['cue']!r}")
        first_of_chunk = i == 0 or shots[i - 1]["chunk"] != p["chunk"]
        if i == 0: ts.append(0.0)
        elif first_of_chunk and hit - ws[0][1] < 1.0: ts.append(chunk_start[p["chunk"]] - GAP * 0.6)
        else: ts.append(hit - 0.08)
    return ts


def text_center(d, y, s, f, fill, stroke=0, cx=None):
    b = d.textbbox((0, 0), s, font=f); w = b[2] - b[0]; x = (cx if cx is not None else W // 2) - w // 2 - b[0]
    d.text((x, y), s, font=f, fill=fill, stroke_width=stroke, stroke_fill=T.INK)
    return (x + b[0], y + b[1], x + b[2], y + b[3])


def fit(s, kind, maxw, size):
    dd = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    while size > 28 and dd.textlength(s, font=T.font(kind, size)) > maxw: size -= 4
    return T.font(kind, size)


def wrap(s, kind, size, maxw):
    f = T.font(kind, size); dd = ImageDraw.Draw(Image.new("RGB", (1, 1))); lines, cur = [], ""
    for w in s.split():
        if dd.textlength((cur + " " + w).strip(), font=f) <= maxw: cur = (cur + " " + w).strip()
        else: lines.append(cur); cur = w
    return lines + [cur], f


class Shot:
    def __init__(self, spec: dict, base: str):
        self.s = spec; self.img = None; self._shade = None; self.side = False
        if spec.get("img"):
            src = Image.open(os.path.join(base, spec["img"])).convert("RGB")
            z = spec.get("zoom", 1.0)
            # portrait photo in a widescreen frame: photo fills the right half, text sits on the left
            self.side = W > H and src.height > src.width * 0.9 and spec.get("layout") != "full"
            pw = W // 2 if self.side else W
            scale = max(pw * 1.18 * z / src.width, H * 1.18 * z / src.height)
            big = src.resize((int(src.width * scale), int(src.height * scale)), Image.LANCZOS)
            self.img = T.archive_tone(big, target=big.size); self.focus = spec.get("focus", [0.5, 0.35])
        self.bgimg = None
        if not spec.get("img") and spec.get("bg") and spec["kind"] != "end":
            from PIL import ImageFilter
            src = Image.open(os.path.join(base, spec["bg"])).convert("RGB"); sc = max(W * 1.12 / src.width, H * 1.12 / src.height)
            rs = src.resize((int(src.width * sc), int(src.height * sc)), Image.LANCZOS); big = T.archive_tone(rs, target=rs.size)
            big = big.filter(ImageFilter.GaussianBlur(4))
            self.bgimg = Image.blend(Image.new("RGB", big.size, T.INK), big, 0.24)

    def _bg(self, u):
        if self.img is None:
            if self.bgimg is None: return Image.new("RGB", (W, H), T.INK)
            bw, bh = self.bgimg.size; k = 1.0 + 0.04 * u; cw, ch = int(bw / (1.12 * k)), int(bh / (1.12 * k))
            x0, y0 = (bw - cw) // 2, (bh - ch) // 2
            return self.bgimg.crop((x0, y0, x0 + cw, y0 + ch)).resize((W, H), Image.BILINEAR)
        bw, bh = self.img.size
        k = 1.0 + 0.07 * (u if self.s.get("move", "in") == "in" else 1 - u)  # slow push-in / pull-out
        pw = W // 2 if self.side else W
        cw = min(bw, int(bw / (1.18 * k))); ch = min(bh, int(cw * H / pw))
        if ch > bh: ch = bh; cw = int(ch * pw / H)
        cx = self.focus[0] * bw + self.s.get("pan", 0) * (u - 0.5) * bw * 0.06; cy = self.focus[1] * bh
        x0 = int(max(0, min(bw - cw, cx - cw / 2))); y0 = int(max(0, min(bh - ch, cy - ch / 2)))
        im = self.img.crop((x0, y0, x0 + cw, y0 + ch)).resize((pw, H), Image.BILINEAR)
        if self.side:
            canvas = Image.new("RGB", (W, H), T.INK); mask = Image.new("L", (pw, H)); md = ImageDraw.Draw(mask)
            for x in range(pw): md.line([(x, 0), (x, H)], fill=int(255 * min(1, x / (pw * 0.28))))
            canvas.paste(im, (W - pw, 0), mask); return canvas
        if self._shade is None:
            self._shade = Image.new("L", (W, H)); sd = ImageDraw.Draw(self._shade); a = 0.42 if H > W else 0.38
            for y in range(H): sd.line([(0, y), (W, y)], fill=int(190 * max(0, (y - H * a) / (H * (1 - a))) ** 1.25))
        out = Image.composite(Image.new("RGB", (W, H), T.INK), im, self._shade)
        return Image.blend(out, Image.new("RGB", (W, H), T.INK), self.s["dim"]) if self.s.get("dim") else out

    def frame(self, u: float) -> Image.Image:
        s = self.s; long_ = W > H; im = self._bg(u); d = ImageDraw.Draw(im); on_img = self.img is not None and not self.side
        st = 5 if on_img else 0; cx = int(W * 0.26) if self.side else None; mw = int(W * 0.46) if self.side else W - 160
        top = s.get("chapter") or s.get("label")
        if top:
            chap = bool(s.get("chapter"))
            f = T.font("mono", 46 if long_ else 54); b = d.textbbox((0, 0), top, font=f); w = b[2] - b[0]
            x = (cx or W // 2) - w // 2; y = int(H * (0.12 if long_ else 0.156))
            d.rectangle([x - 22, y - 14, x + w + 22, y + (b[3] - b[1]) + 30], fill=T.PAPER if chap else RED)
            d.text((x - b[0], y), top, font=f, fill=T.INK if chap else T.PAPER)
        if s["kind"] in ("card", "image") and s.get("headline"):
            y = int(H * s.get("y", (0.6 if long_ else 0.646) if on_img else (0.33 if long_ else 0.396)))
            for i, line in enumerate(s["headline"].split("|")):
                f = fit(line, "head", mw, s.get("size", 118 if long_ else 132))
                r = text_center(d, y, line, f, tuple(s["color"]) if s.get("color") else T.PAPER, st, cx)
                if s.get("strike") == i: d.line([(r[0] - 20, (r[1] + r[3]) // 2), (r[2] + 20, (r[1] + r[3]) // 2 - 8)], fill=RED, width=16)
                y = r[3] + 30
            if s.get("sub"): text_center(d, y + 10, s["sub"], fit(s["sub"], "mono", mw, 46 if long_ else 50), DIM, st, cx)
        if s["kind"] == "number":
            f = T.font("head", 300 if long_ else 330); y = int(H * (0.3 if long_ else 0.333))
            r = text_center(d, y, s["number"], f, T.PAPER)
            if s.get("strike", True) and u > 0.35: d.line([(r[0] - 30, (r[1] + r[3]) // 2 + 20), (r[2] + 30, (r[1] + r[3]) // 2 - 30)], fill=RED, width=26)
            text_center(d, y - (110 if long_ else 170), s.get("label_top", ""), T.font("mono", 54), DIM)
            if s.get("sub"): text_center(d, r[3] + 50, s["sub"], T.font("head", 80), T.PAPER)
        if s["kind"] == "list":
            items = s["items"]; n = min(len(items), 1 + int(u * len(items) * 1.25)); y = int(H * (0.25 if long_ else 0.323))
            for i, it in enumerate(items[:n]):
                r = text_center(d, y, it, fit(it, "head", W - 200, 96 if long_ else 104), RED if i == len(items) - 1 and s.get("last_red", True) else T.PAPER)
                y = r[3] + (50 if long_ else 70)
        if s["kind"] == "split":
            for j, (head, sub) in enumerate(s["sides"]):
                cx = W // 4 + j * W // 2 if long_ else W // 2; y = int(H * (0.3 if long_ else 0.25 + 0.3 * j))
                r = text_center(d, y, head, T.font("head", 120), RED if j == 0 else T.PAPER, cx=cx)
                lines, f = wrap(sub, "mono", 40, (W // 2 if long_ else W) - 160)
                for k_, ln in enumerate(lines): text_center(d, r[3] + 40 + k_ * 56, ln, f, DIM, cx=cx)
            if long_: d.line([(W // 2, int(H * 0.25)), (W // 2, int(H * 0.62))], fill=RED, width=6)
        if s["kind"] == "quote":
            lines, f = wrap("“" + s["text"] + "”", "head", 86 if long_ else 80, W - 240); y = int(H * (0.28 if long_ else 0.33))
            for ln in lines: r = text_center(d, y, ln, f, T.PAPER, st); y = r[3] + 26
            text_center(d, y + 30, s.get("who", ""), T.font("mono", 44), DIM if on_img else RED, st)
        if s["kind"] == "end":
            f = T.font("tab", 120); b = d.textbbox((0, 0), "BEHIND", font=f); w = b[2] - b[0]; x = (W - w) // 2; y = int(H * (0.3 if long_ else 0.396))
            d.rectangle([x - 40, y - 30, x + w + 40, y + (b[3] - b[1]) + 50], fill=T.PAPER); d.text((x - b[0], y - b[1] + 10), "BEHIND", font=f, fill=T.INK)
            text_center(d, y + 230, "THE EVENT", T.font("mono", 64), T.PAPER)
            for k_, ln in enumerate(s.get("lines", ["Follow for more decisions", "made behind closed doors"])):
                text_center(d, y + 340 + 60 * k_, ln, T.font("mono", 44), DIM)
        f = T.font("tab", 40 if long_ else 44); x0, y0 = (70, 60) if long_ else (60, 120)
        d.rectangle([x0, y0, x0 + int(d.textlength("BEHIND", font=f)) + 34, y0 + 64], fill=T.PAPER); d.text((x0 + 17, y0 + 7), "BEHIND", font=f, fill=T.INK)
        if s.get("credit"):
            cf = T.font("mono", 22); d.text((W - 30 - d.textlength(s["credit"], font=cf), H - 40), s["credit"], font=cf, fill=(150, 142, 128))
        return im


def caption(words, t: float, group: int) -> str | None:
    idx = next((i for i, (_, a, b) in enumerate(words) if a - 0.05 <= t <= b + 0.25), None)
    if idx is None: return None
    g0 = idx - idx % group
    return " ".join(w for w, _, _ in words[g0:g0 + group])


def build_audio(ep_dir: str, chunks: list[str], out: str) -> tuple[dict, float]:
    """Concatenate chunk narration with GAP seconds between; returns chunk start offsets and total length."""
    starts, t, inputs, parts = {}, 0.0, [], []
    for i, c in enumerate(chunks):
        mp3 = os.path.join(ep_dir, "audio", c + ".mp3")
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", mp3],
                                   capture_output=True, text=True).stdout)
        starts[c] = t; inputs += ["-i", mp3]
        parts.append(f"[{i}:a]aresample=44100,apad=pad_dur={GAP}[a{i}]"); t += dur + GAP
    f = ";".join(parts) + ";" + "".join(f"[a{i}]" for i in range(len(chunks))) + f"concat=n={len(chunks)}:v=0:a=1[o]"
    subprocess.run(["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", f, "-map", "[o]", "-c:a", "pcm_s16le", out], check=True)
    return starts, t


def render(ep_dir: str, plan_file: str = "short_plan.json", preview: float | None = None, out_name: str | None = None) -> str:
    global W, H
    plan = json.load(open(os.path.join(ep_dir, plan_file)))
    W, H = (1920, 1080) if plan.get("size") == "long" else (1080, 1920)
    chunks = plan["chunks"]; specs = plan["shots"]
    os.makedirs(os.path.join(ep_dir, "out"), exist_ok=True)
    wav = os.path.join(ep_dir, "out", "_narration.wav"); starts, total = build_audio(ep_dir, chunks, wav)
    wbc = {c: _words(json.load(open(os.path.join(ep_dir, "audio", c + ".json")))["alignment"], starts[c]) for c in chunks}
    words = [w for c in chunks for w in wbc[c]]
    total += plan.get("tail", 1.6)
    ts = cue_times(specs, wbc, starts) + [total]
    base = os.path.normpath(os.path.join(ep_dir, plan.get("assets", "assets")))
    cbg = plan.get("chapter_bg", {})
    shots = [Shot(dict(p, bg=p.get("bg", cbg.get(p["chunk"]))), base) for p in specs]
    end = min(preview or total, total)
    out = os.path.join(ep_dir, "out", out_name or (("preview_" if preview else "") + plan_file.replace("_plan.json", "") + ".mp4"))
    group = 4 if W > H else 3; cy = int(H * (0.86 if W > H else 0.8125)); cs = 58 if W > H else 74
    p = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-i", wav, "-af", "apad=pad_dur=3", "-t", f"{end:.2f}", "-c:v", "libx264", "-crf", "20", "-preset", "medium",
                          "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    i = 0
    for n in range(int(end * FPS)):
        t = n / FPS
        while i + 1 < len(shots) and ts[i + 1] <= t: i += 1
        u = (t - ts[i]) / max(0.1, ts[i + 1] - ts[i]); im = shots[i].frame(u)
        if i > 0 and t - ts[i] < 0.15: im = Image.blend(shots[i - 1].frame(1.0), im, (t - ts[i]) / 0.15)
        cap = caption(words, t, group) if shots[i].s["kind"] != "end" else None
        if cap:
            d = ImageDraw.Draw(im); text_center(d, cy, cap, fit(cap, "head", W - 160, cs), T.PAPER, 6)
        p.stdin.write(im.tobytes())
    p.stdin.close(); p.wait(); os.remove(wav)
    return out


if __name__ == "__main__":
    a = sys.argv[1:]
    print(render(a[0], a[a.index("--plan") + 1] if "--plan" in a else "short_plan.json",
                 float(a[a.index("--preview") + 1]) if "--preview" in a else None))
