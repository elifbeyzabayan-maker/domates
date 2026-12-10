"""Scan the newspaper text that is actually visible in each `document` scene for offensive period language.

Usage: python3 scripts/doc_text_scan.py <slug> [<slug> ...]
For every document visual whose image is a Chronicling America page (manifest sourceUrl loc.gov/resource/...),
fetch the page's ALTO OCR, compute the region the camera shows (from/to framing, landscape 16:9; drift ignored,
i.e. slightly conservative), and print visible lines that contain flagged words. Exit code 1 if anything is found.
OCR is noisy: a hit means "look at this frame", not proof; a miss is not a guarantee.
"""
import json, re, subprocess, sys, os
FLAG = re.compile(r"\b(negro(es)?|nigger|darky|darkey|darkies|coon|pickaninny|chinaman|chink|jap(s)?|wop|dago|kike|sheeny|squaw|half-?breed|savages?|redskins?|mulatto|colored (man|woman|boy|girl|people)|hebrew|greaser|gypsy|gyp|dusky)\b", re.I)
W, H = 1920, 1080

def alto_lines(rid, cache):
    if rid in cache: return cache[rid]
    import time
    x = ''
    for attempt in range(5):
        s = subprocess.run(['curl','-s','--http1.1','-m','60',f'https://www.loc.gov/resource/{rid}&fo=json'],capture_output=True,text=True).stdout
        u = sorted(set(re.findall(r'https://tile\.loc\.gov/storage-services/service/ndnp/[^" ]+?/\d{4}\.xml', s)))
        if u:
            x = subprocess.run(['curl','-s','--http1.1','-m','90',u[0]],capture_output=True,text=True).stdout
            if '<Page' in x: break
        time.sleep(3 * (attempt + 1))
    if '<Page' not in x: cache[rid] = None; return None
    pt = re.search(r'<Page[^>]*>', x).group(0)
    PH = float(re.search(r'HEIGHT="([\d.]+)"', pt).group(1)); PW = float(re.search(r'WIDTH="([\d.]+)"', pt).group(1))
    out = []
    for tag, body in re.findall(r'(<TextLine[^>]*>)(.*?)</TextLine>', x, re.S):
        a = dict(re.findall(r'(\w+)="([^"]*)"', tag))
        try:
            x0, y0, w, h = (float(a[k]) for k in ('HPOS','VPOS','WIDTH','HEIGHT'))
        except KeyError: continue
        out.append((x0/PW, y0/PH, (x0+w)/PW, (y0+h)/PH, ' '.join(re.findall(r'CONTENT="([^"]*)"', body))))
    cache[rid] = out; return out

def view(f, aspect, portrait=False):
    if portrait:  # Shorts: 1080x1920 frame, DocumentView zooms in by 0.62
        w = f['w'] * 0.62
        span_x = w / 2
        span_y = (1920 / (1080 / w * aspect)) / 2
        return f['x'] - span_x, f['y'] - span_y, f['x'] + span_x, f['y'] + span_y
    span_x = f['w'] / 2
    span_y = (H / (W / f['w'] * aspect)) / 2
    return f['x'] - span_x, f['y'] - span_y, f['x'] + span_x, f['y'] + span_y

def main(slugs):
    root = os.path.join(os.path.dirname(__file__), '..', 'projects')
    found = 0; cache = {}
    for slug in slugs:
        sc = json.load(open(os.path.join(root, slug, 'scenario.json')))
        man = {a['file']: a for a in json.load(open(os.path.join(root, slug, 'assets', 'manifest.json')))['assets']}
        short_ids = {seg['sceneId'] for sh in sc.get('shorts', []) for seg in sh.get('segments', [])}
        for s in sc['scenes']:
            v = s.get('visual') or {}
            if v.get('kind') != 'document': continue
            m = re.search(r'loc\.gov/resource/(\S+)', man.get(v['src'], {}).get('sourceUrl', ''))
            if not m: continue
            lines = alto_lines(m.group(1), cache)
            if lines is None: print(f'{slug}/{s["id"]}: no OCR available — check frames by eye'); continue
            boxes = [view(v['from'], v['aspect']), view(v.get('to') or v['from'], v['aspect'])]
            if s['id'] in short_ids:
                boxes += [view(v['from'], v['aspect'], True), view(v.get('to') or v['from'], v['aspect'], True)]
            # union bounding box of the camera path (it interpolates linearly between the two)
            bx = (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))
            for (x0, y0, x1, y1, txt) in lines:
                if x1 < bx[0] or x0 > bx[2] or y1 < bx[1] or y0 > bx[3]: continue
                if FLAG.search(txt):
                    found += 1
                    print(f'{slug}/{s["id"]}: y={y0:.3f} x={x0:.3f} | {txt[:90]}')
    print(f'{found} flagged line(s)')
    sys.exit(1 if found else 0)

if __name__ == '__main__':
    main(sys.argv[1:])
