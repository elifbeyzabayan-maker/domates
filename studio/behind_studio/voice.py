"""Narration generator for Behind: same narrator (George), more natural delivery.

Drop-in compatible with production/<slug>/tools/render.py: writes
  <out>/<chunk>.mp3  and  <out>/<chunk>.json  ({"alignment": {characters, character_start_times_seconds,
  character_end_times_seconds}}) where the alignment text == the script text (captions stay correct).

What it does beyond the legacy one-request-per-chunk call:
  * paragraph-level requests with request stitching (previous_text / next_text) so intonation
    continues across cuts instead of resetting;
  * designed pauses: paragraph break = PARA_PAUSE, a line ending in "//" = BEAT_PAUSE (after a reveal);
    pauses are inserted as real silence, so their length is exact and not left to chance;
  * pronunciation dictionary (config/pronunciation.json): respellings sent to TTS, alignment mapped
    back to the original spelling;
  * trims each segment's tail silence, loudness-matches segments, keeps 44.1 kHz mp3;
  * budget guard: checks the remaining ElevenLabs quota first and never spends the reserve
    that the production schedule needs;
  * cache: identical text+settings is never paid for twice;
  * fallback: any failure in the new path -> the legacy single-request call with the voice's own
    default settings (the configuration that produced the existing videos).
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
CFG_DIR = os.path.join(HERE, "..", "config")
API = "https://api.elevenlabs.io/v1"
KEY = os.environ.get("ELEVENLABS_API_KEY", "dummy")   # the session proxy injects the real key
CACHE = os.environ.get("BEHIND_TTS_CACHE", os.path.join(os.path.expanduser("~"), ".cache", "behind_tts"))


def load_profile(name: str = "behind_v2") -> dict:
    return json.load(open(os.path.join(CFG_DIR, "voice_profiles.json")))[name]


def load_lexicon() -> list[tuple[str, str]]:
    p = os.path.join(CFG_DIR, "pronunciation.json")
    d = json.load(open(p)) if os.path.exists(p) else {}
    return sorted(((k, v) for k, v in d.items() if not k.startswith("_")), key=lambda kv: -len(kv[0]))


# ------------------------------------------------------------------ API
def _req(path: str, body: dict | None = None, method: str = "GET") -> dict:
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(API + path, data=data, method=method,
                               headers={"xi-api-key": KEY, "Content-Type": "application/json"})
    with urllib.request.urlopen(r, timeout=180) as resp:
        return json.load(resp)


def remaining_characters() -> int | None:
    try:
        d = _req("/user/subscription"); return d["character_limit"] - d["character_count"]
    except Exception:  # noqa: BLE001
        return None


def tts_with_timestamps(text: str, voice_id: str, model: str, settings: dict | None, prev: str = "", nxt: str = "",
                        stitching: bool = True) -> tuple[bytes, dict]:
    body: dict = {"text": text, "model_id": model}
    if settings: body["voice_settings"] = settings
    if stitching:
        if prev: body["previous_text"] = prev[-600:]
        if nxt: body["next_text"] = nxt[:300]
    key = hashlib.sha256(json.dumps([voice_id, body], sort_keys=True).encode()).hexdigest()[:24]
    os.makedirs(CACHE, exist_ok=True); cp = os.path.join(CACHE, key + ".json")
    if os.path.exists(cp):
        d = json.load(open(cp))
    else:
        d = _req(f"/text-to-speech/{voice_id}/with-timestamps?output_format=mp3_44100_128", body, "POST")
        json.dump(d, open(cp, "w"))
    import base64
    return base64.b64decode(d["audio_base64"]), d["alignment"]


# ------------------------------------------------------------------ text preparation
def respell(text: str, lexicon: list[tuple[str, str]]) -> tuple[str, list[tuple[int, int, int, int]]]:
    """Apply respellings. Returns new text and spans (orig_start, orig_end, new_start, new_end)."""
    if not lexicon: return text, []
    pat = re.compile(r"\b(" + "|".join(re.escape(k) for k, _ in lexicon) + r")\b")
    lut = dict(lexicon); out = []; spans = []; last = 0; shift = 0
    for m in pat.finditer(text):
        rep = lut[m.group(1)]
        out.append(text[last:m.start()]); ns = m.start() + shift
        out.append(rep); spans.append((m.start(), m.end(), ns, ns + len(rep)))
        shift += len(rep) - (m.end() - m.start()); last = m.end()
    out.append(text[last:])
    return "".join(out), spans


def unmap_alignment(orig: str, al: dict, spans) -> dict:
    """Alignment of the respelled text -> alignment of the original text."""
    st, en = al["character_start_times_seconds"], al["character_end_times_seconds"]
    S, E = [], []; o = 0; n = 0
    for (os_, oe, ns, ne) in spans + [(len(orig), len(orig), None, None)]:
        while o < os_:
            S.append(st[n]); E.append(en[n]); o += 1; n += 1
        if ns is None: break
        a, b = st[ns], en[ne - 1]; k = oe - os_
        for j in range(k):
            S.append(a + (b - a) * j / k); E.append(a + (b - a) * (j + 1) / k)
        o = oe; n = ne
    return {"characters": list(orig), "character_start_times_seconds": S, "character_end_times_seconds": E}


def chunk_paragraphs(md: str) -> dict[str, list[tuple[str, float]]]:
    """Parse script.md into {chunk_id: [(paragraph_text, pause_after_seconds), ...]}."""
    prof = load_profile()
    out: dict[str, list] = {}; cur = None
    for line in md.splitlines():
        m = re.match(r"^##\s*\[([\w-]+)\]", line)
        if m: cur = m.group(1); out[cur] = []; continue
        s = line.strip()
        if cur is None or not s or s.startswith("VISUAL:"): continue
        if s.startswith("CTA:"): s = s[4:].strip()
        s = re.sub(r"\s*\[C\d+\]", "", s)
        beat = s.endswith("//"); s = s.rstrip("/ ").strip()
        out[cur].append((s, prof["beat_pause"] if beat else prof["para_pause"]))
    return out


# ------------------------------------------------------------------ audio helpers
def _ff(*args):
    subprocess.run(["ffmpeg", "-y", "-v", "error", *args], check=True)


def _dur(p):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p]))


def speech_bounds(path: str, thresh_db: float = -42.0) -> tuple[float, float]:
    """First/last 10 ms frame louder than thresh_db (alignment end times run past the audible end)."""
    import numpy as np
    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", path, "-f", "s16le", "-ac", "1", "-ar", "16000", "-"])
    x = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    hop = 160; n = len(x) // hop
    if n == 0: return 0.0, 0.0
    rms = np.sqrt(np.mean(x[:n * hop].reshape(n, hop) ** 2, axis=1) + 1e-12)
    loud = np.where(20 * np.log10(rms) > thresh_db)[0]
    if not len(loud): return 0.0, n * 0.01
    return loud[0] * 0.01, (loud[-1] + 1) * 0.01


def open_sentence_gaps(wav: str, chars: list[str], S: list[float], E: list[float], min_gap: float):
    """Where a sentence ends and the next starts < min_gap later, insert silence (in place) and shift timings."""
    import wave
    import numpy as np
    text = "".join(chars); cuts = []
    for m in re.finditer(r"[.!?…]['\"”’)]?\s+(?=\S)", text):
        end_i = m.start(); nxt = m.end()
        gap = S[nxt] - E[end_i]
        if gap < min_gap: cuts.append((E[end_i] + max(gap, 0) / 2, min_gap - max(gap, 0), nxt))
    if not cuts: return S, E
    with wave.open(wav) as w:
        p = w.getparams(); x = np.frombuffer(w.readframes(p.nframes), dtype=np.int16)
    sr = p.framerate; parts = []; last = 0
    for t, add, _ in cuts:
        k = int(t * sr); parts += [x[last:k], np.zeros(int(add * sr), dtype=np.int16)]; last = k
    parts.append(x[last:])
    with wave.open(wav, "wb") as w:
        w.setparams(p); w.writeframes(np.concatenate(parts).tobytes())
    S, E = list(S), list(E)
    for t, add, nxt in reversed(cuts):
        for j in range(nxt, len(S)): S[j] += add; E[j] += add
    return S, E


def build_chunk(paras: list[tuple[str, float]], ctx_prev: str, ctx_next: str, prof: dict, out_mp3: str, out_json: str,
                lexicon) -> dict:
    tmp = tempfile.mkdtemp(prefix="behind_tts_")
    try:
        files, chars, S, E = [], [], [], []; t = 0.0
        for i, (text, pause) in enumerate(paras):
            prev = " ".join([ctx_prev] + [p for p, _ in paras[:i]]).strip()
            nxt = " ".join([p for p, _ in paras[i + 1:]] + [ctx_next]).strip()
            spoken, spans = respell(text, lexicon)
            audio, al = tts_with_timestamps(spoken, prof["voice_id"], prof["model"], prof.get("settings"), prev, nxt,
                                            prof.get("stitching", True))
            al = unmap_alignment(text, al, spans)
            raw = os.path.join(tmp, f"{i}.mp3"); open(raw, "wb").write(audio)
            # exact pauses: cut the segment's own lead-in and tail silence, then add the designed pause
            on, off = speech_bounds(raw)
            lead = 0.0 if i == 0 else max(0.0, min(on, al["character_start_times_seconds"][0]) - prof.get("lead_keep", 0.04))
            end = min(_dur(raw), off + prof["tail_keep"])
            last = i == len(paras) - 1
            seg = os.path.join(tmp, f"{i}.wav")
            pad = 0.0 if last else pause
            _ff("-i", raw, "-af", f"atrim={lead:.3f}:{end:.3f},asetpts=N/SR/TB,apad=pad_dur={pad:.3f}", "-ar", "44100", "-ac", "1", seg)
            if chars: chars.append(" "); S.append(t - 0.01); E.append(t)
            chars += al["characters"]; S += [min(x, end) - lead + t for x in al["character_start_times_seconds"]]
            E += [min(x, end) - lead + t for x in al["character_end_times_seconds"]]   # alignment never past kept audio
            t += end - lead + pad; files.append(seg)
        lst = os.path.join(tmp, "list.txt")
        open(lst, "w").write("".join(f"file '{f}'\n" for f in files))
        joined = os.path.join(tmp, "joined.wav")
        _ff("-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", joined)
        S, E = open_sentence_gaps(joined, chars, S, E, prof.get("min_sentence_gap", 0.3))
        # gentle consistency: loudness target, light de-click high-pass; duration unchanged
        _ff("-i", joined, "-af", f"highpass=f=60,loudnorm=I={prof['lufs']}:TP=-2:LRA=9", "-ar", "44100",
            "-c:a", "libmp3lame", "-b:a", "192k", out_mp3)
        json.dump({"alignment": {"characters": chars, "character_start_times_seconds": S,
                                 "character_end_times_seconds": E}, "profile": prof["name"]}, open(out_json, "w"))
        return dict(chunk=os.path.basename(out_mp3), seconds=round(float(t), 2), segments=len(paras))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def legacy_chunk(text: str, out_mp3: str, out_json: str) -> dict:
    """Exactly the configuration that produced the existing Behind videos."""
    prof = load_profile("legacy")
    audio, al = tts_with_timestamps(text, prof["voice_id"], prof["model"], None, stitching=False)
    open(out_mp3, "wb").write(audio); json.dump({"alignment": al, "profile": "legacy"}, open(out_json, "w"))
    return dict(chunk=os.path.basename(out_mp3), fallback=True)


def narrate_raw(script_md: str, out_dir: str, profile: str = "behind_v4_raw", only: list[str] | None = None) -> list[dict]:
    """One request per chunk, the model's own rhythm: no inserted pauses, no stitching of paragraphs, no gap repair.
    Neighbouring chunks are sent as previous/next text so intonation carries across. Loudness is normalised only."""
    prof = load_profile(profile); lex = load_lexicon(); chunks = chunk_paragraphs(script_md); order = list(chunks)
    ids = [c for c in order if not only or c in only]
    text = {c: " ".join(p for p, _ in chunks[c]) for c in order}
    need = sum(len(respell(text[c], lex)[0]) for c in ids); left = remaining_characters()
    if left is not None and need > left:
        raise RuntimeError(f"ElevenLabs budget guard: need {need} chars, {left} left. Nothing generated.")
    os.makedirs(out_dir, exist_ok=True); report = []
    for cid in ids:
        k = order.index(cid); spoken, spans = respell(text[cid], lex)
        prev = respell(text[order[k - 1]], lex)[0] if k else ""; nxt = respell(text[order[k + 1]], lex)[0] if k + 1 < len(order) else ""
        try:
            audio, al = tts_with_timestamps(spoken, prof["voice_id"], prof["model"], prof.get("settings"), prev, nxt, prof.get("stitching", True))
        except Exception as e:  # noqa: BLE001  some models reject previous/next text: retry once without
            if "400" not in str(e) and "422" not in str(e): raise
            audio, al = tts_with_timestamps(spoken, prof["voice_id"], prof["model"], prof.get("settings"), stitching=False)
        raw = os.path.join(out_dir, cid + ".raw.mp3"); open(raw, "wb").write(audio)
        mp3 = os.path.join(out_dir, cid + ".mp3")
        _ff("-i", raw, "-af", f"loudnorm=I={prof.get('lufs', -18)}:TP=-1.5:LRA=11", "-ar", "44100", "-b:a", "192k", mp3); os.remove(raw)
        json.dump({"alignment": unmap_alignment(text[cid], al, spans), "profile": profile}, open(os.path.join(out_dir, cid + ".json"), "w"))
        report.append(dict(chunk=cid, seconds=round(al["character_end_times_seconds"][-1], 2), chars=len(spoken)))
    return report


def narrate(script_md: str, out_dir: str, profile: str = "behind_v2", only: list[str] | None = None,
            reserve: int | None = None) -> list[dict]:
    prof = load_profile(profile); prof["name"] = profile
    lex = load_lexicon(); chunks = chunk_paragraphs(script_md)
    ids = [c for c in chunks if not only or c in only]
    need = sum(len(respell(p, lex)[0]) for c in ids for p, _ in chunks[c])
    reserve = prof.get("reserve_characters", 0) if reserve is None else reserve
    left = remaining_characters()
    if left is not None and left - need < reserve:
        raise RuntimeError(f"ElevenLabs budget guard: need {need} chars, {left} left, reserve {reserve}. Nothing generated.")
    os.makedirs(out_dir, exist_ok=True); report = []
    order = list(chunks)
    for cid in ids:
        k = order.index(cid)
        prev = " ".join(p for p, _ in chunks[order[k - 1]]) if k else ""
        nxt = " ".join(p for p, _ in chunks[order[k + 1]])[:300] if k + 1 < len(order) else ""
        mp3, js = os.path.join(out_dir, cid + ".mp3"), os.path.join(out_dir, cid + ".json")
        try:
            report.append(build_chunk(chunks[cid], prev, nxt, prof, mp3, js, lex))
        except Exception as e:  # noqa: BLE001  -> production must not stop
            r = legacy_chunk(" ".join(p for p, _ in chunks[cid]), mp3, js); r["error"] = f"{type(e).__name__}: {e}"
            report.append(r)
    return report
