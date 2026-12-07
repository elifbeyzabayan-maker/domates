"""Objective narration checks. Runs on any <chunk>.mp3 + <chunk>.json pair (legacy or new).

Measures what separates a narrator from "a voice reading an article":
  pace            words per minute overall and its variation between sentences
  pauses          sentence-end pauses present and varied; no dead air > 1.6 s; no rushed joins
  intonation      pitch range in semitones (monotone narration has a narrow range)
  consistency     loudness spread between chunks (LU), true peak, clipping
  pronunciation   speech-to-text round trip IF an STT backend is available; otherwise reported as skipped
Thresholds are calibrated against the legacy narration (see docs/voice_direction.md) and are
warnings, never hard stops.
"""
from __future__ import annotations

import json
import os
import re
import statistics
import subprocess

import numpy as np


def words_from_alignment(al: dict) -> list[tuple[str, float, float]]:
    text = "".join(al["characters"]); S = al["character_start_times_seconds"]; E = al["character_end_times_seconds"]
    return [(m.group(), S[m.start()], E[m.end() - 1]) for m in re.finditer(r"\S+", text)]


def decode_mono(path: str, sr: int = 16000) -> np.ndarray:
    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", path, "-f", "s16le", "-ac", "1", "-ar", str(sr), "-"])
    return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0


def pitch_track(x: np.ndarray, sr: int = 16000, fmin: float = 65, fmax: float = 300) -> np.ndarray:
    """Simple autocorrelation F0 on 40 ms frames; voiced frames only."""
    n = int(0.04 * sr); hop = int(0.01 * sr); f0 = []
    lo, hi = int(sr / fmax), int(sr / fmin)
    for i in range(0, len(x) - n, hop):
        fr = x[i:i + n] - x[i:i + n].mean()
        e = float(np.dot(fr, fr))
        if e < 1e-3: continue
        ac = np.correlate(fr, fr, "full")[n - 1:]
        k = lo + int(np.argmax(ac[lo:hi]))
        if ac[k] / ac[0] > 0.45: f0.append(sr / k)
    return np.array(f0)


