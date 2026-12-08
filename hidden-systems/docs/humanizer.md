# Narration humanizer — design, evaluation, benchmark

*8 December 2026*

## 1. What was there before

- **TTS:** `cli/commands/voice.ts` called `cli/lib/kokoro.ts`, which called `cli/py/kokoro_narrate.py` once per scene. That script did basic phrase splitting and fixed pauses.
- **Mixing:** `cli/commands/master.ts` mixed music and effects. Its `voiceFx: "natural"` option applied EQ, compression and a short echo.
- **Engines:** the repository had **no Piper**. The engines were Kokoro, ElevenLabs, eSpeak and Fish Audio.

## 2. What was built (smallest viable version)

The new Python package `humanizer/` is independent of the rest of the project. The existing `voice` command uses it through `python -m humanizer.cli narrate`; nothing else in the pipeline changed.

```
script ─► prosody.py ─► narrate.py ─► engines.py ─► postprocess.py ─► qc.py
           plan        group+assemble  hangry SSML |    gentle chain     checks
                                       local onnx
existing WAV ─► align.py (script → silence mapping | optional local ASR) ─► postprocess ─► qc
```

| Module | What it does |
|---|---|
| `prosody.py` | Gives each sentence or "…" fragment a plan: tone (neutral/serious/curious/tense/surprised/reflective), pace 0.88–1.04, pitch offset of at most ±0.5 semitones, at most one emphasis word, pauses before and after, and intonation (fall/rise/suspend/level). Rule-based and deterministic: the same text always gives the same plan. |
| `engines.py` | **Hangry kokoroTTS** (`POST /tts/generate`, `input_type: ssml`): uses `<prosody speed pitch volume>` and `<break>`. Emphasis is done by segmentation: a 70 ms break, then the word slightly slower and louder. **Local kokoro-onnx** is the CPU fallback: same voice, speed and segmentation, but **pitch is not applied** (the model has no clean pitch control, and the code records this instead of faking it). |
| `narrate.py` | Groups sentences, synthesizes each unit, assembles them with the planned pauses (a very quiet room tone, never digital silence), and produces word timings for captions. |
| `postprocess.py` | Clipping check and headroom restore; caps silences at 1.3 s; per-sentence gain of at most ±0.6 dB depending on tone; optional sparse breaths; high-pass, light EQ, de-esser and 2.5:1 compression; two-pass loudness normalization to −16 LUFS with true peak ≤ −1.5 dBTP. **No** pitch shifting, time stretching or reverb. |
| `align.py` | For an existing WAV plus its script, finds sentence boundaries by mapping the plan onto the real pauses. Without a script it uses `faster-whisper`, but only if it's installed and a local model is set in `HUMANIZER_ASR_MODEL`; otherwise it says so and does not guess. |
| `qc.py` | Checks clipping, loudness and true peak, per-segment loudness spread, abrupt cuts and clicks, long silences, unnatural pauses, and voice consistency (median F0 per segment; spectral brightness only on segments ≥ 3 s). Missing or duplicated words are checked only when an ASR transcript is available. |
| `service.py` | FastAPI service: `/health`, `/plan`, `/tts`, `/process` (WAV upload), `/batch` (in the background, with retries), `/files/...`. Optional bearer key. |
| `Dockerfile`, `docker-compose.yml` | CPU service plus a kokoroTTS container; a `gpu` profile runs kokoroTTS on an NVIDIA GPU. |

Every job saves `original.wav` and `processed.wav` separately, along with `plan.json`, `words.json`, `qc.json` and `report.json`. In the project they live at `out/<slug>/voice-jobs/<scene>/`.

### A finding that changed the design

When Kokoro is given one sentence at a time, it speaks the **words themselves about 20 % slower** (35.0 s of speech for the whole paragraph, 42.7 s sentence by sentence). Short fragments such as "February, 1910." were as slow as 0.3–0.6× the normal rate. Pitch also restarts at every sentence. This was most likely part of why the earlier Kokoro version sounded wrong ("yine de olmamış").

