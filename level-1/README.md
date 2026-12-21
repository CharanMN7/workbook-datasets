# Data card: Level 1's practice files

Files the Level 1 sessions (1.2 to 1.5) and the mandi price tracker project use beside the mandi snapshot in `../mandi/raw/`. Made on 22 Dec 2026. Everything except the current-day file is made by `make_files.py` in this folder (standard library only) from the snapshot, so it can be rebuilt and checked.

## What's here

| File | What it is | Real or made by us |
|---|---|---|
| `current-day/2026-12-21_current-day.csv` | data.gov.in's current-day mandi file, downloaded 21 Dec 2026 at 16:07 UTC, unchanged | Real, as received |
| `map_market.csv` | The reviewed mapping table: one row per market name (spaces trimmed) in its state and district, Andhra Pradesh and Telangana, with our own id (`ap-001`…, `tg-001`…) | Made by us from the snapshot's names, then reviewed (below) |
| `test/2026-11-23_planted-bad-rows.csv` | Ten real rows from Telangana, 23 Nov 2026; eight changed by hand to break one cleaning rule each | Made by us (synthetic changes to real rows) |
| `test/2026-12-15_blank-keys.csv` | The real Andhra Pradesh file for 15 Dec 2026 with the market blanked on data rows 10 and 100 and the variety on row 200 | Made by us |
| `test/2026-12-18_planted-spikes.csv` | The real Andhra Pradesh file for 18 Dec 2026 with every price multiplied by 5 on three rows: Madanapalli APMC tomato, Kaikaluru APMC paddy, Gannavaram APMC black gram | Made by us |
| `early/2026-12-16_andhra-pradesh.csv` | The header and the first 120 rows of the real 16 Dec 2026 Andhra Pradesh file, unchanged, standing in for the day before it filled in | Made by us (a cut of real rows) |
| `broken/2026-12-15_empty.csv` | The real 15 Dec Andhra Pradesh file's header and no rows | Made by us |
| `broken/2026-12-15_sent-twice.csv` | The real file's rows, then the same rows again | Made by us |
| `broken/2026-12-15_paise.csv` | The real file with every price multiplied by 100 | Made by us |
| `broken/2026-12-15_no-modal-price.csv` | The real file without its `Modal_Price` column | Made by us |

The planted rows in `test/2026-11-23_planted-bad-rows.csv`, by data row: 1 unchanged; 2 a market name with a trailing space (passes every rule); 3 minimum above maximum; 4 a zero modal price; 5 a modal price written `3,069`; 6 an empty minimum price; 7 the date `31/11/2026`; 8 the date `2026-11-23`; 9 a modal price above the maximum; 10 `Medipally APMC`, which `map_market.csv` leaves out.

## The current-day file

| | |
|---|---|
| Source | data.gov.in resource "Current Daily Price of Various Commodities from Various Markets (Mandi)", id `9ef84268-d588-465a-a308-a864a43d0070`: https://data.gov.in/resource/current-daily-price-various-commodities-various-markets-mandi |
| Downloaded | 21 Dec 2026, response dated 16:07:34 GMT |
| Size and hash | 1,754,815 bytes; SHA-256 `faa1bddf0c9dda46b3adbc65c6cc6d201c5cfc56d1ba802a8a0378c70f6274b8` |
| Rows | 17,663, all dated 21/12/2026, from 27 state names and 1,902 market names |
| Columns | `State, District, Market, Commodity, Variety, Grade, Arrival_Date, Min_x0020_Price, Max_x0020_Price, Modal_x0020_Price` |
| Licence | Government Open Data License - India: https://www.data.gov.in/Godl (Gazette: https://data.gov.in/sites/default/files/Gazette_Notification_OGDL.pdf) |
| Attribution (GODL §5 template) | Directorate of Marketing and Inspection, Ministry of Agriculture and Farmers Welfare, 2013, Current Daily Price of Various Commodities from Various Markets (Mandi), Open Government Data Platform India (data.gov.in), accessed 21/12/2026, https://data.gov.in/resource/current-daily-price-various-commodities-various-markets-mandi. Published under Government Open Data License - India: https://www.data.gov.in/Godl |
| What's odd | It holds only the day it was downloaded, and that day was still filling in. Its price columns have different names, and the columns a different order, from the history resource the snapshot comes from; it has no `Commodity_Code`. |

The snapshot's own data card, `../mandi/README.md`, covers the history resource, its licence and its attribution. Every file above made from the snapshot carries the same licence and attribution.

