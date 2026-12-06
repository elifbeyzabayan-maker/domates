"""Render "Did Saudi Arabia Accidentally Kill the Soviet Union?" (1920x1080, 30 fps).

Inputs:  build/audio/<chunk>.mp3 + .json (ElevenLabs narration with character timings)
         build/assets/*.jpg|png + credits.json (Wikimedia Commons images)
Output:  build/video_noaudio.mp4, build/narration.wav, out/did_oil_kill_the_ussr.mp4,
         build/timeline.json (chapter start times for the YouTube description)
Run from the project folder:  python3 tools/render.py [--preview SECONDS]
"""
import json, math, os, re, subprocess, sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS = 1920, 1080, 30
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
B = os.path.join(ROOT, 'build'); A = os.path.join(B, 'assets'); OUT = os.path.join(ROOT, 'out')
os.makedirs(OUT, exist_ok=True)
FD = '/usr/share/fonts/opentype/inter/'
def font(size, w='Black'): return ImageFont.truetype(FD + f'InterDisplay-{w}.otf', size)

RED = (220, 40, 40); GOLD = (240, 190, 60); WHITE = (245, 245, 240); GREY = (170, 170, 165); BG = (12, 12, 14)
CARD = 2.6     # chapter card seconds
TAIL = 0.6     # pause after each narration chunk

# ---------------------------------------------------------------- audio timing
def load_words(cid):
    d = json.load(open(f'{B}/audio/{cid}.json'))
    al = d['alignment']; chars = al['characters']; st = al['character_start_times_seconds']; en = al['character_end_times_seconds']
    text = ''.join(chars); words = []
    for m in re.finditer(r'\S+', text):
        words.append((m.group(), st[m.start()], en[m.end() - 1], m.start()))
    return text, words, st

def dur(path):
    return float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', path]))

# ---------------------------------------------------------------- image helpers
_img_cache = {}
def cover(name, scale=1.12):
    key = (name, scale)
    if key not in _img_cache:
        f = [x for x in os.listdir(A) if x.rsplit('.', 1)[0] == name][0]
        im = Image.open(os.path.join(A, f)).convert('RGB')
        tw, th = int(W * scale), int(H * scale)
        r = max(tw / im.width, th / im.height)
        im = im.resize((max(tw, int(im.width * r)), max(th, int(im.height * r))), Image.LANCZOS)
        _img_cache[key] = im
    return _img_cache[key]

def kenburns(name, p, direction=1, darken=0.55, focus=0.5):
    im = cover(name)
    ex, ey = im.width - W, im.height - H
    x = int(ex * (focus + direction * (p - 0.5) * 0.8 * min(focus, 1 - focus) * 2)) if ex > 0 else 0
    x = max(0, min(ex, x)); y = int(ey * (0.5 + 0.3 * (p - 0.5)))
    fr = im.crop((x, y, x + W, y + H))
    if darken: fr = Image.blend(fr, Image.new('RGB', (W, H), (0, 0, 0)), darken)
    return fr

_grad = None
def bottom_gradient():
    global _grad
    if _grad is None:
        g = Image.new('L', (1, H))
        for yy in range(H): g.putpixel((0, yy), int(255 * max(0, (yy - H * 0.55) / (H * 0.45)) ** 1.4 * 0.85))
        _grad = Image.composite(Image.new('RGB', (W, H), (0, 0, 0)), Image.new('RGB', (W, H), (0, 0, 0)), g.resize((W, H)))
        _grad = (Image.new('RGB', (W, H), (0, 0, 0)), g.resize((W, H)))
    return _grad

def text_center(d, xy, txt, f, fill=WHITE, anchor='mm', stroke=0, sfill=(0, 0, 0)):
    d.text(xy, txt, font=f, fill=fill, anchor=anchor, stroke_width=stroke, stroke_fill=sfill)

