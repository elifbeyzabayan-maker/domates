"""Thumbnail 1280x720: Kremlin, red falling oil line, short question."""
import os, sys
sys.path.insert(0, os.path.dirname(__file__)); import render as R
from PIL import Image, ImageDraw
W, H = 1280, 720
im = R.cover('kremlin').resize((int(R.W * 1.12 * W / R.W), int(R.H * 1.12 * H / R.H)))
im = im.crop((60, 30, 60 + W, 30 + H))
im = Image.blend(im, Image.new('RGB', (W, H), (0, 0, 0)), 0.45)
d = ImageDraw.Draw(im)
pts = [(40, 150), (330, 190), (520, 170), (760, 420), (1000, 560), (1240, 650)]
d.line(pts, fill=(0, 0, 0), width=40, joint='curve'); d.line(pts, fill=R.RED, width=26, joint='curve')
d.polygon([(1250, 690), (1180, 610), (1270, 600)], fill=R.RED)
d.text((50, 300), 'DID OIL', font=R.font(150), fill=R.WHITE, stroke_width=8, stroke_fill=(0, 0, 0))
d.text((50, 460), 'KILL THE USSR?', font=R.font(120), fill=R.GOLD, stroke_width=8, stroke_fill=(0, 0, 0))
d.rounded_rectangle((50, 50, 330, 120), radius=12, fill=R.RED)
d.text((190, 85), '$27 → $10', font=R.font(48), fill=R.WHITE, anchor='mm')
out = os.path.join(R.OUT, 'thumbnail.jpg'); im.save(out, quality=92); print(out)
