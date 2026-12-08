"""Kokoro ile doğal anlatım: metni cümle/ifade parçalarına böl, her parçayı ayrı üret, doğal duraklamalarla birleştir.

Girdi (stdin, JSON): {"text", "voice", "speed", "lang", "out", "model", "voices"}
Çıktı (stdout, JSON): {"words": [{"w","s","e"}], "seconds": float}

Neden parça parça?
- Uzun paragrafta model tonlamayı düzleştirir; kısa parçalar her cümleye kendi vurgusunu verir.
- Duraklamalar noktalamaya göre ayarlanır ("..." uzun, nokta orta, tire kısa) ve hafifçe değişir,
  böylece makine gibi eşit aralıklı duyulmaz.
- Parçalar arası mutlak sessizlik yerine çok düşük bir oda sesi konur.
Kelime zamanları: her parçanın konuşma süresi, kelimelerin harf sayısına göre dağıtılır
(parça sınırları gerçek, parça içi yaklaşık).
"""
import hashlib
import json
import random
import re
import sys

import numpy as np
import soundfile as sf
from kokoro_onnx import Kokoro

ABBREV = {'mr.', 'mrs.', 'ms.', 'dr.', 'st.', 'prof.', 'gen.', 'col.', 'capt.', 'lt.', 'sgt.', 'jr.', 'sr.', 'co.', 'u.s.', 'vs.', 'no.', 'mt.', 'ft.', 'me.', 'ill.', 'n.j.', 'ky.', 'la.'}


def pieces(tokens):
    """Kelime listesini ifade parçalarına böl; her parça (kelimeler, sonrasındaki duraklama türü)."""
    out, cur = [], []
    for t in tokens:
        if t in ('—', '–', '-'):
            if cur:
                out.append((cur, 'dash'))
            cur = [t]  # tire kelimesi bir sonraki parçanın başında kalır (okunmaz, sıfır süre)
            continue
        cur.append(t)
        low = t.lower().strip('"\'”’)')
        if t.endswith('...') or t.endswith('…'):
            out.append((cur, 'ellipsis')); cur = []
        elif low.endswith('?') or t.endswith('?"') or t.endswith('?”'):
            out.append((cur, 'question')); cur = []
        elif re.search(r'[.!]["”’)]?$', t) and low not in ABBREV and not re.fullmatch(r'[A-Z]\.', t):
            out.append((cur, 'stop')); cur = []
    if cur:
        out.append((cur, 'end'))
    return out


ONES = 'zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split()
TENS = 'x x twenty thirty forty fifty sixty seventy eighty ninety'.split()


def two(n):
    if n < 20:
        return ONES[n]
    return TENS[n // 10] + ('' if n % 10 == 0 else '-' + ONES[n % 10])


def year(n):
    """1910 → nineteen ten, 1905 → nineteen oh five, 1900 → nineteen hundred, 2005 → two thousand five."""
    hi, lo = divmod(n, 100)
    if 2000 <= n < 2010:
        return 'two thousand' + ('' if lo == 0 else ' ' + ONES[lo])
    if lo == 0:
        return two(hi) + ' hundred'
    return two(hi) + ' ' + ('oh ' + ONES[lo] if lo < 10 else two(lo))


def speakable(w):
    """Yalnızca okunan metni değiştirir (altyazıdaki kelime aynı kalır)."""
    return re.sub(r'(?<![\d,$])\b(1[1-9]\d\d|20\d\d)\b(?!,\d)', lambda m: year(int(m.group(1))), w)


PAUSE = {'stop': (0.42, 0.09), 'question': (0.55, 0.08), 'ellipsis': (0.72, 0.1), 'dash': (0.3, 0.05), 'end': (0.0, 0.0)}


def trim(a, sr, thr=0.012, keep=0.03):
    idx = np.where(np.abs(a) > thr)[0]
    if len(idx) == 0:
        return a[:0]
    k = int(keep * sr)
    return a[max(0, idx[0] - k): min(len(a), idx[-1] + k)]


def fade(a, sr, ms=12):
    n = min(len(a) // 2, int(sr * ms / 1000))
    if n > 0:
        r = np.linspace(0, 1, n, dtype=a.dtype)
        a[:n] *= r
        a[-n:] *= r[::-1]
    return a


def main():
    cfg = json.load(sys.stdin)
    text = cfg['text'].strip()
    rnd = random.Random(hashlib.sha256(text.encode()).hexdigest())
    k = Kokoro(cfg['model'], cfg['voices'])
    base = float(cfg.get('speed', 1.0))
    tokens = text.split()
    sr = 24000
    room = lambda n: (np.random.default_rng(len(text)).standard_normal(n) * 0.0006).astype(np.float32)
    audio = [np.zeros(int(0.08 * sr), dtype=np.float32) + room(int(0.08 * sr))]
    t = 0.08
    words = []
    for ws, kind in pieces(tokens):
        spoken = ' '.join(speakable(w) for w in ws if w not in ('—', '–', '-'))
        sp = base * (0.93 if len(ws) <= 4 else 1.0) * (0.98 if kind == 'question' else 1.0) * (1 + rnd.uniform(-0.015, 0.015))
        a = np.zeros(0, dtype=np.float32)
        if re.search(r'\w', spoken):
            a, sr = k.create(spoken, voice=cfg['voice'], speed=sp, lang=cfg.get('lang', 'en-gb'))
            a = fade(trim(a.astype(np.float32), sr), sr)
        dur = len(a) / sr
        weights = [0 if w in ('—', '–', '-') else len(re.sub(r'\W', '', k.tokenizer.phonemize(speakable(w), cfg.get('lang', 'en-gb')))) + 1 for w in ws]
        tot = sum(weights) or 1
        s = t
        for w, wt in zip(ws, weights):
            d = dur * wt / tot
            words.append({'w': w, 's': round(s, 3), 'e': round(s + d, 3)})
            s += d
        audio.append(a)
        t += dur
        mean, jit = PAUSE[kind]
        p = max(0.0, mean + rnd.uniform(-jit, jit)) if kind != 'end' else 0.12
        n = int(p * sr)
        audio.append(room(n))
        t += n / sr
    out = np.concatenate(audio)
    sf.write(cfg['out'], out, sr)
    json.dump({'words': words, 'seconds': round(len(out) / sr, 3)}, sys.stdout)


if __name__ == '__main__':
    main()
