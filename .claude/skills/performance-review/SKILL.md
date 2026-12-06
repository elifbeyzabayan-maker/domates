---
name: performance-review
description: Behind channel packaging and performance loop. Use when choosing a topic, writing titles/thumbnails, running the pre-render gate, importing YouTube analytics (API or Studio CSV), or writing a post-publish optimization report.
---

# Performance review (Behind)

Reference: `studio/docs/performance_optimization.md`. Run commands from `studio/`.

1. **Topic**: write `topics/<slug>.json` (ratings 0-5 with reasons), run `python3 -m behind_studio topics`. Produce only PRODUCE; SHARPEN means find a sharper angle; REJECT means drop.
2. **Package**: write `episodes/<slug>/package_brief.json` with >= 3 editor titles (types: hidden_decision, contradiction, consequence, mechanism, question) and `jargon`. Run `package <slug>`, then LOOK at the three thumbnails at full size and at 246 px. The scores are heuristics: your visual judgement and the honesty rule decide.
3. **Gate**: `prerender <slug> [--legacy ../production/<slug>]`. Fix NEEDS_REVISION items and re-run once. The second run proceeds regardless. Never hold a render for the gate.
4. **After publishing**: `register <video_id> --slug <slug> --format long --title-type … --thumb … --hook … --category …`.
5. **Data**: `collect <id>` if YT_* credentials exist, otherwise ask the editor for a Studio CSV and run `import-csv` / `import-retention`.
6. **Report**: `report <id>`. State facts and hypotheses separately. Never conclude from one video, never compare Shorts with long-form, never fill a missing metric.
