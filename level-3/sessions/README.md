# Data card: Level 3 sessions

Files the Level 3 sessions (3.1 to 3.5) read. The Level 3 projects keep their own data in the folders next to this one.

## `mandi-prices.parquet`

The 30-day mandi snapshot (`../../mandi/raw/*.csv`, data card `../../mandi/README.md`) as one typed Parquet file. Nothing added or removed: the same 45,520 rows, with the columns renamed to lower case and typed.

| | |
|---|---|
| Source | data.gov.in resource "Variety-wise Daily Market Prices Data of Commodity", id `35985678-0d79-46b4-9ed6-6f13308a1d24`, generated through the Agmarknet portal: https://www.data.gov.in/resource/variety-wise-daily-market-prices-data-commodity |
| Licence | Government Open Data License - India (https://www.data.gov.in/Godl), which allows use, adaptation and publication with attribution. Attribution as in `../../mandi/README.md`. |
| Made | 22 Dec 2026, from the raw files downloaded on 21 Dec 2026, with DuckDB 1.5.1 (Python 3.12): `COPY (SELECT … ORDER BY price_date, state, district, market, commodity, variety, grade, min_price, max_price, modal_price) TO 'mandi-prices.parquet' (FORMAT parquet, ROW_GROUP_SIZE 10000)` |
| Size | 554,220 bytes; SHA-256 `9b17678af466597e48fe59f73fe0ad352249c5025fe59881b3279b3eed70d0ce` |
| Rows | 45,520; arrival dates 19 Nov to 18 Dec 2026; Andhra Pradesh, Karnataka, Telangana; 488 market names |
| Row groups | 5 (DuckDB rounds the requested 10,000 up to 10,240 rows; the last group has 4,560). Sorted by date, so each row group covers about a week, which is what sessions 3.1 and 3.3 use to show row groups being skipped. |

Columns: `price_date DATE` (from `Arrival_Date`, read as day/month/year), `state`, `district`, `market`, `commodity` (text), `commodity_code INTEGER`, `variety`, `grade` (text), `min_price`, `max_price`, `modal_price` (`INTEGER`, rupees per quintal).

What's odd about it: everything the raw data card lists (duplicate keys, look-alike market names, thin Sundays) is still here, on purpose. Nothing was cleaned.