## How `map_market.csv` was reviewed

We listed every pair of trimmed market names in the same state whose `jaro_winkler_similarity` on lower-cased names is above 0.93 (DuckDB 1.5.1), and read each pair:

| Pair | Districts | Decision |
|---|---|---|
| `Rompicherla APMC`, `Rompicherla APMC` | Chittor; Palnadu | Two markets, two ids |
| `Medipally AMC`, `Medipally APMC` | Jagtial; Jagtial | Left `Medipally APMC` out, for a person to decide (below) |
| `Kovvur APMC`, `Kovur APMC` | East Godavari; SPSR Nellore | Two markets |
| `Penukonda APMC`, `Penugonda APMC` | Sri Sathya Sai; West Godavari | Two markets |
| `Narasaraopet APMC`, `Narasannapet APMC` | Palnadu; Srikakulam | Two markets |
| `Ponnur APMC`, `Ponduru APMC` | Guntur; Srikakulam | Two markets |
| `Alur APMC`, `Saluru APMC` | Kurnool; Parvathipuram Manyam | Two markets |
| `Rajam APMC`, `Rajampet APMC` | Vijayanagaram; YSR Kadapa | Two markets |
| `Kuppam APMC`, `Kurupam APMC` | Chittor; Parvathipuram Manyam | Two markets |

`Medipally APMC` has two rows in the snapshot, on 22 and 23 Nov 2026. On both days `Medipally AMC`, in the same district, reported the same commodity (paddy), variety, grade and prices (₹3,000 minimum, maximum and modal). That's strong evidence of one market reported twice, but not proof, so the decision is left to the learner (sessions 1.3 and the project).

Trimming spaces is done before the lookup, so `Adilabad (Rythu Bazar) ` (with a trailing space) and `Adilabad (Rythu Bazar)` share one row, `tg-001`.

## Counts our runs found in the snapshot

All from DuckDB 1.5.1 reading `../mandi/raw/*.csv` with `all_varchar = true`, on 22 Dec 2026. The query is given for each.

- **Prices with decimals.** 245 rows have a price that isn't a whole number (Andhra Pradesh 37, Telangana 208, Karnataka 0), such as `10000.0005` for apples at Gaddiannaram APMC on 23 Nov 2026. Query: rows where `NOT regexp_full_match(Min_Price, '[0-9]+') OR NOT regexp_full_match(Max_Price, '[0-9]+') OR NOT regexp_full_match(Modal_Price, '[0-9]+')`. Casting such text to `INTEGER` rounds it without a warning, in DuckDB 1.5.1 and 2.0.1 alike (`CAST('1492.6' AS INTEGER)` gives 1493).
- **Copies made by trimming.** Keyed on day, state, district, trimmed market, commodity, variety and grade, 160 combinations repeat, against 64 with the market names as received. The 96 extra are all at `Adilabad (Rythu Bazar)`, between 19 Nov and 5 Dec 2026, and every one is an exact copy (same three prices and commodity code). Query: `GROUP BY Arrival_Date, State, District, trim(Market), Commodity, Variety, Grade HAVING count(*) > 1`, compared with the same on `Market`.
- **Spaces at the end of market names.** 1,135 rows in Telangana across four names: `Siddipet(Rythu Bazar) `, `Miryalguda(Rythu Bazar) `, `Excise Colony,RBZ ` (always with the space) and `Adilabad (Rythu Bazar) ` (until 5 Dec). Query: `WHERE Market <> trim(Market)`.
- **Thin Saturday, 12 Dec 2026.** Against the average of the same weekday in the four weeks before (three Saturdays in this snapshot), Andhra Pradesh had 136 rows against 272.7 (0.50) and Karnataka 419 against 730.0 (0.57). Telangana's 12 Dec wasn't thin. No other day in any state fell below 60% of its weekday average.
- **Each day's median modal price against the 28 days before.** Over 20 Nov to 18 Dec 2026, the ratio stayed between 0.82 and 1.03 in Andhra Pradesh, 0.83 and 1.11 in Telangana, and 0.76 and 1.06 in Karnataka.
- **Rows by state.** Andhra Pradesh 7,600; Telangana 14,466; Karnataka 23,454 (the same as the snapshot's card).

## Licence of this folder

The made files are derived from data under the Government Open Data License - India and carry its attribution (above, and in `../mandi/README.md`). The changes we made (planted rows, cuts, multiplications) are ours, labelled here and on every page that uses them, and published with the workbook.
