# Data card: mandi price snapshot

The raw files the workbook's pilot (session 1.1 and the mandi project in swe.charan.dev's `docs/workbook/outline/pilot/`) works from. Built on 21 Dec 2026 by `fetch_snapshot.py` in this folder; `fetch.log` is that run's log. Moved here from the swe.charan.dev repository on 21 Dec 2026.

## What it is

| | |
|---|---|
| Source | data.gov.in resource "Variety-wise Daily Market Prices Data of Commodity", id `35985678-0d79-46b4-9ed6-6f13308a1d24`, generated through the Agmarknet portal |
| Page | https://www.data.gov.in/resource/variety-wise-daily-market-prices-data-commodity |
| Publisher | Ministry of Agriculture and Farmers Welfare, Department of Agriculture and Farmers Welfare (from the API response's `org` field) |
| Licence | Government Open Data License - India (Gazette of India Extraordinary No. 42, 13 Feb 2017: https://data.gov.in/sites/default/files/Gazette_Notification_OGDL.pdf; licence page https://www.data.gov.in/Godl). Allows use, adaptation and publication, commercial or not, with an attribution statement; excludes personal information and the provider's logos. |
| Attribution (GODL §5 template) | Ministry of Agriculture and Farmers Welfare, Directorate of Marketing and Inspection, [NEED: year of publication; the resource record gives two dates], Variety-wise Daily Market Prices Data of Commodity, Open Government Data Platform India (data.gov.in), accessed 21/12/2026, https://www.data.gov.in/resource/variety-wise-daily-market-prices-data-commodity. Published under Government Open Data License - India: https://www.data.gov.in/Godl |
| Machine route | data.gov.in's robots.txt disallows crawling its website (`Disallow: /`); this snapshot came through its keyed API, which is the sanctioned route |
| Downloaded | 21 Dec 2026, 16:09 to 16:13 UTC |
| Slice | Arrival dates 19 Nov 2026 to 18 Dec 2026 (30 days); states Andhra Pradesh, Telangana, Karnataka; all commodities |
| Files | `raw/<YYYY-MM-DD>_<state>.csv`, one per state per day, exactly as the API returned them: 90 files, 4.6 MB |
| Rows | 45,520 (Karnataka 23,454; Telangana 14,466; Andhra Pradesh 7,600) |
| Distinct values | 488 market names, 165 commodities, 89 district names |
| Same data as Parquet | 572,758 bytes (written by DuckDB 2.0.1 with default settings; not shipped) |
| Checksum | `sha256sum raw/*.csv \| sha256sum` starts `38ea42bb4ec90609` |

All counts above come from DuckDB 2.0.1 on Python 3.12.3 reading `raw/*.csv` with `all_varchar=true`, on 21 Dec 2026.

## Columns, as the source sends them

`Arrival_Date, Commodity, Commodity_Code, District, Grade, Market, Max_Price, Min_Price, Modal_Price, State, Variety`

- `Arrival_Date` is text in `dd/mm/yyyy`.
- Prices are whole numbers in all but 245 rows (Andhra Pradesh 37, Telangana 208), which carry decimals such as `10000.0005`: count them with `WHERE Min_Price LIKE '%.%' OR Max_Price LIKE '%.%' OR Modal_Price LIKE '%.%'`. Casting those to `INTEGER` rounds them without a warning; Level 1 from session 1.3 on keeps prices as `DECIMAL(12, 2)`. Unit: rupees per quintal (Agmarknet's own price reports head the columns "Min Price (Rs./Quintal)", "Max Price (Rs./Quintal)" and "Modal Price (Rs./Quintal)": https://web.archive.org/web/20230901125456/https://agmarknet.gov.in/SearchCmmMkt.aspx?Tx_Commodity=23&Tx_State=MH&Tx_District=0&Tx_Market=0&DateFrom=01-Sep-2023&DateTo=01-Sep-2023&Fr_Date=01-Sep-2023&To_Date=01-Sep-2023&Tx_Trend=0&Tx_CommodityHead=Onion&Tx_StateHead=Maharashtra&Tx_DistrictHead=--Select--&Tx_MarketHead=--Select--).
- The API returns columns in alphabetical order.

## What's odd about it (found on 21 Dec 2026)

Each item is reproducible with a query over `raw/*.csv`.

1. **Duplicate keys.** 64 (date, state, district, market, commodity, variety, grade) keys appear more than once: 63 twice and one three times, 129 rows in all (Karnataka 107 rows on 53 keys, Telangana 18 on 9, Andhra Pradesh 4 on 2). No two of those rows are identical; their prices differ. Example: Arasikere APMC, Copra, 30/11/2026 appears twice with minimum prices 29,000 and 27,000. So "one row per market, commodity, variety, grade and day" is the intended grain, not a fact about this feed.
2. **One market, two spellings.** `Adilabad (Rythu Bazar)` and `Adilabad (Rythu Bazar) ` (trailing space) are both in Adilabad district, Telangana; the second stops appearing after 5 Dec 2026. Four market names arrive with a trailing space at some point (`Adilabad (Rythu Bazar)`, `Miryalguda(Rythu Bazar)`, `Excise Colony,RBZ`, `Siddipet(Rythu Bazar)`), and their rows repeat the unspaced rows' prices: after `trim(Market)`, 96 keys become exact copies. So a trimmed table has 160 repeated keys of market, district, commodity, variety, grade and date: the 64 whose prices differ (item 1's count) plus those 96 copies. Count them with `GROUP BY` on the trimmed key and `count(DISTINCT (Min_Price, Max_Price, Modal_Price))` (DuckDB 1.5.1, 22 Dec 2026).
3. **Probably one market, two names; needs a person to check.** `Medipally AMC` (20 rows) and `Medipally APMC` (2 rows), both in Jagtial district, Telangana.
4. **Look-alike names that are different places.** `Kovur APMC` (SPSR Nellore) and `Kovvur APMC` (East Godavari); `Penugonda APMC` (West Godavari) and `Penukonda APMC` (Sri Sathya Sai); `Narasannapet APMC` (Srikakulam) and `Narasaraopet APMC` (Palnadu). DuckDB's `jaro_winkler_similarity` scores each pair above 0.93 on lower-cased names, so a fuzzy matcher at that threshold would merge real, separate markets.
5. **One name, two places.** `Puttur APMC` appears in Tirupathi (Andhra Pradesh) and Dakshina Kannada (Karnataka); `Rompicherla APMC` in Chittor and Palnadu, both in Andhra Pradesh. A market name alone isn't a key.
6. **Sundays are thin.** Andhra Pradesh averages about 119 rows on a Sunday against 279 to 282 on Monday to Friday and 239 on Saturday. A volume check that compares with yesterday would raise a false alarm every Sunday and Monday.
7. **The newest days fill in late.** On 21 Dec 2026 the same resource held 6 rows for 21 Dec, 9,084 for 20 Dec and 18,812 for 19 Dec, against 22,457 for 15 Dec (all India). That's why the snapshot stops at 18 Dec.
8. **Spellings differ across columns.** District `Anakapally`, variety `Anakapalli`; district `Chittor`, district `Tirupathi`.
9. **Tomato varieties and grades vary by state.** Karnataka mostly reports variety `Tomato`, grade `Local`; Andhra Pradesh `Local` or `Hybrid`, grade `FAQ`; Telangana `Local`, `Deshi`, `Tomato` or `Other` with grades `Local`, `Grade A`, `FAQ`.

Not found in this slice: minimum above maximum, modal price outside the minimum to maximum range, zero prices, unparseable prices. The cleaning rules still need them; the workbook's exercises plant such rows in a separate, labelled test file, never in this one.

## A second feed of the same data

data.gov.in's "Current Daily Price of Various Commodities from Various Markets (Mandi)" (id `9ef84268-d588-465a-a308-a864a43d0070`) holds only the current day. On 21 Dec 2026 at 16:07 UTC its CSV had 17,663 rows dated 21/12/2026, from 27 state names, 1,902 market names and 280 commodity names. Its columns are `State, District, Market, Commodity, Variety, Grade, Arrival_Date, Min_x0020_Price, Max_x0020_Price, Modal_x0020_Price`: a different order and different price column names from the history resource, and no `Commodity_Code`. That file isn't kept here; the counts come from the same DuckDB run.

Both resources' API responses carried `Access-Control-Allow-Origin: *` on 21 Dec 2026 (the current-day CSV, and a JSON request to the history resource sent with an `Origin: https://swe.charan.dev` header), so a browser page can fetch them directly, given a key.

The history resource reported `total: 83843502` rows on 21 Dec 2026, and its first record at offset 0 was dated 21/03/2006 (Malegaon, Nashik, Maharashtra).

## Access

Both resources answer at `https://api.data.gov.in/resource/<id>` with `api-key`, `format` (`csv` or `json`), `offset`, `limit` and `filters[<Field>]` parameters. Without a key the API returns HTTP 400 `{"error": "Authorization field missing"}`. A key comes with a free data.gov.in account. The snapshot was fetched with the public key embedded in the resource page's own download link; no key is stored in this repo, and `fetch_snapshot.py` reads one from `DATA_GOV_IN_API_KEY`.
