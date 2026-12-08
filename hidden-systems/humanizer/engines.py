"""TTS engines. Each engine turns ONE planned segment into mono float32 audio at 24 kHz.

- HangryKokoro: Hangry Labs kokoroTTS server (Apache-2.0 source; Docker image is mixed-license, see docs),
  native API `POST /tts/generate` with `input_type: "ssml"`. Supports per-segment speed, small pitch offsets
  (server-side post-effect), breaks and emphasis through segmentation.
- LocalKokoro: kokoro-onnx in-process (CPU fallback, no server). Speed and segmentation are applied;
  pitch offsets are NOT applied (no clean pitch control in the model) and this is reported, not faked.

Both engines use the same voice id, so voice identity is unchanged between them.
"""
from __future__ import annotations

import io
import json
import logging
import os
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from xml.sax.saxutils import escape

import numpy as np

from .prosody import DASHES, Segment
from .textnorm import speakable_text

log = logging.getLogger('humanizer.engines')
SR = 24000
MAX_PITCH_ST = 0.5


@dataclass
class EngineOptions:
    voice: str = 'bm_george'
    base_speed: float = 0.95
    lang: str = 'en-gb'
    apply_pitch: bool = True
    emphasis: bool = True            # emphasis through segmentation (micro-break + slower, slightly louder word)
    plain: bool = False              # benchmark baseline: ignore the plan entirely


def _units(seg: Segment, opts: EngineOptions) -> list[dict]:
    """Split a segment into speech units for emphasis. Returns [{text, speed_mul, volume, break_before_ms}]."""
    spoken = [t for t in seg.tokens if t not in DASHES]
    if opts.plain or not opts.emphasis or not seg.emphasis:
        return [{'text': ' '.join(spoken), 'speed_mul': 1.0, 'volume': 1.0, 'break_before_ms': 0}]
    target = seg.emphasis[0]
    try:
        i = spoken.index(target)
    except ValueError:
        return [{'text': ' '.join(spoken), 'speed_mul': 1.0, 'volume': 1.0, 'break_before_ms': 0}]
    if i < 2:  # too early in the sentence: a break there would sound like a stumble
        return [{'text': ' '.join(spoken), 'speed_mul': 1.0, 'volume': 1.0, 'break_before_ms': 0}]
    units = [{'text': ' '.join(spoken[:i]), 'speed_mul': 1.0, 'volume': 1.0, 'break_before_ms': 0},
             {'text': spoken[i], 'speed_mul': 0.95, 'volume': 1.06, 'break_before_ms': 70}]
    if i + 1 < len(spoken):
        units.append({'text': ' '.join(spoken[i + 1:]), 'speed_mul': 1.0, 'volume': 1.0, 'break_before_ms': 0})
    return units


def segment_speed(seg: Segment, opts: EngineOptions) -> float:
    return opts.base_speed if opts.plain else round(opts.base_speed * seg.pace, 3)


def segment_pitch(seg: Segment, opts: EngineOptions) -> float:
    if opts.plain or not opts.apply_pitch:
        return 0.0
    return max(-MAX_PITCH_ST, min(MAX_PITCH_ST, seg.pitch_st))


def build_ssml(seg: Segment, opts: EngineOptions) -> str:
    speed = segment_speed(seg, opts)
    pitch = segment_pitch(seg, opts)
    parts = []
    for u in _units(seg, opts):
        if u['break_before_ms']:
            parts.append(f'<break time="{u["break_before_ms"]}ms"/>')
        attrs = f'speed="{min(2, max(0.5, speed * u["speed_mul"])):.3f}"'
        if pitch:
            attrs += f' pitch="{pitch:+.2f}st"'
        if u['volume'] != 1.0:
            attrs += f' volume="{u["volume"]:.2f}"'
        parts.append(f'<prosody {attrs}>{escape(speakable_text(u["text"]))}</prosody>')
    return f'<speak><voice name="{escape(opts.voice)}">{"".join(parts)}</voice></speak>'


