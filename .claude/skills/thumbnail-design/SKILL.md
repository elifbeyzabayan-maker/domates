---
name: thumbnail-design
description: Design and render Behind the Event YouTube thumbnails with the house design system (archive duotone, one red signal, BEHIND tab, DECISION and FAULT LINE concepts), then run the automatic mobile/contrast/distinctiveness checks. Use when making or reviewing any Behind thumbnail.
---

# Thumbnail design (Behind)

System: `studio/docs/thumbnail_design_system.md`. Code: `studio/behind_studio/{thumbnail,thumb_qc}.py`.

1. Pick the story type: one actor and one choice → `decision`; two forces colliding → `faultline`. Make both when unsure.
2. Find real archival images (public domain/CC) with `fetch.api_commons_search` and record their credits. Prefer originals of at least 1,000 px; avoid halftone print scans and colour photos.
3. Write the copy: headline ≤ 4 words that adds to the title (never repeats it), plus one date or number in the file label or seam. It must be backed by a verified claim. No arrows, circles or fake faces.
4. Fill `episodes/<slug>/thumbnail.json` (a list of specs; see `docs/templates/thumbnail_template.json`). Set `focus` on the eyes.
5. `python3 -m behind_studio thumbnail <slug> --legacy ../production/<slug>`. Open the JPGs and the mobile-size view. Fix every QC issue, and then judge it yourself: would this make someone curious about the specific story?
