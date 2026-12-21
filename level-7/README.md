# Data card: Level 7 (data engineering for AI)

Everything in this folder is **synthetic**, made for the Data Engineering Workbook on 21 and 22 December 2026. Tamarind Bank is a fictional bank and its policies are not the rules of any real bank or regulator. The provider "Saaral", its models (`saaral-lite`, `saaral-pro`, `saaral-embed`) and their prices are made up. No RBI text is here: the RBI's website terms don't allow republishing it chunked or embedded (see the project page "A versioned RAG index of RBI Master Directions").

**Licence**: the data is CC BY-NC-SA 4.0 and the Python modules are MIT, as the workbook's licence page sets out for datasets and code the workbook makes itself.

**How it was made**: `build_data.py` writes every data file here from the code in it, with fixed seeds, using only Python's standard library; run `python3 build_data.py` in this folder and you get the same files. `make_usage_log.py` is not used by any page; learners run it on their laptops for the LLM usage project.

## Files

| File | Used in | What it is |
|---|---|---|
| `toy_embed.py` | 7.1, 7.3, 7.5 | The toy embedding model, `toy-embed-1` and `toy-embed-2`: a hand-written synonym list maps words to 30 ideas, each with its own position in a list of 48 numbers; other words are hashed into the last 18 positions; the list is scaled to length 1 and rounded to 4 decimals. Not a real model. |
| `extract.py` | 7.2 | Text extraction for the policy pages, with Python's `html.parser`: keeps the title, headings and paragraphs inside `<main>`, squashes whitespace. |
| `mock_api.py` | 7.3 | A mock embedding API: at most 8 texts and 1,000 tokens a call, one token per 4 characters rounded up, a simulated clock, planted 429s (calls 2 and 3) and a 500 (call 5) in its "busy" mode, and a way to stop a run after N calls. Vectors come from `toy_embed.py`. |
| `fetches/<day>/<doc_id>.html` | 7.2 | Seven days (2 to 8 Nov 2026) of Tamarind Bank's policy pages as a crawler saved them: 6 pages on day 1, `debit-cards` revised on 3 Nov, `transfer-limits` added on 4 Nov, `complaints` re-wrapped (same words, different HTML) on 5 Nov, `lockers` withdrawn on 6 Nov, `failed-transfers` revised on 7 Nov. Every page's footer carries that day's date. 44 files, about 45 KB. |
| `kb_chunks.json` | 7.1 | The 22 chunks of day 1's pages (one per section), with `toy-embed-1` vectors. |
| `kb_questions.json` | 7.1 | Six questions with `toy-embed-1` vectors; question `q6` (a home loan) has no answer in the pages, on purpose. |
| `week_chunks.json` | 7.3 | The 33 chunks session 7.2's pipeline makes over the week, with the day each first appears and the SHA-256 of its text. |
| `index_sections.json`, `index_windows.json` | 7.5 | The current pages at the end of the week, chunked by section (22 chunks) and in 24-word windows overlapping by 6 (38 chunks), with `toy-embed-1` vectors. |
| `spans.jsonl` | 7.4 | 1,443 spans from 1 to 30 Nov 2026 for a fictional assistant with three features, shaped like OpenTelemetry's GenAI semantic conventions v0.1.0 and flattened to one JSON object per span (attributes as a plain object). About 630 KB. |
| `prices.csv` | 7.4 | Synthetic prices per million tokens for the fictional models, with `valid_from` and `valid_to` (exclusive; empty while current). `saaral-pro`'s price rises on 16 Nov 2026. |
| `make_usage_log.py` | LLM usage project | Writes a bigger month of spans (about 55,000 with its defaults, 25 MB), the price table, and the provider's daily cost report, for the learner's laptop. |
| `build_data.py` | none | Rebuilds every file above except `make_usage_log.py`. |

## What's odd about it, on purpose

- **`spans.jsonl`**: spans from 1 to 5 Nov carry the deprecated `gen_ai.system` instead of `gen_ai.provider.name`. Retried calls appear as extra chat spans, the failed ones with `error.type`. Two bad days are planted: 17 Nov, when `saaral-lite` is about 3.2 times slower and every fourth call fails; and 26 Nov, when every second `saaral-pro` call fails. A small random error rate (0.4%) runs everywhere else. Times are in UTC; the app's requests run from 08:00 to 22:00 IST, so no request crosses midnight UTC.
- **`fetches/`**: raw page bytes change every day (the footer's date), so hashing bytes classifies every page as changed. Hash the extracted text.
- **`make_usage_log.py`'s output**: at least one day's spans and the provider's report don't agree beyond a small tolerance, and the reason is in the data. Finding it is the project's last milestone, so this card doesn't say which day.
- **Toy vectors**: they place texts close when they share words or listed synonyms, not because they learned meaning. Hash collisions in the last 18 positions add a little noise, as real models have errors of their own.
