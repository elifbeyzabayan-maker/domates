# Behind: thumbnail design system

## What the genre does, and where Behind stands
Successful history and geopolitics channels package in recognisable ways. Map-first explainers use flat colour maps with one highlighted region. Personality-led channels put the presenter's reacting face beside a place. Long-form essay channels use dark, painterly single scenes with little or no text. Mass-market history uses saturated colour, big white text, arrows and circles.
Behind avoids the last pattern completely. It owns a look none of these use: **the archive file**. A real archival photograph, treated as a monochrome document, with one red mark on it, like an investigator's annotation. This also fits the content: every episode starts from documents.
*(This genre analysis comes from general knowledge of the category, not a measured study. Validate it with your own CTR data. See "Testing" below.)*

## Fixed identity (the same on every thumbnail)
| Element | Rule |
|---|---|
| Image | Real archival photo of a real person or place. Warm ink-to-paper duotone + light grain. **No colour photos, no AI faces.** |
| Signal red `#CE221C` | Exactly **one** red element: a file label (date), a fault line, or a marker underline. Under 6% of the frame. |
| BEHIND tab | Paper tab, ink text, top-left, fixed size. Never bottom-right, where YouTube's timer sits. |
| Headline | Inter Black, uppercase, **≤ 4 words**, paper colour, soft shadow. Must make sense with the title but not repeat it. |
| File face | JetBrains Mono for dates and numbers: the "document" voice. |
| Ink `#100E0C` / Paper `#ECE4D2` | The only other colours. |

## Concepts (one per episode, chosen by the story)
**A · DECISION** (one actor made one choice). The face is large on the right (62% width), focus on the eyes. A dark text field sits on the left. A red date label sits above a headline of 2–4 words. Use it when the story has a protagonist and a date. Example: Nixon, `15 AUG 1971`, "THE GOLD WINDOW CLOSES".

**B · FAULT LINE** (two forces collide). Two archival images are split by a torn red diagonal. One number or date sits on the seam in the mono face. Optionally a 2–3 word headline sits on an ink band. Use it for conflicts and before/after mechanisms. Example: Yamani | Kremlin, `$27 → $10`, "OIL VS MOSCOW".

Per-episode variation comes from the photo, the crop, the seam angle, the number and the words. `thumb_qc` measures distinctiveness against all earlier thumbnails, so a near-repeat is flagged.

## Title–thumbnail relationship
The title asks or states. The thumbnail shows the evidence or the person, and adds the one fact the title leaves out.
- Title: *The Weekend the Diplomats Weren't Invited* · Thumbnail: Nixon + `15 AUG 1971` + "THE GOLD WINDOW CLOSES".
- Never repeat the title's words. Never promise what the video does not show. The headline must be supported by a verified claim.

## Automatic checks (`thumb_qc.py`)
Headline ≤ 4 words · headline cap height ≥ 9 px at 246×138 (mobile) · contrast ≥ 4.5:1 · red share 0.2–6% · source upscaled no more than 1.6× · halftone-scan warning · perceptual-hash distance ≥ 22 from earlier thumbnails.

## Test results (6 Dec 2026, rendered in this environment)
| Test | Score | Verdict |
|---|---|---|
| Nixon · DECISION | 10 | Strong: clear focal face, readable at mobile size. |
| Yamani · DECISION | 8.5 | Flagged: the source is a halftone print scan. Find a better photo before using it. |
| Yamani/Kremlin · FAULT LINE | 8.5 | v1 failed (illegible headline on a pale background). Fixed with an ink band and darker tones. The same source warning applies. |
Samples: `docs/thumbnail_samples/`.

## Testing
Make both concepts for each episode (`thumbnail.json` holds a list). Upload the stronger one, and use YouTube's "Test & compare" when available. Record CTR per concept in `logs/` so the system learns which concept fits which story type.
