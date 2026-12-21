# Data card: Level 4's planted mandi files, contracts and simulators

Files the Level 4 sessions (4.1 to 4.5) of the Data Engineering Workbook use, beside the mandi snapshot in `data/mandi/raw/` (its own card: `data/mandi/README.md`).

## Planted files: synthetic

Every CSV in this folder is **synthetic**: a real day's file from the snapshot, changed on purpose in the one way its name says, so a session has a broken file to catch. None of these changes happened in the real data. `../make_planted.py` makes all of them from the snapshot with Python's standard library, the same bytes on every run (run it from `content/workbook/data/`).

| File | Made from | What was changed | Used in |
|---|---|---|---|
| `current-day-layout_2026-12-15_andhra-pradesh.csv` | `2026-12-15_andhra-pradesh.csv` | Columns rewritten in the order and with the names of data.gov.in's current-day resource (`State, District, Market, Commodity, Variety, Grade, Arrival_Date, Min_x0020_Price, Max_x0020_Price, Modal_x0020_Price`, as recorded on the snapshot's data card); no `Commodity_Code` | 4.2 |
| `commas_2026-12-16_telangana.csv` | `2026-12-16_telangana.csv` | Every price written with a thousands separator (`"1,600"`) | 4.2 |
| `zeros_2026-12-18_telangana.csv` | `2026-12-18_telangana.csv` | Every price set to 0 | 4.3 |
| `2026-12-19_karnataka.csv` | `2026-12-18_karnataka.csv` | Only the first 200 rows, re-dated 19/12/2026 | 4.4 lab |
| `2026-12-19_telangana.csv` | `2026-12-18_telangana.csv` | Re-dated 19/12/2026, every price multiplied by 10, and a new empty column `Arrivals_Tonnes` (columns kept in alphabetical order) | 4.4 lab |
| `incident/2026-12-16_karnataka.csv`, `…17…`, `…18…` | The same days' Karnataka files | Every price divided by 100 and rounded to whole rupees, at least 1: rupees per kilogram instead of rupees per quintal | 4.5 |

There is deliberately no Andhra Pradesh file for 19 December: the 4.4 lab's freshness check has to notice it's missing.

- **Source and licence**: the rows come from data.gov.in's "Variety-wise Daily Market Prices Data of Commodity" (resource `35985678-0d79-46b4-9ed6-6f13308a1d24`), published under the Government Open Data License - India, which allows adaptation and publication with attribution. Attribution and download details are on `data/mandi/README.md`. These files are adaptations, marked as changed here and on every page that uses them.
- **Size**: 8 files, about 400 KB in all.

## Contracts

`../contracts/mandi_prices.yaml` (the data.gov.in history feed, as the mandi pipeline relies on it) and `../contracts/silver_mandi_prices.yaml` (the silver table) are written by us in the shape of the Open Data Contract Standard v3.2.0, cut down to what session 4.2 checks.

## Simulators

- `../dagsim.py`: a small DAG runner with a simulated clock, for session 4.1. No data.
- `../mandi_l4.py`: rebuilds the mandi pipeline's bronze, silver, quarantine and gold tables from the snapshot, holds the Level 4 checks, and records simulated runs in metadata tables, for sessions 4.2 to 4.5. Times in its tables are simulated (IST).

## What's odd about the real snapshot (found while writing Level 4, 22 Dec 2026)

- 245 rows in 56 of the 90 snapshot files have prices with decimals (for example `1492.4`, jaggery, Chandragiri APMC, 19 Nov 2026), although the snapshot's card says prices are whole numbers. DuckDB 1.5.1 and 2.0.1 both turn `CAST('1492.4' AS INTEGER)` into 1492 without an error.
- 96 keys (192 rows) repeat with identical prices, because a market's name arrives both with and without a trailing space on the same day (`Adilabad (Rythu Bazar)`); trimming the name makes them exact copies. Level 4's silver keeps one of each.
