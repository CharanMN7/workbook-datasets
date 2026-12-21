# Data card: synthetic bhavcopy sample (point-in-time NSE prices project)

**Synthetic. This is not NSE data.** The workbook ships no NSE data: NSE's terms need its written permission to store or redistribute its content. Every company, symbol, ISIN, price and volume here was made up by `make_sample.py` in this folder (seed 8072024) on 22 Dec 2026. The symbols all start with `SYN` and the ISINs with `INESYN` so they can't be mistaken for real ones.

Three things are real, so the sample behaves like the files you'll download yourself:

- **The trading days.** Weekdays from 24 Jun to 19 Jul 2024, without Wednesday 17 Jul 2024, when NSE was closed for Muharram (Zerodha's bulletin, 16 Jul 2024: https://zerodha.com/marketintel/bulletin/383892/trading-holiday-on-account-of-moharram-3).
- **The format change.** NSE's old bhavcopy ran in parallel with the new UDiFF files until 5 Jul 2024 and stopped from 8 Jul 2024 (TeamLease RegTech's summary of NSE's circular of 12 Jun 2024: https://teamleaseregtech.com/updates/article/32584/nse-issued-a-circular-regarding-standardization-of-exchange-to-member-/). So this sample has old files for 24 Jun to 5 Jul and UDiFF files from 1 Jul: both formats for 1 to 5 Jul.
- **The column layouts.** The old file's thirteen columns and trailing comma follow an open-source parser of NSE's old files (StockD, `ParseEQ.java`: https://github.com/virresh/StockD/blob/master/java_client/src/parsers/ParseEQ.java). The UDiFF columns follow the sample common bhavcopy that the Metropolitan Stock Exchange publishes for the SEBI-standardised format (https://www.msei.in/downloads/UDiFF). Check them against the header of a file you download: if NSE's differs (the reserved columns' names, say), your column test should catch it.

## Files

| File | What it is |
|---|---|
| `downloads/cmDDMMMYYYYbhav.csv` | Old format, 10 files, 24 Jun to 5 Jul 2024. Real ones arrive zipped as `.csv.zip`; these are already unzipped. |
| `downloads/BhavCopy_NSE_CM_0_0_0_YYYYMMDD_F_0000.csv` | UDiFF format, 13 files, 1 to 19 Jul 2024. Unzipped, as above. |
| `corporate_actions.csv` | Two corporate actions, written in this project's own layout (not NSE's): a 1:1 bonus for `SYNBANK` (ex-date 2 Jul 2024) and a split of one share into five for `SYNTEA` (ex-date 10 Jul 2024), each with the date it was announced |
| `holidays.csv` | The one trading holiday in the window, 17 Jul 2024 |

## Securities

| Symbol | Series | What it's made to show |
|---|---|---|
| `SYNTEA` | EQ | A 1-into-5 split: the price drops from about ₹1,000 to about ₹200 on 10 Jul |
| `SYNBANK` | EQ | A 1:1 bonus: the price halves on 2 Jul |
| `SYNSTEEL` | EQ | Nothing happens |
| `SYNPHARMA` | EQ | Stops trading after 5 Jul: a list of today's symbols doesn't have it |
| `SYNCEMENT` | EQ | Starts trading on 15 Jul |
| `SYNAUTO` | BE | Trades in series BE, so symbol and series together identify a row |

## What's odd about it, on purpose

1. **A missing day.** Thursday 11 Jul 2024 was a trading day, but its file isn't here, as if it wasn't downloaded. Wednesday 17 Jul is missing too, correctly: it was a holiday.
2. **Two formats for the same days.** 1 to 5 Jul exist in both formats with the same numbers; a correct mapping makes them match row for row.
3. **The old header ends with a comma,** so a reader sees a fourteenth column with no name.
4. **Dates in three styles:** `01-JUL-2024` in the old files, `2024-07-01` in UDiFF, and `20240701` in UDiFF file names.
5. **`PREVCLOSE` / `PrvsClsgPric` is the previous trading day's close as printed,** not adjusted, in this sample. Don't assume real files do the same on an ex-date; check one.

## Remake it

```bash
python make_sample.py
```
