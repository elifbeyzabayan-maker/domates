---
name: documentary-storytelling
description: Write or revise a Behind the Event documentary script from a verified research dossier, in the Behind editorial voice, with claim references, a natural subscribe CTA and narration markup, then lint it. Use when drafting, rewriting or reviewing any Behind script.
---

# Documentary storytelling (Behind)

Read `studio/docs/editorial_style_guide.md` first. Template: `studio/docs/templates/script_template.md`.

1. Start from `episodes/<slug>/research/dossier.md` ("Most compelling underexplored angle") and `claims.json`. Use only verified claims, or single-source claims with on-screen attribution.
2. Plan the shape: hook (one concrete moment) → the system → the actors and their interests → `!climax` decision → consequences and what is disputed → consequence-today outro. Aim for 1,150–1,450 words.
3. Get CTA lines: `python3 -m behind_studio cta <slug> "<mechanism>"`. Put the mid CTA (`CTA:` line) at the end of Act 1 (20–45%) and the outro variant at the end. Never put a CTA in the climax.
4. Write for the ear: new line = paragraph pause, `//` = beat after a reveal (rarely), dates as spoken, no parentheses. Add `[C##]` after every factual sentence.
5. `python3 -m behind_studio lint <slug>`. Fix every issue by rewriting, never by deleting checks. The linter catches symptoms; then reread the script and ask the ten review questions yourself.
6. If you find a new generic tell, add it to `BANNED` in `behind_studio/script.py`.

Never invent dialogue, composite characters, quotes or figures.
