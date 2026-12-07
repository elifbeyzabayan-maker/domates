"""Behind thumbnail design system (1280x720). See docs/thumbnail_design_system.md.

Identity rules baked in:
  * archive monochrome: every photo is mapped to a warm ink->paper duotone with grain; colour is reserved
  * exactly ONE red signal element per thumbnail (file label, redaction bar, fault line or underline)
  * BEHIND tab: top-left, always the same size and place (bottom-right is covered by YouTube's timer)
  * at most 4 headline words; numbers/dates set in a monospaced "file" face
  * no arrows, no circles, no fake faces: real archival people only, credited

Concepts:
  decision   one actor, one decision. Face large on the right, the decision as a dated file label + 2-4 words.
  faultline  two forces collide. Two archival images split by a torn red fault line; one number or date on the seam.

Spec (episodes/<slug>/thumbnail.json):
  {"concept": "decision", "headline": "HE CLOSED THE GOLD WINDOW", "accent": "GOLD",
   "label": "15 AUG 1971", "images": [{"path": "...", "focus": [0.5, 0.35], "zoom": 1.0}], "number": "$35"}
"""
from __future__ import annotations

import json
import os
import random

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps

W, H = 1280, 720
INK = (16, 14, 12)
PAPER = (236, 228, 210)
SIGNAL = (206, 34, 28)
SHADOW = (0, 0, 0)

FONT_CANDIDATES = {
    "head": ["/usr/share/fonts/opentype/inter/InterDisplay-Black.otf", "/usr/share/fonts/opentype/inter/Inter-Black.otf",
             "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"],
    "mono": ["/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-ExtraBold.ttf",
             "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"],
    "tab": ["/usr/share/fonts/opentype/inter/Inter-Black.otf", "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"],
}


def font(kind: str, size: int) -> ImageFont.FreeTypeFont:
    for p in FONT_CANDIDATES[kind]:
        if os.path.exists(p): return ImageFont.truetype(p, size)
    return ImageFont.load_default(size)


