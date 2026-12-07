# Behind: voiceover direction and QC

## Identity (do not change)
Narrator: ElevenLabs **George** `JBFqnCBsd6RMkjVDRZzb` (British, mature, "narrative_story").
The model that produced every published Behind video is `eleven_multilingual_v2` with the voice defaults.

## What the API reports (6 Dec 2026, `GET /v1/models`, `GET /v1/voices/{id}`)
The official docs site (elevenlabs.io) is not reachable from this environment, so these facts come from the live API, not the docs.
| Model | style | speaker boost | max chars | Notes |
|---|---|---|---|---|
| eleven_multilingual_v2 | yes | yes | 10,000 | George's high-quality base model; supports previous_text/next_text stitching |
| eleven_v3 | no | no | 5,000 | audio-tag model; not in George's high-quality list |
| eleven_v4 | no | no | 100,000 | not in George's high-quality list |
George's `high_quality_base_model_ids`: turbo_v2, flash_v2, turbo_v2_5, multilingual_v2, flash_v2_5.
Audio tags (`[pause]`, `[thoughtful]`…) belong to the v3/v4 family. SSML `<break>` tags are not used, because they would also leak into the caption alignment. Pauses are inserted as real silence instead (exact length, captions unaffected).

## A/B test with George (same 380-character passage, 6 Dec 2026)
| Variant | Model / settings | wpm | sentence pause | pitch range | median F0 | timbre corr. vs legacy | Verdict |
|---|---|---|---|---|---|---|---|
| A legacy | multilingual_v2, defaults, one request | 149 | 0.56 s | 8.9 st | 120 Hz | 1.000 | baseline |
| B behind_v2 | multilingual_v2, stab 0.42, sim 0.80, style 0.10, speed 0.96, paragraph requests + stitching | 145 | 0.61 s (more varied) | 9.1 st | 126 Hz | 0.987 | **adopted** |
| C v4 | eleven_v4, same structure | 134 | 0.30 s, 3 run-on sentences | 13.8 st | 136 Hz | 0.965 | rejected: George drifts about 2 semitones higher |

The numbers show B is a **moderate** improvement in delivery, not a different voice. The larger gains come from structure:
1. **Paragraph-level requests with stitching:** intonation resets at sensible places, and each paragraph lands on a falling cadence.
2. **Designed pauses:** 0.42 s between paragraphs, 0.9 s beat after a reveal (`//`), and at least 0.30 s between sentences (repaired in post where the model ran sentences together).
3. **Writing for the ear** (style guide §6): shorter sentences, spoken dates, no parentheses.
4. **Loudness consistency:** every chunk at -18 LUFS before the final -14 LUFS mix (legacy chunks came out at about -23.5).

Hook of the Nixon episode with behind_v2: 171 wpm, sentence pauses 0.34–0.90 s, pitch range 9.7 st, QC 10/10.

**Not verified by ear:** the metrics measure pace, pauses, pitch movement and timbre, not how it *feels*. Listen to `A/B/C` samples before locking the profile (see the report of 6 Dec).

## Pronunciation
`config/pronunciation.json` keeps candidate respellings inactive by default. A name is activated only after a check shows the default reading is wrong. The respelling goes to TTS only; captions keep the real spelling (`voice.unmap_alignment`).
The automatic check (speech-to-text round trip) is wired in `voice_qc.stt_roundtrip`, but it is **not available yet**: the ElevenLabs key lacks `speech_to_text`, and model hosts for local Whisper are blocked. Until then: listen to the first occurrence of each foreign name.

## QC thresholds (`voice_qc.py`, warnings only)
125–175 wpm · no sentence join under 0.18 s · no dead air over 1.6 s · at most 1 pause over 0.45 s inside a sentence · pitch range at least 6 semitones · loudness spread between chunks at most 2 LU · true peak at most -1 dBFS.

## Repeatable process per episode
1. `lint` the script (sentence length, markup). 2. Check the budget: `voice.remaining_characters()`. The guard refuses jobs that do not fit.
3. `voice <slug>` → `qc/voice.json`. 4. Fix flagged chunks (rewrite text first; regenerate only that chunk with `--only`).
5. Listen to the hook and the climax. 6. `--into ../production/<slug>`, which backs up the old audio first.

## Budget
Starter plan: 40,000 characters a month. A 9-minute episode is about 6,500–7,500 characters. The A/B test used about 1,050; the Nixon hook used about 450.
Cached requests cost nothing (`~/.cache/behind_tts`). Never regenerate a whole episode to fix one chunk.

## Update 7 Dec 2026: raw v4 profile (active)
After the first full episode, the editor judged the `behind_v2` narration artificial. A listening test of six versions of the same
paragraph (`episodes/nixon-gold-window/voice_test/`) chose **D: George on `eleven_v4`, model default settings**.
- Profile `behind_v4_raw` (`voice.narrate_raw`, default in the CLI): one request per chunk with previous/next text for intonation,
  no inserted pauses, no gap repair, `//` beats ignored; loudness normalised only.
- `behind_v2` is retired: its fixed pauses made the rhythm mechanical.
- voice QC now measures pauses from the audio, because v4 alignments stretch word end times across pauses (start times are accurate,
  so captions stay in sync).
