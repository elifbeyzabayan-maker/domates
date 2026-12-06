# Behind Studio: production system v2 (isolated modules)

New research, script, voice, thumbnail and QC modules for **Behind the Event**, built **beside** the working pipeline.
Nothing in `production/` or `research/` was modified. Every new step has a fallback to the legacy path.

## 1. Map of the existing system (as found, 6 Dec 2026)

| Branch | What it is | Status |
|---|---|---|
| `claude/behind-event-research-m5yvxp` | **Behind the Event**: research workspace + `production/did-oil-kill-the-ussr` (Python/PIL renderer, ElevenLabs narration, Commons images) | Live production line. **Untouched.** This branch builds on top of it. |
| `ccr-2dd8d8bd-xmmkao` | "Hidden Systems" / Kanal 1–3: Remotion (TypeScript) pipeline, other voices (Brian, Chris, Daniel) | Separate channels. Untouched. |
| `claude/topic-discovery-audit-3k6xlv` | Turkish-language channel pipeline (`make_video.py`) | Separate. Untouched. |

**Behind production path (preserved):**
`research/<event>/research_report.md` → `production/<slug>/script.md` (`## [chunk]` blocks) → ElevenLabs
`/v1/text-to-speech/{voice}/with-timestamps` per chunk → `build/audio/<chunk>.mp3+.json` → `tools/render.py`
(PIL frames: Ken Burns, cards, charts, captions from alignment; ffmpeg mux, -14 LUFS) → `tools/thumbnail.py` → `youtube_package.md`.

**Narrator (fixed identity):** ElevenLabs **George** `JBFqnCBsd6RMkjVDRZzb`, model `eleven_multilingual_v2`, voice
defaults (stability 0.5, similarity 0.75, style 0, speaker boost on, speed 1.0). Recovered from the producing session; it was not
recorded in the repo. Now recorded in `config/voice_profiles.json` → `legacy`.

**Preserved as is:** image selection (Commons/PD), scene assembly, shot types, transitions, captions, mux and loudness.

**Fragilities found (not fixed in production, isolated here):**
- `render.py` hard-codes `InterDisplay-*.otf`; containers that only ship `Inter-*.otf` cannot render. The new modules use a font resolver with fallbacks.
- The TTS step was never committed (ad-hoc in-session code). Now it is `behind_studio/voice.py` with a `legacy` profile that reproduces it exactly.
- Wikimedia 429s came from non-standard thumbnail widths (1920 px). `fetch.py` now requests the standard 1280 px step and backs off.
- ElevenLabs Starter plan: 40k characters/month, about 10.4k left on 6 Dec. The budget guard in `voice.py` refuses to start a job that would run out mid-episode.

## 2. Architecture

```
studio/
  behind_studio/
    fetch.py       acquisition ladder: HTTP → HTML parse → official APIs → Firecrawl → Browserless (robots.txt, cache, access log)
    research.py    source register (≤5 news publishers), claim ledger, independence check, 9-question dossier scoring
    script.py      script parser + storytelling linter (AI-phrase list, rhythm, repetition, sourcing, CTA placement)
    cta.py         non-repeating subscribe lines per episode (config/cta_variants.json)
    voice.py       George narration: paragraph requests + stitching, exact pauses, sentence-gap repair, lexicon, budget guard, cache, legacy fallback
    voice_qc.py    pace, pause shape, pitch range (monotony), loudness, peaks, optional STT pronunciation check
    thumbnail.py   design system: archive duotone, one red signal, BEHIND tab; concepts `decision` and `faultline`
    thumb_qc.py    mobile cap height, contrast, red share, source resolution/halftone, distinctiveness (dHash)
    brand.py       subtle subscribe identifier overlaid at the CTA moment (renderer untouched)
    review.py      final self-review: the ten questions → SHIP / SHIP_WITH_WARNINGS / FIX_FIRST + qc_log learning loop
    __main__.py    CLI
  config/          voice_profiles.json · pronunciation.json · cta_variants.json
  docs/            editorial style guide · thumbnail design system · voice direction · research standards · templates
  episodes/<slug>/ research/ (dossier, sources, claims) · script.md · thumbnail.json · qc/ · review.md
  logs/            qc_log.jsonl · cta_history.json · thumbnail_hashes.json
  tests/           unit tests (no network, no credits)
.claude/skills/    investigative-research · documentary-storytelling · thumbnail-design · voiceover-direction
```

## 3. Running an episode

```bash
cd studio
python3 -m behind_studio new <slug> "<title>"     # scaffold
#  research: fill research/dossier.md, add sources/claims (see .claude/skills/investigative-research)
python3 -m behind_studio research <slug>          # depth + reliability score
python3 -m behind_studio cta <slug> "<mechanism>" # subscribe lines
python3 -m behind_studio lint <slug>              # storytelling QC
python3 -m behind_studio voice <slug> --into ../production/<slug>   # narration into the legacy renderer's input (backs up first)
python3 ../production/<slug>/tools/render.py      # existing renderer, unchanged
python3 -m behind_studio brand ../production/<slug> ../production/<slug>/out/<file>.mp4 "<first words of CTA>"
python3 -m behind_studio thumbnail <slug> --legacy ../production/<slug>
python3 -m behind_studio review <slug>            # self-review; writes review.md
python3 -m behind_studio lessons                  # recurring issues across episodes
```

## 4. Continuity and fallback rules
- New modules write to `studio/episodes/<slug>/`. They write into `production/` only with `--into`, which first copies the existing `build/audio` to `build/audio.bak-<timestamp>`.
- Voice: any error in the new path for a chunk → that chunk is generated with the `legacy` profile (the exact old call).
- Thumbnail: any error → the episode's own `tools/thumbnail.py` runs.
- QC and review never stop a render or an upload. `FIX_FIRST` means "fix these before shipping if there is time". If there is no time, ship the best version and keep the issues in the log.
- The legacy path still works on its own: deleting `studio/` leaves production exactly as it was.

## 5. Tests
`python3 -m unittest discover -s tests -v`: offline, no credits.

## Performance optimization layer (Dec 2026)

Topic scoring, ≥3 titles × ≥3 thumbnails with pair selection, the A–J pre-render gate, analytics collection (YouTube API or Studio CSV),
performance memory with evidence rules, and per-video optimization reports. Full description: `docs/performance_optimization.md`.

| module | role |
|---|---|
| `topics.py` | 10-criterion topic score, hard gates, PRODUCE / SHARPEN / REJECT (cards in `topics/`) |
| `packaging.py` | title generation + scoring (honesty vs claims), thumbnail concepts, pair scoring, Test & compare set |
| `editorial.py` | first-30-seconds check, structure review (roles, density, transitions, callback), retention engine |
| `gate.py` | pre-render self-review A–J; auto-revises, never blocks |
| `analytics.py` | YouTube Analytics/Data API (OAuth env vars), Studio CSV + retention CSV import |
| `memory.py` | per-video records, baselines, lessons; Wilson/Welch comparisons within one format |
| `report.py` | per-video optimization report, retention mapped onto script sections |

`python3 -m behind_studio produce <slug> --legacy ../production/<slug>` runs research → lint → package → gate → legacy render, with
every optimisation step wrapped so a failure falls back to the existing pipeline.