The fix in `narrate.py`:
- Consecutive calm sentences (neutral, serious or reflective) are synthesized **together**, up to 35 words.
- Separate requests are used only where the plan needs a boundary: a "…", a question, a short punchline, a tone change, or a planned long pause.
- Fragments that must stay alone get a small speed correction (×1.04–1.08).
- Caption timings inside a group are anchored on the pauses actually present in the audio.

## 3. Evaluating Hangry Labs kokoroTTS

- **License:** the source is Apache-2.0. The Docker image mixes licenses: it includes GPL-3.0 `phonemizer-fork` and eSpeak NG, and LGPL `num2words`. Commercial *use* is allowed; *redistributing* the image means meeting the GPL obligations. Running it for our own production is use, not redistribution. (This is not legal advice.)
- **Model:** the same Kokoro-82M (Apache-2.0) and the same `bm_george` voice, so the voice identity doesn't change.
- **Ran here:** `hangrylabs/kokorotts:v1.0`, pinned by digest, on CPU. The native API and SSML were tested for real.
- **SSML:** `<prosody speed/pitch/tempo/volume>`, `<break>`, `<say-as>`, `<sub>` and `<phoneme>` are supported. Pitch and tempo are server-side post-effects. Because of that, pitch is limited to ±0.5 semitones and tempo is not used.
- **GPU:** the project reports 15.6× realtime on an RTX 5070 Ti. On this machine's 4-vCPU CPU, it ran at a real-time factor of about 0.42–0.46.

## 4. Evaluating Piper + x-vits — result: not usable in production

| Check | Result |
|---|---|
| Is Piper in the repository? | **No.** There is no existing Piper voice in this project to carry over. |
| Can x-vits use a Piper voice directly? | **No.** x-vits is a *training recipe*. It needs an existing Piper/VITS **checkpoint** (.ckpt, not .onnx) plus about 2 hours of recordings of the **same speaker** in LJSpeech format (wavs + metadata). Fine-tuning and prosody training then take roughly 3 hours on one GPU. Exported voices don't run in Piper's own runtime, only in the x-vits runtime. The base checkpoint must use the same phoneme set. |
| Ready-made models | `fdemelo/x-vits` (English, Expresso ex02) is **CC BY-NC 4.0, so commercial use is forbidden.** `fdemelo/x-vits-thorsten-emotional` is CC0 but **German**. There is no English x-vits voice we could use commercially. |
| Licenses | x-vits code: MIT. Old Piper (rhasspy/piper): MIT. The current `piper-tts` 1.9.0 on PyPI is **GPL-3.0-or-later** (OHF-Voice/piper1-gpl). Each Piper voice has its own license on its Hugging Face model card. Hugging Face is closed on this network, so voice licenses **could not be checked**. |
| CPU/GPU | Inference: ONNX on 4 CPU threads at a real-time factor of 0.24–0.60. Training: one GPU (about 1¾ h fine-tune plus about 1 h voice stage on 2 h of data). |
| Decision | **Not run in the benchmark.** A commercially usable English route would be: a CC0 or public-domain dataset (e.g. LJSpeech) plus a Piper checkpoint with a commercial license, trained with x-vits on a GPU. That would also mean a **different voice** (not George), which conflicts with the goal of keeping the voice identity. |

## 5. Benchmark

**Setup:**
- **Text:** the Halley opening, 121 words (scenes o01–b02).
- **Voice and speed:** `bm_george`, base speed 1.0.
- **Hardware:** 4-vCPU Xeon @ 2.1 GHz, no GPU.
- **Files:** `out/TESLIM/ses-denemesi/benchmark/`. The listening MP3s are all loudness-matched to −16 LUFS, so no variant sounds better just by being louder.

