"""Subtle subscribe identifier, overlaid on a finished render (the renderer itself is untouched).

Look: the same BEHIND paper tab used on thumbnails + a thin red subscribe chip, bottom-left,
slides/fades in for ~4.5 s while the narrator speaks the CTA line. No sound effect, no bell, no hand cursor.
"""
from __future__ import annotations

import importlib.util
import os
import re
import subprocess
import tempfile

from PIL import Image, ImageDraw

from . import thumbnail as T


def chip_png(path: str, channel_word: str = "BEHIND", scale: float = 1.0) -> str:
    w, h = int(520 * scale), int(64 * scale)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    ft = T.font("tab", int(30 * scale)); fs = T.font("mono", int(24 * scale))
    tw = int(ft.getlength(channel_word)) + int(44 * scale)
    d.rectangle((0, 0, tw, h), fill=T.PAPER + (255,)); d.rectangle((0, 0, int(8 * scale), h), fill=T.INK + (255,))
    d.text((int(22 * scale), h // 2), channel_word, font=ft, fill=T.INK + (255,), anchor="lm")
    label = "SUBSCRIBE"
    lw = int(fs.getlength(label)) + int(36 * scale)
    d.rectangle((tw, 0, tw + lw, h), fill=T.SIGNAL + (255,))
    d.text((tw + int(18 * scale), h // 2), label, font=fs, fill=T.PAPER + (255,), anchor="lm")
    im = im.crop((0, 0, tw + lw, h)); im.save(path); return path


def cta_time(project_dir: str, cta_text: str) -> float | None:
    """Absolute time of the CTA in a legacy-rendered episode, using that episode's own render.py timeline."""
    spec = importlib.util.spec_from_file_location("ep_render", os.path.join(project_dir, "tools", "render.py"))
    cwd = os.getcwd()
    try:
        os.chdir(project_dir); R = importlib.util.module_from_spec(spec); spec.loader.exec_module(R)  # type: ignore
        segs, _, _ = R.build_timeline()
    finally:
        os.chdir(cwd)
    key = [re.sub(r"[^a-z0-9]", "", w.lower()) for w in cta_text.split()[:4]]
    for s in segs:
        ws = s.get("words") or []
        norm = [re.sub(r"[^a-z0-9]", "", w.lower()) for w, _, _ in ws]
        for i in range(len(norm) - len(key) + 1):
            if norm[i:i + len(key)] == key: return ws[i][1]
    return None


def overlay(video_in: str, video_out: str, at: float, dur: float = 4.5, channel_word: str = "BEHIND") -> str:
    tmp = tempfile.mkdtemp(prefix="behind_brand_"); png = chip_png(os.path.join(tmp, "chip.png"), channel_word)
    x, y = 56, "H-h-150"   # above burned-in captions, clear of the bottom-right timestamp
    f = (f"[1:v]format=rgba,fade=t=in:st={at:.2f}:d=0.4:alpha=1,fade=t=out:st={at + dur - 0.5:.2f}:d=0.5:alpha=1[c];"
         f"[0:v][c]overlay=x='if(lt(t,{at + 0.4:.2f}),{x}-40+100*(t-{at:.2f}),{x})':y={y}:enable='between(t,{at:.2f},{at + dur:.2f})'[v]")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", video_in, "-loop", "1", "-i", png, "-filter_complex", f,
                    "-map", "[v]", "-map", "0:a?", "-c:v", "libx264", "-crf", "19", "-preset", "medium", "-c:a", "copy",
                    "-shortest", video_out], check=True)
    return video_out
