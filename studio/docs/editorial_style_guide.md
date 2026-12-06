# Behind: editorial style guide

**The Behind voice:** a well-informed person telling you what happened in the room, using the documents.
It is calm, specific and dry. The drama comes from facts arriving in the right order, not from adjectives.
Every episode answers one question: *who decided, what did they want, and what did it cost someone else?*

## 1. Story shape (8–10 min, ~1,150–1,450 words)

| Part | Share | Job |
|---|---|---|
| Hook | ~8% | One concrete moment: date, place, person, decision. State the stake and the contradiction. No preamble. |
| Act 1: the promise / the system | ~20% | The mechanism, explained through one example. End with a reason to care. **Mid CTA goes here.** |
| Act 2: the actors | ~30% | Two or three named people, each with an interest. Reveal documents in order. |
| Climax (`!climax`) | ~15% | The decision or turning point, with evidence. A `//` beat after the key line. |
| Act 3: consequences + dispute | ~20% | What happened next, and what historians still argue about. Name what we could not verify. |
| Outro | ~7% | A consequence that is still true today, said as a statement. Outro CTA. |

## 2. Rules
1. **Open on a moment, not a topic.** "On Friday the thirteenth of August, 1971, a small group of men flew to Camp David…", not "The history of the dollar is…".
2. **People before abstractions.** Every mechanism enters the story through someone who wanted something.
3. **Reveal in the order of the documents.** Keep the strongest primary detail (a tape, a memo, a diary) for the turning point.
4. **One idea per sentence.** Mix short punches (3–6 words) with explanatory sentences (15–25). Over 32 words is too long to narrate.
5. **Numbers do the dramatic work.** Use one number per point, rounded the way a person would say it, and only from a verified claim.
6. **Quote only what was read in full** (verification FULL). Paraphrase everything else and attribute it: "according to the White House tapes".
7. **Name the uncertainty.** One honest sentence ("We could not confirm that, so we are leaving it out") builds more trust than hedging every line.
8. **End with a consequence**, not a summary or a question.
9. **At most 3 questions per script.** One central question, asked once in the hook and answered at the end.
10. **Every figure and every key fact carries a `[C##]` claim reference** in the script source.

## 3. Banned (automatically flagged by `script.py`)
Stock phrases: *in this video, let's dive in, little did they know, sent shockwaves, changed the world forever, the rest is history, a pivotal moment, here's the key, the answer is stranger than, this is where the story takes a turn, plot twist, buckle up, a tapestry of, testament to, unravel, only time will tell, the untold story, you won't believe…*
Crutches: more than ~4% of sentences starting with *So / Now*; repeated 4-word phrases; empty intensifiers (*shocking, massive, forever*).
Textbook openers: *Throughout history…, For centuries…, Imagine a world…, Have you ever wondered…, Welcome back…*
The list grows: every new tell found in review goes into `BANNED` in `behind_studio/script.py`.

## 4. Before / after (from the real scripts)

| Generic (old) | Behind (new) |
|---|---|
| "So, did a barrel of oil bring down an empire? The answer is stranger than either side admits." | "Two days later, the dollar was no longer backed by gold. It still isn't." |
| "And here's the key. The Soviet ruble was worthless outside…" | "A country that prints the world's reserve currency has to keep sending it abroad. The more it sends, the less anyone believes the promise behind it." |
| "This is where the story usually takes a turn." | "Not at Camp David. Eleven days before it. //" |

## 5. Subscribe CTA
- One spoken mid-video CTA at 20–45% (end of Act 1), never in the `!climax` chunk, plus an optional outro line.
- Lines come from `config/cta_variants.json` via `python3 -m behind_studio cta <slug> "<mechanism>"`. Variants rotate so consecutive episodes never repeat a line.
- Tone: an invitation that names what the channel does ("decisions behind the door"). Never *smash*, *bell* or *like and subscribe*.
- Visual: the BEHIND tab plus a red SUBSCRIBE chip, bottom-left, 4.5 s, silent (`brand.py`).

## 6. Narration markup (read by `voice.py`)
- A new line in a chunk = paragraph = 0.42 s pause and a fresh TTS request (with stitching).
- A line ending in `//` = a 0.9 s beat. Use it after a reveal, at most about once per chunk.
- Write for the ear: spell out dates the way they are said ("the thirteenth of August, 1971"); avoid parentheses and abbreviations; write "percent".
