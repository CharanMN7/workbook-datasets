# Data card: Level 0 practice files

Small files for Level 0 of the Data Engineering Workbook (sessions 0.1 to 0.6). Made on 22 Dec 2026 for the workbook. Served at `/workbook/data/level-0/…`. About 70 KB of files in all.

## What's here

| File | What it is | Where it came from | Used in |
|---|---|---|---|
| `files/prices.csv` | The 7 rows for tomato in Annamayya district on 15 Dec 2026, with the header, exactly as they appear in the mandi snapshot's `raw/2026-12-15_andhra-pradesh.csv` (line endings written as `\n`) | Real: the mandi snapshot (see "Licence and attribution") | 0.1 |
| `files/photo.png` | A 16 × 16 pixel picture, red with a green band at the top, 86 bytes | **Synthetic**: drawn by a script for the workbook | 0.1 |
| `formats/members.csv` | A co-operative's member list: 6 members, names in Telugu and Hindi script, UTF-8 without a byte order mark | **Synthetic**: the members, names and crops are invented | 0.5 |
| `formats/notice.txt` | One line in Telugu ("Members' meeting: Sunday, 10 in the morning"), saved as UTF-16 little-endian with a byte order mark, the way Windows PowerShell 5.1's `>` saves text | **Synthetic** | 0.5 |
| `formats/payouts-broken.json` | The same 6 members' payouts, written with single quotes and a trailing comma, so it is **not** valid JSON on purpose | **Synthetic**: invented amounts | 0.5 |
| `mock-api/tomato-annamayya/page-1.json` … `page-4.json` | A practice API made of fixed files: 198 rows of tomato prices in Annamayya district, 19 Nov to 18 Dec 2026, oldest first, 50 rows a page | Real rows from the mandi snapshot, reshaped: lower-case field names, prices as numbers, `Commodity_Code` dropped | 0.3 |

There is no `page-5.json`: asking for it returns 404, which session 0.3 uses.

## Licence and attribution

- The synthetic files are the workbook's own, published with the workbook.
- `files/prices.csv` and the mock API's rows come from data.gov.in's "Variety-wise Daily Market Prices Data of Commodity" (resource `35985678-0d79-46b4-9ed6-6f13308a1d24`), under the Government Open Data License - India (https://www.data.gov.in/Godl). Attribution, in the licence's template: Ministry of Agriculture and Farmers Welfare, Directorate of Marketing and Inspection, Variety-wise Daily Market Prices Data of Commodity, Open Government Data Platform India (data.gov.in), accessed 21/12/2026, https://www.data.gov.in/resource/variety-wise-daily-market-prices-data-commodity. Published under Government Open Data License - India: https://www.data.gov.in/Godl
- The snapshot those rows were copied from, its download time and its oddities: `../mandi/README.md`.

## What's odd about it

- The mock API isn't a server program. Each page is a fixed file, so it can't filter or sort the way a real API's query parameters do. Session 0.3 says so.
- The mock API's prices are numbers; data.gov.in's raw CSV files carry them as text, and Level 1 handles that.
- Market names in the real rows keep their source spellings (`Madanapalli APMC`, `B.Kothakota H/Q Angallu`).

## How they were made

A short Python script (Python 3.15.3, standard library only) run on 22 Dec 2026: it filtered the snapshot's rows with the `csv` module, wrote the PNG with `zlib` and `struct`, and wrote the synthetic files with `encoding="utf-8"` (and `"utf-16"` for `notice.txt`).
