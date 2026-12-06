# Behind: investigative research standards and data acquisition

## Choosing the subject: specific, not broad
A Behind topic is **one decision, by named people, on a date, with consequences**. "The dollar" is a subject. "Connally pitches the end of gold convertibility on 2 August 1971" is a story.
Scout for: decisions taken in small rooms; conflicts of interest between allies; mechanisms most viewers use but never saw built (reserve currencies, oil pricing, shipping insurance); a famous story whose documents say something different.

## The nine questions (dossier headings, scored by `research.py`)
What exactly happened · Who were the main actors · What did each actor want · Competing interests · Chronology · Hidden mechanisms · Consequences · Disputed or uncertain · Most compelling underexplored angle.
Each answer is at least 25 words, and every statement cites claim IDs.

## Sources
| Class | Type | Limit |
|---|---|---|
| A | Primary/official records: speeches, FRUS, CIA Reading Room, national archives, Hansard, presidential libraries, official statistics | unlimited |
| B | Peer-reviewed / university press / NBER | unlimited |
| C | Reputable secondary: institutional essays, major news | **news: at most 5 publishers per episode** (enforced) |
| D | Wikipedia, popular explainers, YouTube | leads only, never cited on screen |

- Pick the ≤5 news publishers per episode for relevance, credibility and original reporting (for example, a wire service for the event and a newspaper of record from the country involved).
- **Independence:** syndicated wire copy counts once (`origin` field; "Reuters/AP/AFP" detected automatically).
- **Key and disputed claims need 2 independent sources.** Single-source claims may be used only when attributed on screen ("according to the White House tapes").
- Every source records URL, publication date, access date and verification status: FULL (read in full) · SE (search extract) · MS (several sources agree) · NV (not verified, never on screen).
- Quotations: FULL only. Never invent quotes, numbers or details.
- Separate claim types: `fact`, `interpretation`, `disputed`.

## Data acquisition: what we use and why (evaluated 6 Dec 2026)
| Method | Verdict | Used for |
|---|---|---|
| 1. Direct HTTP (`fetch.fetch`) | **Default.** Worked for 100% of the Nixon episode's sources (American Presidency Project, Office of the Historian / FRUS, Federal Reserve History, NBER). | Static archives, government sites |
| 2. HTML parsing (stdlib, in `fetch.parse_html`) | **Default**, no extra dependency; extracts text, title and publish date | Same |
| 3. Official APIs | **Yes**: Commons, Wikipedia (leads), Internet Archive, LoC, Federal Register, GDELT (news discovery for 2015+) | Images, metadata, finding coverage |
| 4. Firecrawl | **Optional**, only if `FIRECRAWL_API_KEY` is set. It runs only for JS-heavy pages that come back nearly empty. Not needed so far. | JS-rendered archives |
| 5. Browserless | **Optional** fallback, used only if `BROWSERLESS_TOKEN` is set | Pages needing a real browser |
| 6. Apify / RapidAPI | **Not adopted**: no source in this workflow needs a third-party scraper; extra cost and terms risk | none |

Rules built into `fetch.py`: robots.txt is checked before every request (it correctly skipped the FRUS search page). Paywalls, logins and CAPTCHAs are detected and **never bypassed**. 401/403/451 responses are not escalated. 429/503 responses get polite backoff that honours Retry-After. Every page is cached for 30 days, and every attempt goes into the access log.
Known host limits in this environment: Wikimedia upload servers throttle; use the standard 1280 px thumbnails. elevenlabs.io docs, HuggingFace and GitHub raw are blocked.

## Per-episode procedure (reusable)
1. `new <slug>` → fill `dossier.md` headings as questions first.
2. Primary sweep: speeches/records → FRUS/archives → official statistics. Register each with `Dossier.add_source`.
3. Academic sweep (SciSpace/Elicit connectors, NBER, university presses) for the debate.
4. News (≤5 publishers) for contemporary reaction and details missing from the records.
5. Log claims; run `research <slug>` until depth ≥ 8 and every key claim is verified, or attributed and marked.
6. Write the angle last, from what the documents show (the Nixon angle came from FRUS doc 164, which was found during research and not planned in advance).
