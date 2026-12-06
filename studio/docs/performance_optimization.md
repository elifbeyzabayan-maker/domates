# Performance optimization layer

An upgrade to the Behind pipeline, not a rebuild. Every step below runs *around* the existing production
(`production/<slug>/tools/render.py`) and none can stop it: each is wrapped (`produce` uses `_safe`), the gate
never blocks, and a missing input becomes `NOT_CHECKED` instead of an error.

## Baseline (editor-supplied, 6 Dec 2026, channel level)

| format | figure | value |
|---|---|---|
| long | impressions CTR | 0.8% |
| long | average view duration | 1:34 (avg. video ~5 min) |
| long | average percentage viewed | ~31.3% |
| short | viewed vs swiped away | ~20% |

Stored in `memory/baseline.json` with `source: manual`. These are channel averages. Per-video data has not been
collected yet, so every explanation in `memory/lessons.jsonl` is marked **hypothesis**.

## Pipeline

```
topics      topics/<slug>.json → score (10 weighted criteria + specificity + hard gates) → PRODUCE / SHARPEN / REJECT
research    (unchanged) research.py + dossier
script      (unchanged) script.md, lint
package     package_brief.json → ≥3 titles × ≥3 thumbnail concepts → pair scores → chosen pair + Test & compare set
prerender   gate A–J → gate.md (PROCEED / REVISE_THEN_RERUN / PROCEED_WITH_FALLBACK)
render      legacy tools/render.py (unchanged), then `brand` adds the subscribe chip at the spoken CTA
publish     register <video_id> --slug … with the production attributes (title_type, thumb, hook, category)
collect     API (if configured) or Studio CSV → memory/videos.json
report      per-video optimization report + hypotheses → memory/lessons.jsonl
compare     group comparisons within one format, evidence rules enforced
```

One command for the pre-render part: `python3 -m behind_studio produce <slug> [--legacy ../production/<slug>]`.

## Topic scoring (`topics.py`)
The criteria and weights are audience interest 12, curiosity 14, relevance 8, storytelling 12, engagement 8, discovery 10,
competition 8, sources 10, thumbnail 9 and hook 9 (they sum to 100). The editor rates each 0–5 with a one-line reason.
- **Specificity** adds or subtracts up to about 8 points: a year, a named actor, a decision verb. Generic framings ("history of", "explained") lose points.
- **Hard gates** force REJECT whatever the score: no central question, no conflict, sources below 2, or curiosity/hook below 2.
- **Measured inputs:** the measured dossier reliability replaces the guessed sources rating. Once at least `MIN_N` videos of a category exist, a performance prior from memory is added; with fewer, it is ignored.
- **Bar:** PRODUCE ≥ 80, SHARPEN 65–79. The bar is deliberately high at the current CTR.

## Titles and thumbnails (`packaging.py`)
- **Titles** are scored on a graded scale, not pass/fail:
  - Points for: specificity, a curiosity gap, a stakes word, 28–50 characters.
  - Penalties for: clickbait wording, more than one ALL-CAPS word, encyclopedic framing, insider jargon (`jargon` in the brief), and words not found in `claims.json` (the honesty check: no promise the video cannot keep).
- **Thumbnails** come in three concepts: `decision` (face plus headline), `faultline` (two actors split by a red seam) and `number` (one struck-through figure plus a portrait strip). They are composed from archive stills, never from video frames. All are checked by `thumb_qc` for mobile cap height, contrast, red share, source resolution and similarity to earlier Behind thumbnails.
- **Pairs** score 0.42 × title + 0.42 × thumbnail + 0.16 × complementarity. A pair loses points if the thumbnail repeats the title and gains if it adds the date or number, or if the image concept fits the title type.
- **YouTube Test & compare:** `package.json → test_and_compare` holds the best title with its three thumbnails. Uploading them is manual in YouTube Studio; we found no public API for it. After the test, record the winner with `register <id> --thumb <concept>`, so memory learns which concepts win.

## Pre-render gate (`gate.py`)
The gate checks A topic, B research, C hook (first 30 s), D structure, E title, F thumbnail, G retention, H visual-story alignment, I pacing, and J ending + CTA (in the script and in the narration audio).
- **Statuses:** `PASS`, `AUTO_REVISED` (e.g. a weak chosen pair is swapped for the best pair that clears 7/10, and the change is logged in `package.json → revisions`), `NEEDS_REVISION` (with a concrete fix) and `NOT_CHECKED`.
- **Decisions:** first failure → `REVISE_THEN_RERUN`. The second attempt, or a run with `--deadline`, → `PROCEED_WITH_FALLBACK`: the best version renders, and the open items stay in `qc/gate_history.jsonl` for the post-publish report.

## Analytics
### Option 1: YouTube Analytics API (free; needs OAuth once)
1. In Google Cloud, create a project and enable **YouTube Analytics API** and **YouTube Data API v3**. Create an OAuth client (type "Desktop").
2. Authorise once with the channel owner's account for the scopes `yt-analytics.readonly` and `youtube.readonly`, and keep the refresh token.
3. Set `YT_CLIENT_ID`, `YT_CLIENT_SECRET` and `YT_REFRESH_TOKEN` (optionally `YT_CHANNEL_ID`) in the environment. Never commit them.
4. Run `python3 -m behind_studio collect <video_id> …`. This fetches views, AVD, APV, subscribers, engagement, impressions/CTR (when the API returns them), the retention curve with 30-second retention, and traffic sources.

Without credentials the command prints what is missing and stores nothing. Nothing is estimated.

### Option 2: YouTube Studio CSV (works today, no setup)
Go to Studio → Analytics → Advanced mode, pick the columns, then Export → CSV.
- **Table data:** `import-csv "Table data.csv" --as-of 2026-12-06`. Videos of 60 s or less are stored as Shorts; force the format with `--format`.
- **Retention:** export the audience-retention curve, then run `import-retention <video_id> <file.csv> [--duration S]`.

Shorts "viewed vs swiped away" and returning viewers come from the CSV route.

## Evidence rules (`memory.py`)
- Long-form and Shorts are never compared with each other.
- A group comparison needs at least `MIN_N` (5) videos per group.
- **CTR** is impressions-weighted, with Wilson 90% intervals; a difference counts only when the intervals do not overlap.
- **APV** uses Welch's t, with |t| ≥ 1.83.
- **Single videos** are compared only with the median of at least 3 earlier videos of the same format.
- Everything below these thresholds is "insufficient data". Report explanations are stored as `hypothesis`; only comparisons that pass the rules become `finding`.

## Per-video report (`report.py`)
`report <video_id>` writes `episodes/<slug>/performance_report.md`:
- the production choices;
- the measured values, relative to earlier videos or the baseline;
- what was not collected, and how to get it;
- retention by script section (the curve mapped onto the narration timeline), with the steepest-loss and best-hold sections;
- hypotheses and next actions.
