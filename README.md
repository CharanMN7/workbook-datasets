# Workbook datasets

Data for the Data Engineering Workbook on swe.charan.dev: frozen snapshots of public data and the synthetic datasets the workbook makes, each with a data card.

Kept apart from the site's repository because the files are large and will grow, because each dataset carries its own source's licence rather than the course's, and because the workbook, its verification scripts and learners' own projects all read the same copies.

Every folder matches the site: `sql/payments.sql` here is served at `https://swe.charan.dev/workbook/data/sql/payments.sql`.

| Folder | What it is | Source and licence |
|---|---|---|
| `mandi/` | 30 days (19 Nov to 18 Dec 2026) of raw Agmarknet wholesale prices for Andhra Pradesh, Telangana and Karnataka, exactly as data.gov.in's API returned them, plus the script that fetched them | data.gov.in, Government Open Data License - India; see `mandi/README.md` |
| `level-0/` | Practice files for Level 0: a few real mandi rows, synthetic text files in several encodings, a paged practice API | Mandi rows under GODL; the rest synthetic |
| `sql/` | The SQL workbook's databases: a corner shop, UPI-style payments, cab trips (with the scripts that make them) | Synthetic |
| `python/` | The Python workbook's files: a bank statement, messy rows, a practice API | Synthetic, except rows cut from the mandi snapshot (GODL) |
| `level-1/` | Level 1's market-name mapping, a current-day file, planted test files | Derived from the mandi snapshot (GODL) and labelled test files |
| `level-2/` | Level 2's modelling data and project datasets: payment reconciliation, a 3% sample of UCI Online Retail II, synthetic product-analytics events, mandi v2 inputs | Synthetic; the retail sample is CC BY 4.0 (UCI); mandi-derived files GODL |
| `level-3/` | The mandi snapshot as Parquet, and synthetic GitHub-API, bhavcopy and payment-event samples for the projects | Mandi-derived (GODL); the rest synthetic, no NSE data |
| `level-4/` | Planted mandi files, contracts, simulators, and synthetic air-quality, schema and streaming-report files | Synthetic or derived from the mandi snapshot; no Netflix or OpenAQ data |
| `level-5/` | Simulators, a synthetic change stream and usage month, and Cricsheet ball-by-ball data for four IPL 2026 matches (the final, both qualifiers and match 38) | Cricsheet data under ODC-By (its `LICENSE.txt` is included); the rest synthetic |
| `level-6/` | A week of pipeline runs (row counts real, timings synthetic) | Derived from the mandi snapshot; timings synthetic |
| `level-7/` | Synthetic policy pages, chunks, toy embeddings, spans and a mock embedding API | Synthetic (a fictional bank and provider) |

Synthetic data made for the workbook is published under the workbook's text licence, CC BY-NC-SA 4.0. Each folder's `README.md` says exactly what's real, what's made up, and how to rebuild it.

## Rules for every dataset

- Raw files stay exactly as the source sent them. Cleaning happens in the course, not here.
- Every folder has a `README.md` data card: source, licence and attribution, download date and time, how it was fetched, row counts, and what's odd about the data.
- No API keys, no personal data. Fetch scripts read keys from environment variables.

## Using it

The workbook's lessons read these files in the browser from swe.charan.dev, and on the laptop they download them from the same addresses. You can also clone this repository and point a script at a folder.