def wrap(txt, f, maxw):
    words = txt.split(); lines = []; cur = ''
    for w_ in words:
        t = (cur + ' ' + w_).strip()
        if f.getlength(t) <= maxw: cur = t
        else: lines.append(cur); cur = w_
    if cur: lines.append(cur)
    return lines

def ease(p): return 1 - (1 - min(max(p, 0), 1)) ** 3

# ---------------------------------------------------------------- shot types
# each shot: dict(kind=..., **params); render(shot, p, t) -> PIL RGB image
def shot_image(s, p, t):
    fr = kenburns(s['img'], p, s.get('dir', 1), s.get('dark', 0.45), s.get('focus', 0.5))
    d = ImageDraw.Draw(fr)
    if s.get('headline'):
        a = ease(t / 0.6)
        f = font(s.get('size', 96))
        lines = wrap(s['headline'], f, W - 300)
        y0 = s.get('y', H // 2) - (len(lines) - 1) * f.size * 0.6
        for i, ln in enumerate(lines):
            col = tuple(int(c * a) for c in s.get('color', WHITE))
            text_center(d, (W // 2, int(y0 + i * f.size * 1.15)), ln, f, fill=col, stroke=3)
    if s.get('lower'):
        a = ease((t - 0.3) / 0.5)
        x = int(-700 + 800 * a)
        d.rectangle((x, 760, x + 18, 870), fill=RED)
        d.text((x + 45, 772), s['lower'][0], font=font(52, 'Bold'), fill=WHITE)
        if len(s['lower']) > 1: d.text((x + 45, 836), s['lower'][1], font=font(34, 'Medium'), fill=GREY)
    if s.get('credit'):
        d.text((W - 30, 30), s['credit'], font=font(20, 'Medium'), fill=(200, 200, 200), anchor='ra')
    return fr

def shot_card(s, p, t):
    fr = Image.new('RGB', (W, H), BG); d = ImageDraw.Draw(fr)
    # subtle grain lines
    for yy in range(0, H, 6): d.line((0, yy, W, yy), fill=(16, 16, 19))
    a = ease(t / 0.5)
    if s.get('kicker'):
        text_center(d, (W // 2, H // 2 - 150), s['kicker'], font(44, 'Bold'), fill=tuple(int(c * a) for c in RED))
    f = font(s.get('size', 120))
    lines = wrap(s['text'], f, W - 260)
    y0 = H // 2 - (len(lines) - 1) * f.size * 0.58 + s.get('dy', 0)
    for i, ln in enumerate(lines):
        text_center(d, (W // 2, int(y0 + i * f.size * 1.15)), ln, f, fill=tuple(int(c * a) for c in s.get('color', WHITE)))
    if s.get('sub'):
        text_center(d, (W // 2, H // 2 + 170 + s.get('dy', 0)), s['sub'], font(40, 'Medium'), fill=tuple(int(c * a) for c in GREY))
    if s.get('source'):
        d.text((60, H - 70), 'Source: ' + s['source'], font=font(26, 'Medium'), fill=(130, 130, 125))
    return fr

def shot_chapter(s, p, t):
    fr = Image.new('RGB', (W, H), BG); d = ImageDraw.Draw(fr)
    a = ease(t / 0.7)
    text_center(d, (W // 2, H // 2 - 130), 'CHAPTER ' + s['num'], font(46, 'Bold'), fill=tuple(int(c * a) for c in RED))
    text_center(d, (W // 2, H // 2 + 20), s['title'], font(110), fill=tuple(int(c * a) for c in WHITE))
    lw = int(600 * a); d.rectangle((W // 2 - lw // 2, H // 2 + 110, W // 2 + lw // 2, H // 2 + 118), fill=RED)
    return fr

def shot_bignum(s, p, t):
    fr = kenburns(s['img'], p, 1, 0.72) if s.get('img') else Image.new('RGB', (W, H), BG)
    d = ImageDraw.Draw(fr); a = ease(t / 1.2)
    v = s['value'] * a
    txt = s['fmt'].format(v)
    text_center(d, (W // 2, H // 2 - 40), txt, font(s.get('size', 230)), fill=s.get('color', GOLD))
    for i, ln in enumerate(wrap(s['label'], font(54, 'Bold'), W - 400)):
        text_center(d, (W // 2, H // 2 + 130 + i * 66), ln, font(54, 'Bold'), fill=WHITE)
    if s.get('source'):
        d.text((60, H - 70), 'Source: ' + s['source'], font=font(26, 'Medium'), fill=(150, 150, 145))
    return fr

def shot_split(s, p, t):
    fr = Image.new('RGB', (W, H), BG); d = ImageDraw.Draw(fr)
    a1 = ease(t / 0.5); a2 = ease((t - s.get('delay', 1.2)) / 0.5)
    d.rectangle((W // 2 - 2, 180, W // 2 + 2, H - 180), fill=(60, 60, 60))
    for (x, head, body, col, a) in [(W // 4, s['l'][0], s['l'][1], s.get('lc', GOLD), a1), (3 * W // 4, s['r'][0], s['r'][1], s.get('rc', RED), a2)]:
        if a <= 0: continue
        text_center(d, (x, 330), head, font(80), fill=tuple(int(c * a) for c in col))
        for i, ln in enumerate(wrap(body, font(48, 'SemiBold'), W // 2 - 160)):
            text_center(d, (x, 470 + i * 64), ln, font(48, 'SemiBold'), fill=tuple(int(c * a) for c in WHITE))
    if s.get('source'):
        d.text((60, H - 70), 'Source: ' + s['source'], font=font(26, 'Medium'), fill=(130, 130, 125))
    return fr

def shot_pricechart(s, p, t):
    fr = Image.new('RGB', (W, H), BG); d = ImageDraw.Draw(fr)
    x0, x1, y0, y1 = 260, W - 260, 230, H - 230
    def Y(v): return y1 - (v / 35) * (y1 - y0)
    for v in (0, 10, 20, 30):
        d.line((x0, Y(v), x1, Y(v)), fill=(40, 40, 44), width=2)
        d.text((x0 - 30, Y(v)), f'${v}', font=font(32, 'Medium'), fill=GREY, anchor='rm')
    a = ease(t / 2.2)
    pts = [(x0 + 120, Y(27)), (x1 - 120, Y(9.5))]
    xe = pts[0][0] + (pts[1][0] - pts[0][0]) * a; ye = pts[0][1] + (pts[1][1] - pts[0][1]) * a
    d.line((pts[0][0], pts[0][1], xe, ye), fill=RED, width=14)
    d.ellipse((pts[0][0] - 16, pts[0][1] - 16, pts[0][0] + 16, pts[0][1] + 16), fill=WHITE)
    d.text((pts[0][0] + 30, pts[0][1] - 30), '1985  ≈ $27', font=font(54), fill=WHITE, anchor='ls')
    if a > 0.98:
        d.ellipse((pts[1][0] - 16, pts[1][1] - 16, pts[1][0] + 16, pts[1][1] + 16), fill=RED)
        d.text((pts[1][0], pts[1][1] + 70), '1986 low  < $10', font=font(54), fill=RED, anchor='ms')
    text_center(d, (W // 2, 120), s.get('title', 'PRICE OF A BARREL OF OIL'), font(56, 'Bold'), fill=WHITE)
    d.text((60, H - 70), 'Approximate annual levels. Sources: CIA (1986); Gately, Brookings (1986)', font=font(26, 'Medium'), fill=(130, 130, 125))
    if s.get('stamp'):
        text_center(d, (W // 2, H - 150), s['stamp'], font(64), fill=GOLD)
    return fr

def shot_bars(s, p, t):
    fr = Image.new('RGB', (W, H), BG); d = ImageDraw.Draw(fr)
    text_center(d, (W // 2, 130), s['title'], font(56, 'Bold'), fill=WHITE)
    vals = s['bars']; mx = max(v for _, v, _ in vals); base = H - 220; top = 300
    n = len(vals); bw = 320; gap = (W - n * bw) // (n + 1)
    for i, (lab, v, col) in enumerate(vals):
        a = ease((t - i * 0.9) / 1.0)
        h = (base - top) * v / mx * a; x = gap + i * (bw + gap)
        d.rectangle((x, base - h, x + bw, base), fill=col)
        d.text((x + bw // 2, base + 50), lab, font=font(46, 'Bold'), fill=GREY, anchor='mm')
        if a > 0.05: d.text((x + bw // 2, base - h - 50), s['fmt'].format(v * a), font=font(70), fill=WHITE, anchor='mm')
    if s.get('source'): d.text((60, H - 70), 'Source: ' + s['source'], font=font(26, 'Medium'), fill=(130, 130, 125))
    return fr

def shot_timeline(s, p, t):
    fr = Image.new('RGB', (W, H), BG); d = ImageDraw.Draw(fr)
    a = ease(t / 1.5); y = H // 2
    d.line((200, y, 200 + (W - 400) * a, y), fill=(90, 90, 90), width=8)
    for i, (x_frac, yr, lab, col) in enumerate(s['points']):
        if a >= x_frac - 0.001:
            x = 200 + (W - 400) * x_frac
            d.ellipse((x - 22, y - 22, x + 22, y + 22), fill=col)
            d.text((x, y - 70), yr, font=font(72), fill=col, anchor='ms')
            for j, ln in enumerate(wrap(lab, font(40, 'SemiBold'), 520)):
                d.text((x, y + 90 + j * 50), ln, font=font(40, 'SemiBold'), fill=WHITE, anchor='ms')
    return fr

def shot_endcard(s, p, t):
    fr = kenburns('kremlin', p, 1, 0.8); d = ImageDraw.Draw(fr); a = ease(t / 0.8)
    text_center(d, (W // 2, 260), 'BEHIND THE EVENT', font(90), fill=tuple(int(c * a) for c in WHITE))
    text_center(d, (W // 2, 340), 'Every event has a story behind it.', font(44, 'Medium'), fill=tuple(int(c * a) for c in GREY))
    d.rounded_rectangle((W // 2 - 520, 470, W // 2 + 520, 760), radius=24, outline=GOLD, width=5)
    text_center(d, (W // 2, 540), 'NEXT', font(40, 'Bold'), fill=GOLD)
    text_center(d, (W // 2, 625), '1973: The Weapon Was Already Loaded', font(58), fill=WHITE)
    text_center(d, (W // 2, 700), 'How oil became a weapon', font(38, 'Medium'), fill=GREY)
    d.rounded_rectangle((W // 2 - 220, 840, W // 2 + 220, 940), radius=50, fill=RED)
    text_center(d, (W // 2, 890), 'SUBSCRIBE', font(52), fill=WHITE)
    return fr

KINDS = dict(image=shot_image, card=shot_card, chapter=shot_chapter, bignum=shot_bignum, split=shot_split,
             pricechart=shot_pricechart, bars=shot_bars, timeline=shot_timeline, endcard=shot_endcard)

# ---------------------------------------------------------------- the edit
CR = json.load(open(f'{A}/credits.json')) if os.path.exists(f'{A}/credits.json') else {}
def cr(k):
    c = CR.get(k, {}); lic = c.get('license', '')
    art = (c.get('artist') or '').split('\n')[0][:40]
    return f'{art} · {lic}' if lic and lic != 'Public domain' else ('Public domain' + (f' · {art}' if art else ''))

PLAN = [
 ('hook', None, [
   ('In September', dict(kind='pricechart', title='13 SEPTEMBER 1985', stamp='')),
   ('Six years later', dict(kind='image', img='kremlin', headline='1991: THE SOVIET UNION IS GONE', size=92, credit=cr('kremlin'))),
   ('Some historians', dict(kind='split', l=('TRIGGER?', 'One decision about oil set off the collapse'), r=('MYTH?', 'The empire fell for other reasons'), delay=1.6)),
   ('So, did a barrel', dict(kind='card', text='DID OIL KILL THE SOVIET UNION?', size=130, color=WHITE)),
 ]),
 ('ch1', ('01', 'THE GIFT OF 1973'), [
   ('To understand', dict(kind='image', img='tanker', headline='1973: THE ARAB OIL EMBARGO', credit=cr('tanker'))),
   ('For the Soviet Union, it was', dict(kind='card', text='JACKPOT', size=230, color=GOLD, sub='for Moscow')),
   ('The USSR sat', dict(kind='image', img='pumpjack', headline='ONE OF THE WORLD\'S BIGGEST OIL PRODUCERS', size=80, credit=cr('pumpjack'))),
   ('By the early', dict(kind='card', kicker='EARLY 1980s', text='OIL = MORE THAN HALF', sub="of Moscow's hard-currency export earnings", source='CIA (1984)')),
   ('In 1982 alone', dict(kind='bignum', value=14.9, fmt='${:.1f}B', label='Soviet oil sales to hard-currency buyers, 1982 (record)', source='CIA estimate')),
   ('And here', dict(kind='split', l=('RUBLE', 'Worthless outside the Soviet bloc'), r=('DOLLAR', 'Earned by selling oil'), lc=GREY, rc=GOLD, delay=1.0)),
   ('What did it buy', dict(kind='image', img='grainship', headline='MACHINERY · TECHNOLOGY · FOOD', size=86, credit=cr('grainship'))),
   ('By 1980, imports', dict(kind='bignum', img='wheat', value=15, fmt='{:.0f}%', label='of all grain used in the USSR came from Western imports (1980)', source='CIA')),
   ('For more than', dict(kind='image', img='kremlin', headline='OIL MONEY COVERED THE CRACKS', credit=cr('kremlin'), dir=-1)),
   ('But it only', dict(kind='card', text='…as long as the price stayed high', size=100, color=GOLD)),
 ]),
 ('ch2', ('02', 'THE DECISION IN RIYADH'), [
   ('Now go to', dict(kind='card', kicker='RIYADH', text='SAUDI ARABIA', size=170, color=GOLD)),
   ('In the early', dict(kind='image', img='opec', headline="OPEC'S GUARDIAN", sub='', credit=cr('opec'))),
   ('Other members', dict(kind='split', l=('OTHERS', 'Pumped more than their quotas'), r=('SAUDIS', 'Cut their own output to hold the price'), lc=GREY, rc=GOLD, delay=1.4)),
   ('By the mid', dict(kind='card', kicker='CIA ASSESSMENT · 1986', text='Riyadh wanted its market share back', size=96, source='CIA, "The Oil Market Outlook in 1986"')),
   ('So in 1985', dict(kind='image', img='yamani', lower=('Ahmed Zaki Yamani', 'Saudi oil minister, 1962–1986'), credit=cr('yamani'), dark=0.3, focus=0.5)),
   ('According to', dict(kind='card', kicker='THE TURNING POINT (ACCORDING TO YEGOR GAIDAR)', text='13 · 09 · 1985', size=200, color=GOLD)),
   ('Through new', dict(kind='bars', title='SAUDI OIL OUTPUT', bars=[('Before', 1, GREY), ('Months later', 2.1, GOLD)], fmt='×{:.1f}', source='Gately, Brookings (1986); CIA (1986) — output "more than doubled"')),
   ('The flood', dict(kind='image', img='tanker', headline='THE FLOOD WAS COMING', credit=cr('tanker'), dir=-1, dark=0.6)),
 ]),
 ('ch3', ('03', 'THE CRASH'), [
   ('In 1985, a barrel', dict(kind='pricechart', title='PRICE OF A BARREL OF OIL')),
   ('For the Soviet Union, the timing', dict(kind='image', img='reagan_gorbachev', lower=('Mikhail Gorbachev', 'Soviet leader from March 1985'), credit=cr('reagan_gorbachev'), focus=0.75, dark=0.35)),
   ('At the same time', dict(kind='image', img='pumpjack', headline='OLDER FIELDS · RISING COSTS', credit=cr('pumpjack'), dir=-1)),
   ('In 1986, CIA', dict(kind='bignum', value=6, fmt='$4–{:.0f}B', label='possible hard-currency loss, as estimated by CIA analysts in 1986', source='CIA (1986)')),
   ('Gaidar put it', dict(kind='image', img='gaidar', lower=('Yegor Gaidar', 'Economist · estimated ≈ $20B lost per year'), credit=cr('gaidar'), dark=0.35)),
   ('Fewer dollars', dict(kind='image', img='shelves', headline='LESS GRAIN · FEWER MACHINES · EMPTY SHELVES', size=78, credit=cr('shelves'))),
   ('And Gorbachev faced', dict(kind='split', l=('CUT IMPORTS', 'and anger the public'), r=('BORROW', 'and buy time'), lc=GREY, rc=GOLD, delay=1.2)),
 ]),
 ('ch4', ('04', 'BORROWED TIME'), [
   ('He borrowed', dict(kind='card', text='HE BORROWED.', size=200, color=GOLD)),
   ('At the end', dict(kind='bars', title='SOVIET HARD-CURRENCY DEBT', bars=[('1984', 25.6, GREY), ('1991', 80, RED)], fmt='${:.0f}B', source='Britannica (approximate)')),
   ('For a while', dict(kind='image', img='kremlin', headline='WESTERN BANKS KEPT LENDING', credit=cr('kremlin'))),
   ('Then, in 1989', dict(kind='bignum', value=10, fmt='≈ ${:.0f}B', label='new net borrowing in 1989 alone', source='US DTIC study (estimate)')),
   ('Gaidar argued', dict(kind='image', img='gaidar', headline='BREAD AT HOME OR TANKS ABROAD?', size=72, y=900, credit=cr('gaidar'), dark=0.5)),
   ('In 1989, when', dict(kind='image', img='berlin', headline='9 NOVEMBER 1989', color=GOLD, credit=cr('berlin'))),
   ('Within two years', dict(kind='image', img='shelves', headline='DECEMBER 1991', color=RED, size=120, credit=cr('shelves'), dir=-1)),
 ]),
 ('ch5', ('05', 'WAS IT REAGAN?'), [
   ('This is where', dict(kind='image', img='reagan_gorbachev', headline='THE REAGAN THEORY', credit=cr('reagan_gorbachev'), dark=0.5)),
   ('That claim', dict(kind='card', kicker='PETER SCHWEIZER · "VICTORY" (1994)', text='A secret plan to bankrupt Moscow?', size=96)),
   ("It's true", dict(kind='card', kicker='WILLIAM CASEY · CIA DIRECTOR 1981–1987', text='Close ties with Saudi Arabia', size=100)),
   ('But when fact', dict(kind='split', l=('THE CLAIM', 'Reagan got the Saudis to flood the market'), r=('THE EVIDENCE', 'Saudi Arabia acted for its own reasons. No document proves a secret deal.'), lc=GREY, rc=GOLD, delay=2.0, source='PolitiFact (2014)')),
   ('So, if this', dict(kind='card', text='A WEAPON NOBODY AIMED?', size=130, color=GOLD)),
 ]),
 ('ch6', ('06', 'THE VERDICT'), [
   ('So, did oil', dict(kind='card', text='DID OIL KILL THE SOVIET UNION?', size=120)),
   ("Gaidar's answer", dict(kind='split', l=('GAIDAR', 'Yes: it took money the system could not live without'), r=('', ''), lc=GOLD, delay=99)),
   ('The historian', dict(kind='split', l=('GAIDAR', 'Yes: it took money the system could not live without'), r=('KOTKIN', 'No: leaders’ own choices brought it down'), lc=GOLD, rc=RED, delay=0.0)),
   ('The evidence supports', dict(kind='card', kicker='OUR VERDICT', text='Oil took away the safety net', size=120, color=GOLD)),
   ('And there', dict(kind='timeline', points=[(0.15, '1973', 'Oil boom: rich enough to avoid reform', GOLD), (0.55, '1986', 'Oil crash: too poor to survive without it', RED), (0.9, '1991', 'The end', WHITE)])),
 ]),
 ('outro', None, [
   ('Empires that', dict(kind='image', img='pumpjack', headline='EMPIRES THAT LIVE ON OIL DIE BY ITS PRICE', size=86, credit=cr('pumpjack'), dark=0.6)),
   ('If you want', dict(kind='endcard')),
 ]),
]

def norm(s): return re.sub(r'[^a-z0-9]', '', s.lower())

def build_timeline():
    segs = []; t = 0.0; chapters = []
    for cid, chap, shots in PLAN:
        if chap:
            segs.append(dict(t0=t, t1=t + CARD, shot=dict(kind='chapter', num=chap[0], title=chap[1]), audio=None))
            chapters.append((t, chap[1])); t += CARD
        elif cid == 'hook': chapters.append((0.0, 'Intro'))
        else: chapters.append((t, 'Outro'))
        text, words, st = load_words(cid)
        n = norm(text); idx_map = [i for i, ch in enumerate(text) if re.match(r'[a-z0-9]', ch.lower())]
        d_ = dur(f'{B}/audio/{cid}.mp3'); starts = []
        for phrase, sh in shots:
            k = n.find(norm(phrase))
            if k < 0: raise SystemExit(f'phrase not found in {cid}: {phrase}')
            starts.append(max(0.0, st[idx_map[k]] - 0.15))
        starts[0] = 0.0
        for i, (phrase, sh) in enumerate(shots):
            a0 = starts[i]; a1 = starts[i + 1] if i + 1 < len(shots) else d_ + TAIL
            segs.append(dict(t0=t + a0, t1=t + a1, shot=sh))
        segs.append(dict(audio=cid, at=t, words=[(w, t + s0, t + e0) for w, s0, e0, _ in words]))
        t += d_ + TAIL
    return segs, chapters, t

def caption_groups(segs):
    groups = []
    for s in segs:
        if 'words' not in s: continue
        cur = []
        for w, s0, e0 in s['words']:
            cur.append((w, s0, e0))
            if len(cur) >= 4 or re.search(r'[.,?!:;]$', w):
                groups.append((' '.join(x[0] for x in cur), cur[0][1], cur[-1][2])); cur = []
        if cur: groups.append((' '.join(x[0] for x in cur), cur[0][1], cur[-1][2]))
    # extend each group until the next one starts (max +0.4 s)
    out = []
    for i, (txt, a, b) in enumerate(groups):
        nb = groups[i + 1][1] if i + 1 < len(groups) else b + 0.4
        out.append((txt, a, min(nb, b + 0.4)))
    return out

_cap_cache = {}
def caption_img(txt):
    if txt not in _cap_cache:
        f = font(54, 'ExtraBold'); tw = int(f.getlength(txt)) + 60
        im = Image.new('RGBA', (tw, 100), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        d.text((tw // 2, 50), txt, font=f, fill=(255, 255, 255, 255), anchor='mm', stroke_width=6, stroke_fill=(0, 0, 0, 255))
        _cap_cache[txt] = im
    return _cap_cache[txt]

def main():
    preview = float(sys.argv[sys.argv.index('--preview') + 1]) if '--preview' in sys.argv else None
    segs, chapters, total = build_timeline()
    visual = [s for s in segs if 'shot' in s]; audio = [s for s in segs if 'audio' in s and s['audio']]
    caps = caption_groups(segs)
    json.dump(dict(total=total, chapters=chapters), open(f'{B}/timeline.json', 'w'), indent=1)
    # narration track
    inputs = []; filt = []
    for i, a in enumerate(audio):
        inputs += ['-i', f'{B}/audio/{a["audio"]}.mp3']
        filt.append(f'[{i}:a]adelay={int(a["at"] * 1000)}|{int(a["at"] * 1000)},aresample=44100[a{i}]')
    filt.append(''.join(f'[a{i}]' for i in range(len(audio))) + f'amix=inputs={len(audio)}:normalize=0,apad=whole_dur={total:.2f}[n]')
    subprocess.run(['ffmpeg', '-y', '-v', 'error', *inputs, '-filter_complex', ';'.join(filt), '-map', '[n]', '-t', f'{total:.2f}', f'{B}/narration.wav'], check=True)
    # ambient bed: low drone, very quiet
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'lavfi', '-i', f'sine=frequency=55:duration={total:.2f}', '-f', 'lavfi', '-i', f'sine=frequency=82.4:duration={total:.2f}',
                    '-f', 'lavfi', '-i', f'anoisesrc=color=brown:duration={total:.2f}:amplitude=0.3',
                    '-filter_complex', '[0]volume=0.5[x];[1]volume=0.3,tremolo=f=0.1:d=0.6[y];[2]lowpass=f=300,volume=0.25[z];[x][y][z]amix=inputs=3,volume=0.10,afade=t=in:d=3,afade=t=out:st=' + f'{total - 4:.2f}:d=4[o]',
                    '-map', '[o]', f'{B}/bed.wav'], check=True)
    end = preview or total; nframes = int(end * FPS)
    ff = subprocess.Popen(['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                           '-c:v', 'libx264', '-preset', 'medium', '-crf', '20', '-pix_fmt', 'yuv420p', f'{B}/video_noaudio.mp4'], stdin=subprocess.PIPE)
    vi = 0
    for fi in range(nframes):
        t = fi / FPS
        while vi + 1 < len(visual) and t >= visual[vi + 1]['t0']: vi += 1
        s = visual[vi]; ld = max(0.001, s['t1'] - s['t0']); lt = t - s['t0']
        fr = KINDS[s['shot']['kind']](s['shot'], min(1, lt / ld), lt)
        # 6-frame crossfade-ish dip at cuts
        if lt < 0.2: fr = Image.blend(Image.new('RGB', (W, H), (0, 0, 0)), fr, 0.4 + 3 * lt)
        cap = next((c for c in caps if c[1] <= t < c[2]), None)
        if cap and s['shot']['kind'] not in ('chapter', 'endcard'):
            ci = caption_img(cap[0]); fr.paste(ci, ((W - ci.width) // 2, H - 170), ci)
        ff.stdin.write(fr.tobytes())
        if fi % 900 == 0: print(f'{t:6.1f}s / {end:.1f}s', flush=True)
    ff.stdin.close(); ff.wait()
    name = 'preview.mp4' if preview else 'did_oil_kill_the_ussr.mp4'
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', f'{B}/video_noaudio.mp4', '-i', f'{B}/narration.wav', '-i', f'{B}/bed.wav',
                    '-filter_complex', '[1]volume=1.0[n];[2]volume=1.0[b];[n][b]amix=inputs=2:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11[a]',
                    '-map', '0:v', '-map', '[a]', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-shortest', os.path.join(OUT, name)], check=True)
    print('done', os.path.join(OUT, name), f'{total:.1f}s')

if __name__ == '__main__':
    main()
