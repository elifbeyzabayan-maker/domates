# Research Workflow

> **Default is LIGHT MODE** (editor instruction, 5 Dec 2026): use verified major news sources, confirm important claims in two independent outlets, and deliver 3 short files. See `CLAUDE.md`. The full method below is **deep mode**, used only on request.

The working method of the Behind the Event Research Department. It applies to every documentary folder under `research/`.

---

## 1. Source hierarchy (search in this order)

| Rank | Source type | Typical locations | Class |
|---|---|---|---|
| 1 | Primary historical documents | Treaties, communiqués, laws, speeches, letters | A |
| 2 | Government archives | FRUS (history.state.gov), national archives, presidential libraries, Hansard | A |
| 3 | Declassified documents | CIA FOIA Reading Room, National Security Archive | A |
| 4 | Peer-reviewed journal articles | JSTOR, Cambridge Core, Oxford Academic, NBER, AER | B |
| 5 | University-press books | OUP, CUP, Stanford, Harvard, etc. | B |
| 6 | International organisation reports | UN, OECD/IEA, OPEC (institutional bias noted) | A/C |
| 7 | Official statistics and datasets | EIA, IEA, IMF, national statistics offices | A |
| 8 | Contemporary newspaper archives | Newspaper archives, wire services, Papers Past | A (as record of reporting) / C |
| 9 | Verified interviews, oral histories, memoirs | ADST, presidential library oral histories, broadcaster archives | A (with self-interest noted) |
| — | Encyclopaedias, Wikipedia, popular explainers | Used **only to find leads** | D |
| — | YouTube and existing documentaries | Phase E only | not evidence |

## 2. Verification status (recorded for every claim)

Recording how each claim was checked is as important as its source class.

| Code | Meaning |
|---|---|
| **FULL** | The researcher read the full original document |
| **SE** | Seen only in a search-engine extract of the cited page |
| **MS** | Consistent across several independent extracts or sources |
| **NV** | Not verified; background knowledge only. Treat as class D. |

**Rule:** Nothing reaches the screen at SE or NV status. Quotations require FULL status.

## 3. Phases

| Phase | Name | Output files | Gate |
|---|---|---|---|
| A | Research Discovery | 01, 02 (draft), 06 (open hypotheses) | Central questions, actors, context and source map defined; **no thesis** |
| B | Primary Source Investigation | 03, 09, sources/ | Key documents read in full (FULL status) |
| C | Academic Research | 04 | Debates mapped; disagreements documented |
| D | Human Story Investigation | 05 | Named individuals with original sources |
| E | Existing Coverage | 07 | Only after A–D |
| F | Thesis Development | 08, 10 | ≥3 angles; recommendation; editorial approval |

Each phase ends with a **status report** covering what was completed, what remains uncertain, and what to investigate next.

## 4. Evidence ledger rules
- One row per important claim, with a stable ID (C01, C02, …) that never gets reused.
- Required fields: claim, type (fact / interpretation / hypothesis), source title, URL, date, page or section, class, confidence, verification status, contradictory evidence.
- Disputed major claims: at least two independent sources.
- Flag correlation-vs-causation risks explicitly.

## 5. Access log
Each project keeps `sources/access_log.md`. It records which databases and hosts were reachable, what was blocked, and why. This makes any limitation visible to the editor.

## 6. Tools in this environment
- **Web search:** available. Returns titles, URLs and text extracts (SE level).
- **Direct document retrieval:** see the project's access log. It may require network allow-listing **and** session permission.
- **Academic search connectors** (SciSpace, Elicit): available for literature discovery.
