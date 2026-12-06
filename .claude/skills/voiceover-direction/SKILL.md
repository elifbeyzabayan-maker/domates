---
name: voiceover-direction
description: Generate and quality-check Behind the Event narration with the fixed narrator (ElevenLabs George) using the behind_v2 profile - budget check, paragraph-level stitched requests, exact pauses, pronunciation lexicon, objective voice QC and safe hand-off to the legacy renderer. Use for any narration, re-voicing, pronunciation or voice-quality task on Behind.
---

# Voiceover direction (Behind)

Read `studio/docs/voice_direction.md`. Never change the voice ID; only delivery settings in `config/voice_profiles.json`.

1. Lint the script first: long sentences and missing markup cost more than any setting.
2. Check the budget: `python3 -c "from behind_studio import voice; print(voice.remaining_characters())"` (run in `studio/`). Never spend the characters the schedule needs. Cached text costs nothing.
3. `python3 -m behind_studio voice <slug>` (or `--only chunk1,chunk2` to fix single chunks).
4. Read `qc/voice.json`. Rewrite the text for flagged chunks before touching settings. Listen to the hook, the climax and every foreign name.
5. Pronunciation: if a name is wrong, activate its respelling in `config/pronunciation.json` (lowercase syllables) and regenerate only that chunk.
6. Hand off: `--into ../production/<slug>` (backs up the old `build/audio` automatically), then run the unchanged `tools/render.py`.
7. If the new path fails, `voice.py` falls back to the `legacy` profile automatically. Production never waits on voice experiments.
