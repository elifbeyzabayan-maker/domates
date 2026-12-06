---
name: investigative-research
description: Research one Behind the Event documentary episode - find a specific decision/event angle, collect primary sources through the cheap-first acquisition ladder, build the claim ledger and the nine-question dossier, and score it. Use when starting or deepening research for a Behind episode, checking sources, or verifying a claim before it goes into a script.
---

# Investigative research (Behind)

Standards: `studio/docs/research_standards.md`. Code: `studio/behind_studio/{fetch,research}.py`.

1. **Narrow the topic** to one decision by named people on a date. Write the working question in one line.
2. `cd studio && python3 -m behind_studio new <slug> "<title>"`.
3. **Collect, cheapest first.** Use `fetch.fetch(url, log=...)` for pages and `fetch.api_*` for Commons, Internet Archive, LoC, Federal Register and GDELT. Order: primary records (speeches, FRUS `fetch.frus_url`, CIA Reading Room, archives) → academic (SciSpace/Elicit connectors, NBER) → at most 5 news publishers. Never bypass robots.txt, paywalls, logins or CAPTCHAs. If a page is blocked, record that and find another source.
4. **Register** each source with `Dossier.add_source(...)`: kind, class A–D, published date, access date, verification FULL/SE/MS/NV. Mark wire copies with `origin`.
5. **Log claims** with `add_claim(text, [source ids], type, key)`. Key and disputed claims need 2 independent sources. Quotes only from FULL-read sources.
6. **Write `research/dossier.md`**: answer all nine headings, each statement citing `C##`.
7. `python3 -m behind_studio research <slug>`. Iterate until depth ≥ 8, no weak key claims, and at least one disputed point recorded.
8. Choose the angle last, from what the documents show. Look for the detail most retellings miss.

Output: `episodes/<slug>/research/{dossier.md,sources.json,claims.json}` and `qc/research.json`. Never invent quotations, numbers, sources or URLs.
