# Workbook datasets

Data for the Data Engineering Workbook on swe.charan.dev: frozen snapshots of public data and, later, synthetic datasets, each in its own folder with a data card.

Kept apart from the site's repository because the files are large and will grow, because each dataset carries its own source's licence rather than the course's, and because the workbook, its verification scripts and learners' own projects all read the same copies.

| Folder | What it is | Source and licence |
|---|---|---|
| `mandi/` | 30 days (19 Nov to 18 Dec 2026) of raw Agmarknet wholesale prices for Andhra Pradesh, Telangana and Karnataka, exactly as data.gov.in's API returned them, plus the script that fetched them | data.gov.in, Government Open Data License - India; see `mandi/README.md` |

## Rules for every dataset

- Raw files stay exactly as the source sent them. Cleaning happens in the course, not here.
- Every folder has a `README.md` data card: source, licence and attribution, download date and time, how it was fetched, row counts, and what's odd about the data.
- No API keys, no personal data. Fetch scripts read keys from environment variables.

## Using it

The pilot's verification script in swe.charan.dev (`docs/workbook/outline/pilot/verify/verify_pilot.py`) reads `mandi/raw/` from this repository. It looks for the folder at `$WORKBOOK_DATASETS`, or at `~/workspace/charan/workbook-datasets` when that isn't set.