# ------------------------------------------------------------------ image treatment
def archive_tone(im: Image.Image, contrast: float = 1.25, seed: int = 7, target: tuple[int, int] = (W, H)) -> Image.Image:
    # Low-res sources: soften JPEG blocks before toning, and add less grain, or the upscale turns to halftone mush.
    up = max(target[0] / im.width, target[1] / im.height)
    if up > 1.3: im = im.filter(ImageFilter.GaussianBlur(min(2.2, 0.7 * up)))
    g = ImageOps.grayscale(im)
    g = ImageOps.autocontrast(g, cutoff=1)
    g = g.point(lambda v: max(0, min(255, int((v - 128) * contrast + 128))))
    tone = ImageOps.colorize(g, black=INK, white=PAPER, mid=(120, 112, 100))
    rnd = random.Random(seed)
    grain = 28 if up <= 1.3 else 14
    noise = Image.effect_noise((tone.width // 2, tone.height // 2), grain).resize(tone.size).convert("RGB")
    tone = ImageChops.overlay(tone, ImageOps.colorize(ImageOps.grayscale(noise), (90, 90, 90), (165, 165, 165)))
    _ = rnd
    return tone


def cover_crop(im: Image.Image, w: int, h: int, focus=(0.5, 0.4), zoom: float = 1.0, at=(0.5, 0.5)) -> Image.Image:
    """Scale to cover w x h, then put the image's `focus` point at frame position `at` (fractions).
    If the photo cannot reach that far, the remainder is filled with ink (archive-style margin)."""
    r = max(w / im.width, h / im.height) * zoom
    im = im.resize((max(1, int(im.width * r)), max(1, int(im.height * r))), Image.LANCZOS)
    if im.width < w or im.height < h:
        im = im.resize((max(w, im.width), max(h, im.height)), Image.LANCZOS)
    # clamp inside the photo: no empty bands; use zoom > 1 to give the placement room
    x = int(min(max(focus[0] * im.width - at[0] * w, 0), im.width - w))
    y = int(min(max(focus[1] * im.height - at[1] * h, 0), im.height - h))
    return im.crop((x, y, x + w, y + h))


def vignette(im: Image.Image, strength: float = 0.55) -> Image.Image:
    m = Image.new("L", (W, H), 0); d = ImageDraw.Draw(m)
    d.ellipse((-W * 0.25, -H * 0.35, W * 1.25, H * 1.35), fill=255)
    m = m.filter(ImageFilter.GaussianBlur(140))
    dark = Image.blend(im, Image.new("RGB", im.size, INK), strength)
    return Image.composite(im, dark, m)


def side_shade(im: Image.Image, side: str = "left", reach: float = 0.62, power: float = 1.6) -> Image.Image:
    g = Image.new("L", (W, 1))
    for x in range(W):
        t = x / W if side == "left" else 1 - x / W
        g.putpixel((x, 0), int(255 * max(0.0, 1 - t / reach) ** power * 0.92))
    return Image.composite(Image.new("RGB", im.size, INK), im, g.resize((W, H)))


def ink_floor(im: Image.Image, amount: float) -> Image.Image:
    """Pull mid/high tones toward ink: keeps the channel's dark identity on pale archive photos."""
    if amount <= 0: return im
    return ImageChops.multiply(im, Image.new("RGB", im.size, tuple(int(255 - (255 - c) * amount) for c in INK)))


# ------------------------------------------------------------------ brand elements
def brand_tab(im: Image.Image) -> None:
    d = ImageDraw.Draw(im); f = font("tab", 30)
    d.rectangle((0, 34, 168, 82), fill=PAPER)
    d.text((22, 58), "BEHIND", font=f, fill=INK, anchor="lm")
    d.rectangle((0, 34, 8, 82), fill=INK)


def file_label(d: ImageDraw.ImageDraw, xy, text: str, size: int = 44, bg=SIGNAL, fg=PAPER) -> tuple[int, int, int, int]:
    f = font("mono", size); x, y = xy
    w = int(f.getlength(text)); box = (x, y, x + w + 36, y + int(size * 1.45))
    d.rectangle(box, fill=bg); d.text((x + 18, y + size * 0.72), text, font=f, fill=fg, anchor="lm")
    return box


def fit_lines(words: list[str], f_kind: str, max_w: int, max_lines: int, start: int, min_size: int = 60):
    size = start
    while size >= min_size:
        f = font(f_kind, size); lines = [[]]
        for w_ in words:
            trial = " ".join(lines[-1] + [w_])
            if f.getlength(trial) <= max_w or not lines[-1]: lines[-1].append(w_)
            else: lines.append([w_])
        if len(lines) <= max_lines and all(f.getlength(" ".join(l)) <= max_w for l in lines): return f, lines
        size -= 6
    return font(f_kind, min_size), lines


def headline(d: ImageDraw.ImageDraw, box, text: str, accent: str = "", start: int = 128, max_lines: int = 3,
             color=PAPER, align: str = "left") -> list[tuple[int, int, int, int]]:
    x0, y0, x1, y1 = box; words = text.upper().split()
    f, lines = fit_lines(words, "head", x1 - x0, max_lines, start)
    lh = int(f.size * 0.98); total = lh * len(lines); y = y0 + (y1 - y0 - total) // 2; boxes = []
    for ln in lines:
        s = " ".join(ln); lw = f.getlength(s); x = x0 if align == "left" else int((x0 + x1 - lw) / 2)
        cx = x
        for w_ in ln:
            ww = f.getlength(w_)
            d.text((cx + 4, y + 5), w_, font=f, fill=SHADOW)
            d.text((cx, y), w_, font=f, fill=color)
            if accent and w_.strip(".,?!") == accent.upper():
                # the single red element when no label is used: hand-set marker underline
                d.rectangle((cx, y + int(f.size * 0.86), cx + ww, y + int(f.size * 0.86) + max(8, f.size // 11)), fill=SIGNAL)
            boxes.append((int(cx), y, int(cx + ww), y + lh)); cx += ww + f.getlength(" ")
        y += lh
    return boxes


# ------------------------------------------------------------------ concepts
def concept_decision(spec: dict) -> Image.Image:
    img = spec["images"][0]
    photo = archive_tone(Image.open(img["path"]).convert("RGB"), spec.get("contrast", 1.3), target=(int(W * 0.62), H))
    pw = int(W * 0.62)
    base = Image.new("RGB", (W, H), INK)
    portrait = cover_crop(photo, pw, H, tuple(img.get("focus", (0.5, 0.35))), img.get("zoom", 1.0))
    base.paste(portrait, (W - pw, 0))
    # soft seam from the dark text field into the portrait
    seam = Image.new("L", (W, 1))
    for x in range(W):
        seam.putpixel((x, 0), 255 if x < W - pw else int(255 * max(0, 1 - (x - (W - pw)) / (pw * 0.45)) ** 1.8))
    base = Image.composite(Image.new("RGB", (W, H), INK), base, seam.resize((W, H)))
    base = side_shade(base, "right", reach=0.22, power=1.4) if spec.get("shade_right", True) else base
    base = vignette(base, 0.35)
    base = ink_floor(base, spec.get("ink", 0.0))
    d = ImageDraw.Draw(base)
    if spec.get("label"): file_label(d, (64, 128), spec["label"], 40)
    headline(d, (64, 210, int(W * 0.56), 640), spec["headline"], "" if spec.get("label") else spec.get("accent", ""),
             start=spec.get("size", 116), max_lines=3)
    brand_tab(base)
    return base


def torn_path(x_top: int, x_bot: int, seed: int = 3, jag: int = 18) -> list[tuple[int, int]]:
    rnd = random.Random(seed); pts = []
    for i in range(0, H + 1, 24):
        t = i / H; x = x_top + (x_bot - x_top) * t + rnd.randint(-jag, jag); pts.append((int(x), i))
    return pts


def concept_faultline(spec: dict) -> Image.Image:
    a, b = spec["images"][:2]
    x_top, x_bot = spec.get("seam", (int(W * 0.58), int(W * 0.44)))
    mid = (x_top + x_bot) / 2 / W
    # each subject sits in the middle of ITS side of the seam, never both at frame centre
    L = cover_crop(archive_tone(Image.open(a["path"]).convert("RGB"), 1.3, target=(W, H)), W, H,
                   tuple(a.get("focus", (0.5, 0.4))), a.get("zoom", 1.0), tuple(a.get("at", (mid / 2, 0.45))))
    R = cover_crop(archive_tone(Image.open(b["path"]).convert("RGB"), 1.3, seed=11), W, H,
                   tuple(b.get("focus", (0.5, 0.4))), b.get("zoom", 1.0), tuple(b.get("at", ((1 + mid) / 2, 0.45))))
    pts = torn_path(x_top, x_bot, spec.get("seed", 3))
    mask = Image.new("L", (W, H), 0); ImageDraw.Draw(mask).polygon(pts + [(W, H), (W, 0)], fill=255)
    base = Image.composite(R, L, mask)
    base = ink_floor(vignette(base, 0.5), spec.get("ink", 0.38))
    d = ImageDraw.Draw(base)
    d.line(pts, fill=SIGNAL, width=12, joint="curve")
    # number/date on the seam
    if spec.get("number"):
        f = font("mono", spec.get("number_size", 132)); t = spec["number"]; tw = f.getlength(t)
        cx = (x_top + x_bot) // 2; y = int(H * spec.get("number_y", 0.70))
        d.rectangle((cx - tw / 2 - 26, y - f.size * 0.62, cx + tw / 2 + 26, y + f.size * 0.62), fill=INK)
        d.text((cx, y), t, font=f, fill=PAPER, anchor="mm")
    if spec.get("headline"):
        f, lines = fit_lines(spec["headline"].upper().split(), "head", 640, 2, spec.get("size", 84))
        y = 118
        for ln in lines:
            t = " ".join(ln); tw = f.getlength(t)
            d.rectangle((44, y, 44 + tw + 40, y + int(f.size * 1.08)), fill=INK)
            d.text((64, y + int(f.size * 0.54)), t, font=f, fill=PAPER, anchor="lm"); y += int(f.size * 1.08)
    brand_tab(base)
    return base


def concept_number(spec: dict) -> Image.Image:
    """One dominant figure (a price, a date, a count) struck through in red: the thing that stopped being true.
    A narrow archival portrait strip on the right names the person responsible."""
    base = Image.new("RGB", (W, H), INK)
    if spec.get("images"):
        img = spec["images"][0]; sw = int(W * spec.get("strip", 0.34))
        strip = cover_crop(archive_tone(Image.open(img["path"]).convert("RGB"), 1.3, target=(sw, H)), sw, H,
                           tuple(img.get("focus", (0.5, 0.35))), img.get("zoom", 1.0))
        base.paste(strip, (W - sw, 0)); base = side_shade(base, "left", reach=1 - spec.get("strip", 0.34) + 0.08, power=1.2)
    d = ImageDraw.Draw(base)
    num = spec["number"]; f = font("mono", spec.get("number_size", 250))
    while f.getlength(num) > W * 0.6 and f.size > 120: f = font("mono", f.size - 10)
    x0, yc = 70, int(H * 0.47); tw = f.getlength(num)
    # without a strike line (a figure that still holds) the number itself carries the single red signal
    d.text((x0, yc), num, font=f, fill=PAPER if spec.get("strike", True) else SIGNAL, anchor="lm")
    if spec.get("strike", True):  # the single red element
        d.line((x0 - 16, yc + 12, x0 + tw + 16, yc - 28), fill=SIGNAL, width=max(14, f.size // 12))
    if spec.get("headline"):
        hf, lines = fit_lines(spec["headline"].upper().split(), "head", int(W * 0.58), 2, spec.get("size", 72))
        y = int(H * 0.72)
        for ln in lines:
            d.text((x0 + 3, y + 4), " ".join(ln), font=hf, fill=SHADOW); d.text((x0, y), " ".join(ln), font=hf, fill=PAPER)
            y += int(hf.size * 1.0)
    if spec.get("label"):
        lf = font("mono", 34); d.text((x0, int(H * 0.2)), spec["label"], font=lf, fill=(170, 160, 140), anchor="lm")
    brand_tab(base)
    return base


CONCEPTS = {"decision": concept_decision, "faultline": concept_faultline, "number": concept_number}


def render(spec: dict, out_path: str) -> str:
    im = CONCEPTS[spec["concept"]](spec)
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    im.save(out_path, quality=92)
    return out_path


def render_file(spec_path: str, out_path: str) -> str:
    spec = json.load(open(spec_path)); base = os.path.dirname(spec_path)
    for i in spec["images"]:
        if not os.path.isabs(i["path"]): i["path"] = os.path.join(base, i["path"])
    return render(spec, out_path)
