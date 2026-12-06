#!/usr/bin/env python3
"""Senaryo JSON -> ElevenLabs seslendirme + Wikimedia Commons görselleri -> altyazılı 1080p MP4 + kapak.

Kullanım: python3 pipeline/make_video.py content/scripts/01_bolivya.json
Çıktı:    output/<slug>/video.mp4, thumbnail.jpg, credits.md
"""
import base64, html, json, re, subprocess, sys, time, urllib.parse
from pathlib import Path
import requests

VOICE = "2PwDxni9MpXdYqgALrBh"          # Marcus (İstanbul aksanı)
MODEL = "eleven_multilingual_v2"
UA = "DocVideoBot/1.0 (educational video pipeline)"
W, H, FPS = 1920, 1080, 25
FONT = "DejaVu Sans"
ROOT = Path(__file__).resolve().parent.parent


def run(cmd):
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)


def duration(path):
    out = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                   "-of", "csv=p=0", str(path)])
    return float(out)


def tts(text, prev, nxt, out_mp3):
    if out_mp3.exists() and out_mp3.with_suffix(".json").exists():
        return json.loads(out_mp3.with_suffix(".json").read_text())
    r = requests.post(f"https://api.elevenlabs.io/v1/text-to-speech/{VOICE}/with-timestamps",
                      json={"text": text, "model_id": MODEL, "previous_text": prev, "next_text": nxt,
                            "voice_settings": {"stability": 0.5, "similarity_boost": 0.8, "style": 0.15}},
                      headers={"xi-api-key": "proxy-injected"}, timeout=180)
    r.raise_for_status()
    d = r.json()
    out_mp3.write_bytes(base64.b64decode(d["audio_base64"]))
    al = d["alignment"]
    out_mp3.with_suffix(".json").write_text(json.dumps(al))
    return al


def commons_image(queries, out, used):
    queries = [queries] if isinstance(queries, str) else queries
    tries = list(queries)
    for q in queries:
        w = q.split()
        tries += [" ".join(w[:k]) for k in range(len(w) - 1, 1, -1)] if not q.startswith("File:") else []
    for q in tries:
        try:
            return _commons_image(q, out, used)
        except LookupError:
            continue
    raise RuntimeError(f"Görsel bulunamadı: {queries}")


def _commons_image(query, out, used):
    params = {"action": "query", "prop": "imageinfo", "iiprop": "url|extmetadata|size",
              "iiurlwidth": 1280, "format": "json"}
    if query.startswith("File:"):
        params["titles"] = query
    else:
        params.update({"generator": "search", "gsrsearch": query, "gsrnamespace": 6, "gsrlimit": 15})
    for attempt in range(4):
        r = requests.get("https://commons.wikimedia.org/w/api.php", params=params,
                         headers={"User-Agent": UA}, timeout=60)
        if r.status_code == 429 or not r.text.lstrip().startswith("{"):
            time.sleep(10 * (attempt + 1)); continue
        r.raise_for_status(); break
    pages = sorted(r.json().get("query", {}).get("pages", {}).values(), key=lambda p: p.get("index", 99))
    for p in pages:
        t = p["title"]
        if (t in used and not query.startswith("File:")) or not re.search(r"\.(jpe?g|png)$", t, re.I):
            continue
        ii = p["imageinfo"][0]
        if ii.get("width", 0) <= 1280 or "thumburl" not in ii:
            continue
        m = ii.get("extmetadata", {})
        strip = lambda s: re.sub(r"<[^>]+>", "", html.unescape(s or "")).strip()
        url = ii["thumburl"]
        for attempt in range(6):
            time.sleep(2)
            img = requests.get(url, headers={"User-Agent": UA}, timeout=120)
            if img.status_code == 429:
                time.sleep(int(img.headers.get("Retry-After", 0) or 0) or 15 * (attempt + 1)); continue
            break
        img.raise_for_status()
        out.write_bytes(img.content)
        used.add(t)
        return {"file": t, "page": ii.get("descriptionurl", ""),
                "author": strip(m.get("Artist", {}).get("value"))[:120] or "Bilinmiyor",
                "license": strip(m.get("LicenseShortName", {}).get("value")) or "?"}
    raise LookupError(query)