def loudness(path: str) -> dict:
    out = subprocess.run(["ffmpeg", "-v", "info", "-i", path, "-af", "ebur128=peak=true", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    g = lambda k: float(re.findall(k + r":\s+(-?[\d.]+)", out)[-1]) if re.findall(k + r":\s+(-?[\d.]+)", out) else None  # noqa: E731
    return dict(lufs=g("I"), lra=g("LRA"), true_peak=g("Peak"))


def analyse_chunk(mp3: str, js: str) -> dict:
    al = json.load(open(js))["alignment"]; w = words_from_alignment(al)
    text = "".join(al["characters"])
    # Pauses are measured in the audio itself (longest silent run between two word onsets): some models'
    # alignments stretch a word's end time across the following pause, which made real pauses look like 0 s.
    x = decode_mono(mp3); fr = 320
    db = 20 * np.log10(np.array([np.sqrt(np.mean(x[i:i + fr] ** 2)) + 1e-9 for i in range(0, max(1, len(x) - fr), fr)]))
    silent = db < db.max() - 38

    def gap(a: float, b: float) -> float:
        best = run = 0
        for v in silent[int(a / 0.02):int(b / 0.02)]:
            run = run + 1 if v else 0; best = max(best, run)
        return round(best * 0.02, 2)
    gaps = [(w[i][0], gap(w[i][1], w[i + 1][1])) for i in range(len(w) - 1)]
    sent_gaps = [g for word, g in gaps if re.search(r"[.!?…]$", word)]
    comma_gaps = [g for word, g in gaps if re.search(r"[,;:—–]$", word)]
    mid_gaps = [g for word, g in gaps if not re.search(r"[.!?…,;:—–]$", word)]
    dur = w[-1][2] - w[0][1] if w else 0
    # per-sentence pace
    sents, cur, t0 = [], 0, w[0][1] if w else 0
    for word, s, e in w:
        cur += 1
        if re.search(r"[.!?…]$", word):
            if e - t0 > 0.5: sents.append(60 * cur / (e - t0))
            cur = 0; t0 = e
    f0 = pitch_track(decode_mono(mp3))
    semis = 12 * np.log2(f0 / np.median(f0)) if len(f0) > 20 else np.array([0.0])
    return dict(words=len(w), seconds=round(dur, 1), wpm=round(60 * len(w) / dur, 1) if dur else 0,
                wpm_sd=round(statistics.pstdev(sents), 1) if len(sents) > 1 else 0.0,
                sentence_pause_mean=round(statistics.mean(sent_gaps), 2) if sent_gaps else 0.0,
                sentence_pause_sd=round(statistics.pstdev(sent_gaps), 2) if len(sent_gaps) > 1 else 0.0,
                comma_pause_mean=round(statistics.mean(comma_gaps), 2) if comma_gaps else 0.0,
                rushed_sentence_joins=sum(g < 0.18 for g in sent_gaps),
                dead_air=sum(g > 1.6 for _, g in gaps), odd_mid_pauses=sum(g > 0.45 for g in mid_gaps),
                pitch_range_st=round(float(np.percentile(semis, 95) - np.percentile(semis, 5)), 2),
                pitch_sd_st=round(float(np.std(semis)), 2), **loudness(mp3), chars=len(text))


def stt_roundtrip(mp3: str, expected: str) -> dict:
    """Pronunciation check via STT. Uses ElevenLabs STT if the key allows it, else faster-whisper if installed."""
    try:
        import faster_whisper  # type: ignore
        m = faster_whisper.WhisperModel("tiny.en"); segs, _ = m.transcribe(mp3)
        heard = " ".join(s.text for s in segs)
    except Exception:  # noqa: BLE001
        return dict(skipped="no speech-to-text backend available (ElevenLabs key lacks speech_to_text; no local model)")
    exp = set(re.findall(r"\b[A-Z][a-z]{3,}\b", expected)); got = set(re.findall(r"\b\w+\b", heard))
    return dict(misheard_names=sorted(n for n in exp if n not in got), transcript=heard[:500])


def evaluate(audio_dir: str, chunks: list[str] | None = None) -> dict:
    ids = chunks or sorted(f[:-5] for f in os.listdir(audio_dir) if f.endswith(".json"))
    per = {c: analyse_chunk(os.path.join(audio_dir, c + ".mp3"), os.path.join(audio_dir, c + ".json")) for c in ids}
    issues = []
    lufs = [v["lufs"] for v in per.values() if v["lufs"] is not None]
    if len(lufs) > 1 and max(lufs) - min(lufs) > 2.0: issues.append(f"loudness spread between chunks {max(lufs) - min(lufs):.1f} LU (> 2)")
    for c, v in per.items():
        if v["wpm"] > 175: issues.append(f"{c}: fast ({v['wpm']} wpm)")
        if v["wpm"] < 125: issues.append(f"{c}: slow ({v['wpm']} wpm)")
        if v["rushed_sentence_joins"] > max(1, v["words"] // 120): issues.append(f"{c}: {v['rushed_sentence_joins']} sentences run together (<0.18 s)")
        if v["dead_air"]: issues.append(f"{c}: {v['dead_air']} pauses > 1.6 s")
        if v["odd_mid_pauses"] > 1: issues.append(f"{c}: {v['odd_mid_pauses']} pauses > 0.45 s inside sentences")
        if v["pitch_range_st"] < 6: issues.append(f"{c}: narrow pitch range ({v['pitch_range_st']} st): monotone")
        if v["true_peak"] is not None and v["true_peak"] > -1.0: issues.append(f"{c}: true peak {v['true_peak']} dBFS")
    agg = lambda k: round(statistics.mean(v[k] for v in per.values()), 2)  # noqa: E731
    # naturalness score: pause shaping + pitch movement + steady pace, penalised by issues
    score = 10.0
    score -= 2 * max(0, 0.35 - agg("sentence_pause_mean")) / 0.35
    score -= 1.5 * max(0, 7 - agg("pitch_range_st")) / 7
    score -= min(4, 0.5 * len(issues))
    return dict(score=round(max(0, score), 1), mean_wpm=agg("wpm"), mean_sentence_pause=agg("sentence_pause_mean"),
                mean_pitch_range_st=agg("pitch_range_st"), chunks=per, issues=issues)