class HangryKokoro:
    name = 'hangry-kokorotts'

    def __init__(self, base_url: str, api_key: str | None = None, timeout: float = 120, retries: int = 3):
        self.base_url = base_url.rstrip('/')
        self.api_key = api_key
        self.timeout = timeout
        self.retries = retries

    def _post(self, path: str, body: dict) -> bytes:
        data = json.dumps(body).encode()
        last = None
        for attempt in range(1, self.retries + 1):
            req = urllib.request.Request(self.base_url + path, data=data, method='POST',
                                         headers={'Content-Type': 'application/json'})
            if self.api_key:
                req.add_header('Authorization', f'Bearer {self.api_key}')
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as r:
                    return r.read()
            except urllib.error.HTTPError as e:
                detail = e.read()[:400].decode('utf8', 'replace')
                if 400 <= e.code < 500 and e.code != 429:
                    raise RuntimeError(f'kokoroTTS {e.code}: {detail}') from e
                last = RuntimeError(f'kokoroTTS {e.code}: {detail}')
            except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
                last = e
            wait = 2 ** attempt
            log.warning('kokoroTTS request failed (attempt %d/%d): %s; retry in %ds', attempt, self.retries, last, wait)
            time.sleep(wait)
        raise RuntimeError(f'kokoroTTS unreachable after {self.retries} attempts: {last}')

    def healthy(self) -> bool:
        try:
            with urllib.request.urlopen(self.base_url + '/tts/status', timeout=5) as r:
                return r.status == 200
        except Exception:
            return False

    def synthesize(self, seg: Segment, opts: EngineOptions) -> np.ndarray:
        import soundfile as sf
        if opts.plain:
            body = {'text': speakable_text(' '.join(t for t in seg.tokens if t not in DASHES)), 'voice': opts.voice,
                    'speed': opts.base_speed, 'output_format': 'wav'}
        else:
            body = {'input_type': 'ssml', 'text': build_ssml(seg, opts), 'voice': opts.voice, 'output_format': 'wav'}
        wav = self._post('/tts/generate', body)
        a, sr = sf.read(io.BytesIO(wav), dtype='float32', always_2d=False)
        if a.ndim > 1:
            a = a.mean(axis=1)
        if sr != SR:
            a = _resample(a, sr, SR)
        return a


class LocalKokoro:
    name = 'kokoro-onnx-local'

    def __init__(self, model: str, voices: str):
        from kokoro_onnx import Kokoro
        self.k = Kokoro(model, voices)

    def phonemize(self, text: str, lang: str) -> str:
        return self.k.tokenizer.phonemize(text, lang)

    def synthesize(self, seg: Segment, opts: EngineOptions) -> np.ndarray:
        speed = segment_speed(seg, opts)
        out = []
        for u in _units(seg, opts):
            text = speakable_text(u['text'])
            if not re.search(r'\w', text):
                continue
            if u['break_before_ms']:
                out.append(np.zeros(int(SR * u['break_before_ms'] / 1000), dtype=np.float32))
            a, sr = self.k.create(text, voice=opts.voice, speed=min(2, max(0.5, speed * u['speed_mul'])), lang=opts.lang)
            a = trim_edges(a.astype(np.float32), sr) * u['volume']
            out.append(fade(a, sr, 8))
        if segment_pitch(seg, opts):
            log.debug('local engine: pitch %+.2f st not applied (unsupported)', segment_pitch(seg, opts))
        return np.concatenate(out) if out else np.zeros(0, dtype=np.float32)


def trim_edges(a: np.ndarray, sr: int, thr: float = 0.012, keep: float = 0.03) -> np.ndarray:
    idx = np.where(np.abs(a) > thr)[0]
    if len(idx) == 0:
        return a[:0]
    k = int(keep * sr)
    return a[max(0, idx[0] - k): min(len(a), idx[-1] + k)]


def fade(a: np.ndarray, sr: int, ms: float = 12) -> np.ndarray:
    a = a.copy()
    n = min(len(a) // 2, int(sr * ms / 1000))
    if n > 0:
        r = np.sin(np.linspace(0, np.pi / 2, n)).astype(np.float32) ** 2
        a[:n] *= r
        a[-n:] *= r[::-1]
    return a


def _resample(a: np.ndarray, sr: int, target: int) -> np.ndarray:
    n = int(round(len(a) * target / sr))
    return np.interp(np.linspace(0, len(a) - 1, n), np.arange(len(a)), a).astype(np.float32)


def make_engine(kind: str | None = None):
    """kind: 'hangry' | 'local' | None (auto: hangry if KOKOROTTS_URL is set and healthy, else local)."""
    url = os.environ.get('KOKOROTTS_URL', '').strip()
    if kind in (None, 'auto', 'hangry') and url:
        eng = HangryKokoro(url, os.environ.get('KOKOROTTS_API_KEY'))
        if kind == 'hangry' or eng.healthy():
            return eng
        log.warning('KOKOROTTS_URL set but server not healthy; falling back to local engine')
    if kind == 'hangry':
        raise RuntimeError('engine "hangry" requested but KOKOROTTS_URL is not set')
    d = os.environ.get('KOKORO_DIR', os.path.join(os.path.dirname(__file__), '..', '.kokoro'))
    return LocalKokoro(os.path.join(d, 'kokoro-v1.0.onnx'), os.path.join(d, 'voices-v1.0.bin'))