def ken_burns(img, seconds, out, i):
    n = int(round(seconds * FPS))
    zoom = "min(zoom+0.0007,1.18)" if i % 2 == 0 else "if(eq(on,0),1.18,max(zoom-0.0007,1.0))"
    xs = ["iw/2-(iw/zoom/2)", "0", "iw-iw/zoom"][i % 3]
    vf = (f"scale={W*2}:{H*2}:force_original_aspect_ratio=increase,crop={W*2}:{H*2},"
          f"zoompan=z='{zoom}':d={n}:x='{xs}':y='ih/2-(ih/zoom/2)':s={W}x{H}:fps={FPS},"
          f"eq=saturation=0.85:contrast=1.05,vignette=PI/5,format=yuv420p")
    run(["ffmpeg", "-y", "-loop", "1", "-i", str(img), "-vf", vf, "-frames:v", str(n),
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-r", str(FPS), str(out)])


def ass_time(t):
    h, rem = divmod(t, 3600); m, s = divmod(rem, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"


def sub_chunks(al, offset, maxlen=40):
    chars, st, en = al["characters"], al["character_start_times_seconds"], al["character_end_times_seconds"]
    words, cur, cs = [], "", None
    for c, s, e in zip(chars, st, en):
        if c.isspace():
            if cur: words.append((cur, cs, pe)); cur = ""
            continue
        if not cur: cs = s
        cur += c; pe = e
    if cur: words.append((cur, cs, pe))
    lines, buf = [], []
    for w in words:
        if buf and (len(" ".join(x[0] for x in buf + [w])) > maxlen):
            lines.append(buf); buf = []
        buf.append(w)
        if w[0][-1] in ".?!:;":
            lines.append(buf); buf = []
    if buf: lines.append(buf)
    return [(offset + l[0][1], offset + l[-1][2] + 0.15, " ".join(x[0] for x in l)) for l in lines]


def preview(script_path):
    spec = json.loads(Path(script_path).read_text())
    work = ROOT / "output" / spec["slug"] / "work"; work.mkdir(parents=True, exist_ok=True)
    used, tiles = set(), []
    for i, sc in enumerate(spec["scenes"]):
        img, mp = work / f"s{i:02d}.img", work / f"s{i:02d}.credit.json"
        if mp.exists() and img.exists() and json.loads(mp.read_text()).get("query") == sc["image"]:
            meta = json.loads(mp.read_text())
        else:
            meta = commons_image(sc["image"], img, used); meta["query"] = sc["image"]; mp.write_text(json.dumps(meta))
        used.add(meta["file"]); print(i, meta["file"])
        t = work / f"t{i:02d}.jpg"
        run(["ffmpeg", "-y", "-i", str(img), "-vf", "scale=480:270:force_original_aspect_ratio=increase,crop=480:270,"
             f"drawtext=font='{FONT}':fontsize=40:fontcolor=yellow:borderw=3:text='{i}':x=10:y=10", "-frames:v", "1", str(t)])
        tiles.append(t)
    n = len(tiles); cols = 3; rows = (n + cols - 1) // cols
    args = sum([["-i", str(t)] for t in tiles], [])
    lay = "|".join(f"{(k%cols)*480}_{(k//cols)*270}" for k in range(n))
    run(["ffmpeg", "-y", *args, "-filter_complex", f"xstack=inputs={n}:layout={lay}:fill=black", "-frames:v", "1",
         str(ROOT / "output" / spec["slug"] / "preview.jpg")])


def thumbnail(spec, out, work):
    th = spec["thumb_text"].replace(":","\\:").replace("'", "\u2019")
    kk = spec["kicker"].replace(":", "\\:").replace("'", "\u2019")
    bold = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    fs = min(100, int(1180 / (len(spec["thumb_text"]) * 0.66)))
    ks = min(44, int(1180 / (len(spec["kicker"]) * 0.6)))
    timg = work / f"s{spec.get('thumb_scene', 0):02d}.img"
    run(["ffmpeg", "-y", "-i", str(timg), "-vf",
         "scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720:(iw-1280)/2:(ih-720)*0.2,"
         "eq=saturation=1.25:contrast=1.2:brightness=-0.05,vignette=PI/4,"
         "drawbox=x=0:y=ih*0.66:w=iw:h=ih*0.34:color=black@0.7:t=fill,"
         f"drawtext=fontfile={bold}:fontsize={fs}:fontcolor=0xFFD400:borderw=6:bordercolor=black:"
         f"expansion=none:text='{th}':x=(w-text_w)/2:y=h*0.68,"
         f"drawtext=fontfile={bold}:fontsize={ks}:fontcolor=white:borderw=4:bordercolor=black:"
         f"text='{kk}':x=(w-text_w)/2:y=h*0.885",
         "-frames:v", "1", "-q:v", "2", str(out / "thumbnail.jpg")])


def main(script_path):
    spec = json.loads(Path(script_path).read_text())
    out = ROOT / "output" / spec["slug"]; work = out / "work"; work.mkdir(parents=True, exist_ok=True)
    scenes, used, credits = spec["scenes"], set(), []
    vids, auds, subs, t = [], [], [], 0.0
    for i, sc in enumerate(scenes):
        prev = scenes[i - 1]["text"] if i else ""
        nxt = scenes[i + 1]["text"] if i + 1 < len(scenes) else ""
        mp3 = work / f"s{i:02d}.mp3"
        al = tts(sc["text"], prev, nxt, mp3)
        wav = work / f"s{i:02d}.wav"
        run(["ffmpeg", "-y", "-i", str(mp3), "-af", "apad=pad_dur=0.45", "-ar", "44100", "-ac", "2", str(wav)])
        d = duration(wav)
        img = work / f"s{i:02d}.img"
        meta_path = work / f"s{i:02d}.credit.json"
        if meta_path.exists() and img.exists() and json.loads(meta_path.read_text()).get("query") == sc["image"]:
            meta = json.loads(meta_path.read_text()); used.add(meta["file"])
        else:
            meta = commons_image(sc["image"], img, used); meta["query"] = sc["image"]; meta_path.write_text(json.dumps(meta))
        credits.append(meta)
        clip = work / f"s{i:02d}.mp4"
        ken_burns(img, d, clip, i)
        subs += sub_chunks(al, t)
        vids.append(clip); auds.append(wav); t += d
        print(f"[{i+1}/{len(scenes)}] {d:5.1f}s  {meta['file']}", flush=True)

    (work / "v.txt").write_text("".join(f"file '{v}'\n" for v in vids))
    (work / "a.txt").write_text("".join(f"file '{a}'\n" for a in auds))
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(work / "v.txt"), "-c", "copy", str(work / "v.mp4")])
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(work / "a.txt"), str(work / "a.wav")])

    esc = lambda s: s.replace("\n", " ").replace("{", "(").replace("}", ")")
    ass = [
        "[Script Info]", "ScriptType: v4.00+", f"PlayResX: {W}", f"PlayResY: {H}", "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: Sub,{FONT},58,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,1,0,0,0,100,100,0,0,1,4,1,2,120,120,70,1",
        f"Style: Title,{FONT},84,&H0000D7FF,&H00FFFFFF,&H00000000,&H90000000,1,0,0,0,100,100,0,0,3,6,0,8,100,100,80,1",
        f"Style: Kicker,{FONT},44,&H00FFFFFF,&H00FFFFFF,&H00000000,&H90000000,1,0,0,0,100,100,2,0,3,6,0,8,100,100,200,1",
        "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
        f"Dialogue: 1,0:00:00.30,0:00:05.50,Title,,0,0,0,,{{\\fad(400,400)}}{esc(spec['title_card'])}",
        f"Dialogue: 1,0:00:00.60,0:00:05.50,Kicker,,0,0,0,,{{\\fad(400,400)}}{esc(spec['kicker'])}",
    ]
    ass += [f"Dialogue: 0,{ass_time(a)},{ass_time(b)},Sub,,0,0,0,,{esc(x)}" for a, b, x in subs]
    (work / "subs.ass").write_text("\n".join(ass) + "\n")
    run(["ffmpeg", "-y", "-i", str(work / "v.mp4"), "-i", str(work / "a.wav"),
         "-vf", f"ass={work / 'subs.ass'},fade=t=in:st=0:d=0.8,fade=t=out:st={t-1.2:.2f}:d=1.2",
         "-af", f"afade=t=out:st={t-1.2:.2f}:d=1.2",
         "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-c:a", "aac", "-b:a", "192k",
         "-movflags", "+faststart", "-shortest", str(out / "video.mp4")])

    thumbnail(spec, out, work)

    lines = ["## Görsel kaynakları (Wikimedia Commons)", ""]
    lines += [f"- {c['file'].removeprefix('File:')} — {c['author']} — {c['license']} — {c['page']}" for c in credits]
    (out / "credits.md").write_text("\n".join(lines) + "\n")
    print(f"OK {out/'video.mp4'}  {t:.1f}s")


if __name__ == "__main__":
    def thumb_only(p):
        spec = json.loads(Path(p).read_text()); out = ROOT / "output" / spec["slug"]
        thumbnail(spec, out, out / "work")
    fn = {"--preview": preview, "--thumb": thumb_only}.get(sys.argv[1], main)
    for p in sys.argv[1:]:
        if not p.startswith("--"):
            fn(p)