| Variant | Duration | Words/min | Compute | RTF | Pauses (count / mean / spread) | Median F0 | F0 range p5–p95 | Loudness / true peak | QC |
|---|---|---|---|---|---|---|---|---|---|
| 1 Original Kokoro (one request) | 43.7 s | 166 | 19.4 s | 0.45 | 21 / 0.38 s / 0.14 | 137.9 Hz | 10.9 st | −25.1 LUFS / −7.6 | warn (loudness only) |
| 2 + prosody plan (SSML) | 55.5 s | 131 | 23.1 s | 0.42 | 29 / 0.42 s / 0.17 | 142.9 Hz | 13.7 st | −24.4 / −7.3 | warn (loudness only) |
| 3 + plan + post-processing | 55.5 s | 131 | 25.5 s | 0.46 | 27 / 0.41 s / 0.16 | 142.9 Hz | 13.6 st | −15.9 / −1.5 | ok |
| 3b same, local CPU engine (no pitch) | 56.5 s | 128 | 18.7 s | 0.33 | 28 / 0.41 s / 0.15 | 143.7 Hz | 13.7 st | −15.9 / −1.5 | ok |
| 4 Piper + x-vits | — | — | — | — | — | — | — | — | not run (§4) |

### By criterion

- **Naturalness:** *I can't measure this; you have to listen.* What the numbers show:
  - Variant 1 is fast (166 wpm) and steady.
  - Variants 2 and 3 are slower (131 wpm, typical of dramatic documentary narration), with more pauses that vary more in length, and a wider pitch range.
  - Whether that sounds natural or "acted" is your call.
- **Intelligibility:** *Not measured.* That would need speech recognition (a word error rate), and the Whisper models are on Hugging Face, which is closed here. The pipeline runs this check automatically once `HUMANIZER_ASR_MODEL` is set.
- **Voice consistency:** same voice (`bm_george`) in all variants.
  - The segmented variants have a median F0 about 0.6 semitones higher (sentence-start pitch resets); grouping reduced this from 1.1 semitones.
  - QC found no voice drift across Halley's 19 scenes.
- **Processing time:** post-processing adds about 3.5 s per minute of audio. On CPU, the local engine is about 25 % faster than the server (no HTTP or ffmpeg post-effect overhead).
- **Infrastructure cost:**
  - Everything runs on CPU, with no API fees.
  - 10 minutes of narration takes about 4.5 minutes of compute on this 4-vCPU machine.
  - With a GPU, kokoroTTS is about 15× realtime by its own report (not tested here; there is no GPU), so the GPU is only worth it for bulk work.
- **Commercial licensing:**
  - Kokoro-82M (Apache-2.0), kokoro-onnx (MIT) and kokoroTTS source (Apache-2.0): ✅
  - kokoroTTS Docker image: GPL/LGPL components inside; fine to use, obligations only if redistributed.
  - x-vits ready-made English voice: ❌ (NC).

**No winner is declared:** the decision should come from listening.

## 6. Known limitations

- I can't listen to the audio myself; every metric above describes the audio, not how natural it sounds.
- **Docker image:** the build test failed in this environment because the Debian package mirror (deb.debian.org) is closed by the network policy. The Python service itself was tested outside Docker, and every endpoint worked.
- **Breaths:** off by default. There is no licensed breath recording, so the generated breath is filtered noise. If it's turned on, it plays at most once every 18 s, only before long sentences, at −36 dB.
- **Pitch:** only applied with the kokoroTTS server, and the pitch post-effect needs its own listening test.
- **Existing audio:** filters cannot fix intonation; the report lists which segments to regenerate (`suggest_regenerate_segments`).

## 7. How to use it

```bash
bash scripts/setup-kokoro.sh                                   # local model + Python environment
docker run -d -p 7860:7860 hangrylabs/kokorotts:v1.0@sha256:5afef5b9f3d779e56248992274d46a66c0715110eb09e47e1332c39951361f24
export KOKOROTTS_URL=http://localhost:7860                     # optional; without it, the local engine is used
npm run hs -- voice <slug>                                     # scenario.voice = {provider: "kokoro", kokoroVoice: "bm_george", humanize: {engine: "auto"}}
.kokoro/venv/bin/python -m humanizer.cli tts --text "…" --out /tmp/x
.kokoro/venv/bin/python -m humanizer.cli process --wav in.wav --script script.txt --out /tmp/y
.kokoro/venv/bin/python -m humanizer.benchmark script.txt out/bench
.kokoro/venv/bin/uvicorn humanizer.service:app --port 8090
.kokoro/venv/bin/python -m pytest humanizer/tests -q
```
