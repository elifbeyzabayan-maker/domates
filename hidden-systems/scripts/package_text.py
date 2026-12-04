"""Yükleme paketi metinleri: script.md ve bölüm zaman damgaları (main.srt'den).
Kullanım: python3 scripts/package_text.py <slug> s01:"Başlık" s06:"Başlık" ...
"""
import json, re, sys
slug, chapters = sys.argv[1], [a.split(':', 1) for a in sys.argv[2:]]
proj = f'projects/{slug}'; out = f'out/{slug}'
sc = json.load(open(f'{proj}/scenario.json'))
scenes = {s['id']: s for s in sc['scenes']}

def norm(t): return re.sub(r'[^a-z0-9]', '', t.lower())
cues = []
for block in open(f'{out}/main.srt').read().strip().split('\n\n'):
    lines = block.split('\n')
    h, m, s = lines[1].split(' --> ')[0].replace(',', '.').split(':')
    cues.append((int(h) * 3600 + int(m) * 60 + float(s), ' '.join(lines[2:])))

def start_of(sid, after=0.0):
    key = norm(scenes[sid]['narration'])[:25]
    for t, txt in cues:
        if t < after: continue
        if key.startswith(norm(txt)[:min(25, len(norm(txt)))]):
            return t
    raise SystemExit(f'{sid} için altyazı bulunamadı')

last = 0.0
for sid, title in chapters:
    # Bölümler sıralı: kısa bir altyazı ("Nitroglycerin.") daha önceki bir sahneyle eşleşmesin
    t = last = 0 if sid == chapters[0][0] else start_of(sid, last)
    print(f'{int(t // 60)}:{int(t % 60):02d} {title}')

md = [f"# {sc['title']}\n"]
for s in sc['scenes']:
    v = (s.get('visual') or {}).get('type', s['type'])
    md.append(f"**{s['id']}** · _{v}_  \n{s.get('narration') or '—'}\n")
md.append('\n## Sources\n')
src = json.load(open(f'{proj}/research/sources.json'))
for x in (src if isinstance(src, list) else src['sources']):
    md.append(f"- {x.get('publisher')}: {x.get('title', '')} — {x['url']}")
open(f'{out}/script.md', 'w').write('\n'.join(md) + '\n')
