# Data cards: Level 2

One section per dataset in this folder. Several agents and lessons share the folder: add a section for a new dataset, and don't remove anyone else's.

---

## `payment-recon/`: one online shop's November 2026 money (synthetic)

Used by the project page `proj-payment-recon` (Payment reconciliation).

| | |
|---|---|
| What it is | A small online shop's orders and refunds for November 2026, its payment gateway's transaction report, and its bank statement from 1 Nov to 4 Dec 2026 |
| Made by | `make_data.py` in the folder, seed 20261130. Run on 22 Dec 2026 with Python 3.12.3; the same seed always writes the same files. |
| Real or made up | **Made up.** No row describes a real payment, person, shop, gateway or bank. The narrations and reference numbers are invented. |
| Shape | The gateway's columns follow Razorpay's settlement reconciliation report (`entity_id`, `type`, `credit`, `debit`, `fee`, `tax`, `settlement_id`, `settlement_utr`, `settled_at`, amounts in paise): https://razorpay.com/docs/payments/settlements/reconciliation, read 22 Dec 2026 |
| Licence | Ours. Published openly with the workbook (Charan's decision 22, 22 Dec 2026): use, change and share it freely. |
| Files | `orders.csv` (2,041 rows, 134,010 bytes), `refunds.csv` (45 rows, 3,447 bytes), `gateway_report.csv` (2,339 rows, 355,833 bytes), `bank_statement.csv` (31 rows, 3,147 bytes) |
| Checksums (sha256, first 8) | `orders.csv` 4ef126cb, `refunds.csv` 163cecbb, `gateway_report.csv` bd394723, `bank_statement.csv` 498039c2 |

### The rules the made-up gateway follows

- Settles captured payments T+2 working days after capture: Razorpay's standard domestic cycle (https://razorpay.com/docs/payments/settlements/).
- Working days are every day except Sundays and the second and fourth Saturdays, which have been bank holidays in India since 1 Sep 2015. The calendar has no festival holidays; a real one would.
- Charges 2% of every payment, whatever the method, plus GST of 18% on the fee: Razorpay's published standard rates for domestic payments (https://razorpay.com/solutions/ecommerce/). Fees and GST are rounded to the nearest paisa, halves away from zero.
- Deducts each refund from the settlement on the next working day after the refund is created, and a chargeback, as an `adjustment` row, the same way.
- Pays each settlement to the bank as one NEFT credit on the settlement day, with the settlement's UTR as the reference.

### What's odd about it

On purpose. The project is to find these, so the list here is general; the exact rows are in `make_data.py`'s answer key, which it prints when run. Reading it before finishing the project spoils it.

- Some orders the shop marked paid don't match what the gateway did with them.
- Some gateway rows have no order in the shop's export, for more than one reason.
- One order appears twice in the shop's export.
- Some fees don't match the contract.
- Not every settlement reaches the bank as one credit on its own day.
- The bank statement holds lines that have nothing to do with the gateway, and amounts in rupees with two decimals, while every other file uses whole paise.
- The gateway's report covers settlements from 1 Nov to 4 Dec, so it holds payments from late October and early December too.

### Rebuild it

```bash
cd content/workbook/data/level-2/payment-recon
python make_data.py
```

Any Python 3.10 or newer; no packages needed.

---

## `retail/`: a 3% sample of UCI's Online Retail II (real data, CC BY 4.0)

Used by the project page `proj-retail-customers` (Retail customer analytics).

| | |
|---|---|
| Source | UCI Machine Learning Repository, "Online Retail II": https://archive.ics.uci.edu/dataset/502/online+retail+ii . "All the transactions occurring for a UK-based and registered, non-store online retail between 01/12/2009 and 09/12/2011"; the company "mainly sells unique all-occasion gift-ware" and "many customers of the company are wholesalers". Prices in sterling. |
| Citation | Chen, D. (2012). Online Retail II [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C5CG6D |
| Licence | Creative Commons Attribution 4.0 International (CC BY 4.0), https://creativecommons.org/licenses/by/4.0/ , which allows sharing and adapting for any purpose with credit, a licence link and a note of changes. Read on UCI's page on 22 Dec 2026. Customer ids and countries are in the data; don't add anything that could identify a customer. |
| Downloaded | 22 Dec 2026, `online_retail_ii.zip`, 45,622,418 bytes, holding `online_retail_II.xlsx` (45,622,278 bytes, two sheets: `Year 2009-2010` with 525,461 lines and `Year 2010-2011` with 541,910) |
| Made by | `make_sample.py` in the folder, with duckdb 1.5.1 |
| Files | `online_retail_ii_2009-2010_sample.csv.gz` (138,634 bytes, 9,550 lines) and `online_retail_ii_2010-2011_sample.csv.gz` (169,432 bytes, 11,540 lines); columns as in the Excel file: `Invoice, StockCode, Description, Quantity, InvoiceDate, Price, Customer ID, Country` |
| Checksums (sha256, first 8) | `…2009-2010_sample.csv.gz` f4017983, `…2010-2011_sample.csv.gz` 5637bca9 |

### What we changed (CC BY 4.0 asks for this)

- **Sampled**: every line of each customer whose id's MD5 number modulo 100 is below 3, and every line of each guest invoice (no customer id) whose invoice number's MD5 number modulo 100 is below 3. Customers and guest invoices are kept whole. The result: 21,090 lines, 1,349 invoices, 158 customers.
- **Split** into one gzipped CSV file per sheet of the original workbook, in the original line order.
- **Dates** written as ISO text (`2009-12-01 07:45:00`). Excel stores them as day counts; read as text they look like `40148.322916666664`.
- **Prices** written as the shortest decimal text (`0.29`). Excel stores them as binary floats; read as text some look like `0.28999999999999998`.
- Nothing else: every fault below is kept, because finding them is the project.

### What's odd about it (sample; full-file counts from our run on 22 Dec 2026 in brackets)

1. **No customer id** on 5,452 lines, 25.9% of the sample (243,007 lines, 22.8% of the full file).
2. **Cancellations**: 312 lines on invoices whose number starts with `C` (19,494 lines on 8,292 invoices).
3. **Negative quantities on ordinary invoices**: 112 lines (3,457).
4. **Zero prices**: 175 lines (6,202). **No description**: 124 lines (4,382).
5. **Stock codes that aren't products** (not starting with five digits: `POST`, `DOT`, `M`, `C2`, `D`, `BANK CHARGES`, gift vouchers and more): 136 lines (6,093).
6. **The two sheets overlap**: invoices from 1 to 9 Dec 2010 are in both. 412 lines of the first sheet are on invoices also in the second (22,523 in the full file).
7. **Exact repeats within a sheet**: 299 lines repeat an earlier line of the same sheet exactly (12,133). The data has no line number, so a repeat can't be told from a second line of the same product.
8. **One product, several descriptions**: 1,232 stock codes in the full file have more than one description.
9. **Prices with three decimals**, such as £0.001, on 18 lines of the full file, so a price column needs three decimals. None in the sample.
10. **The left edge**: the data starts on 1 Dec 2009, so customers who had bought before then look new in the first month.

---

## `de-2.1/`: five small tables for session 2.1's lab (synthetic)

Used by session 2.1 (Grain, facts and dimensions), in its lab "Grain sentences".

| | |
|---|---|
| What it is | Five tables whose grain and measures the learner has to work out: a shop's payment attempts, its order lines, three bank accounts' closing balances for ten days, three shops' monthly summaries, and one day of a payment app's hourly UPI attempts |
| Made by | `make_data.py` in the folder, seed 202612. Run on 22 Dec 2026; the same seed always writes the same files. |
| Real or made up | **Made up.** No row describes a real payment, account, person, shop or app. "App P" and "App Q" are placeholders. |
| Licence | Ours. Published openly with the workbook (Charan's decision 22, 22 Dec 2026). |
| Files | `payments.csv` (34 rows, 2,363 bytes), `order_lines.csv` (41 rows, 1,690 bytes), `daily_balances.csv` (30 rows, 841 bytes), `monthly_summary.csv` (12 rows, 541 bytes), `upi_hourly.csv` (48 rows, 1,856 bytes) |
| Checksums (sha256, first 8) | `payments.csv` e9114329, `order_lines.csv` 439d586b, `daily_balances.csv` de693103, `monthly_summary.csv` de8c9943, `upi_hourly.csv` ea7e58e2 |

### What's odd about it (on purpose)

- In `payments.csv`, some orders have a failed attempt before a captured one, so `order_id` repeats; `payment_id` is the key.
- In `order_lines.csv`, one order has the same product on two lines at different prices, so `order_id` with `product` isn't a key; `order_id` with `line_no` is.
- `upi_hourly.csv` stores a per-hour failure percentage beside the counts. The night hours have few attempts, so averaging the 48 hourly rates gives a higher figure than total failures over total attempts.

---

## `de-2.5/`: a shop's November 2026 orders, gateway settlements and bank credits (synthetic)

Used by session 2.5 (Proving two systems agree). Smaller and simpler than `payment-recon/`, which the project uses: a gateway that settles every payment the next day, every day.

| | |
|---|---|
| What it is | An online shop's orders marked paid in November 2026 (`orders.csv`), its payment gateway's settlement report for settlements dated 1 to 30 Nov (`gateway_settlements.csv`, one row per payment or refund), and its bank's credits for November (`bank_credits.csv`) |
| Made by | `make_data.py` in the folder, seed 202611. Run on 22 Dec 2026; the same seed always writes the same files. It prints the planted faults when run. |
| Real or made up | **Made up.** No row describes a real payment, person, shop, gateway or bank. UTRs, payment ids and narrations are invented. |
| Shape | Columns follow the fields of Razorpay's settlement recon rows (payment id, type, amount, fee, tax, settlement id, UTR; amounts in paise): https://razorpay.com/docs/payments/settlements/reconciliation, read 22 Dec 2026 |
| Rules the made-up gateway follows | Settles each payment the next calendar day (T+1), in one daily settlement with one UTR; charges 2% of the payment and tax of 18% on the fee, each rounded to the nearest paisa; deducts a refund from the settlement of the day it's settled; pays each settlement to the bank as one credit with the UTR in the narration. |
| Licence | Ours. Published openly with the workbook (Charan's decision 22, 22 Dec 2026). |
| Files | `orders.csv` (580 rows, 31,758 bytes), `gateway_settlements.csv` (577 rows, 60,581 bytes), `bank_credits.csv` (30 rows, 2,544 bytes) |
| Checksums (sha256, first 8) | `orders.csv` a5cd9706, `gateway_settlements.csv` d61ade65, `bank_credits.csv` 7a73bef1 |

### The planted faults (the session's answer key)

The session walks through all of them, so listing them here spoils nothing.

1. One order row appears twice in `orders.csv` (a duplicated webhook), 7 Nov.
2. One order the shop marked paid has no gateway payment, 12 Nov.
3. One customer paid twice, three minutes apart; the shop recorded only the first payment, 18 Nov.
4. The gateway captured ₹50 less than one order's amount, 21 Nov.
5. One order got a partial refund of ₹500, settled on 15 Nov.
6. One payment settled four days after it was made instead of the next day, 24 Nov.
7. The settlement of 14 Nov never reached the bank.
8. The settlement of 26 Nov reached the bank in two credits, the second on 27 Nov.
9. At the edges, by design: payments from 31 Oct appear in the gateway's November report (settled 1 Nov), and payments from 30 Nov don't (settled 1 Dec).

### Rebuild it

```bash
cd content/workbook/data/level-2/de-2.5
python make_data.py
```

Any Python 3.10 or newer; no packages needed. The same goes for `de-2.1/make_data.py`.

---

## `product-analytics/`: one shop's November 2026 website events, in GA4's export shape (synthetic)

Used by the project page `proj-product-analytics` (Product analytics: funnels and retention).

| | |
|---|---|
| What it is | An online kitchenware shop's website events for 1 to 30 November 2026: 49,871 events from 3,400 visitors, one Parquet file per day, `events_20261101.parquet` to `events_20261130.parquet` |
| Made by | `make_data.py` in the folder, seed 202611, run on 22 Dec 2026 with Python 3.12.3 and duckdb 1.5.1. The same seed always writes the same rows. |
| Real or made up | **Made up.** No row describes a real person, device or shop; `kitchen.example` is a reserved example domain. |
| Shape | Google Analytics 4's BigQuery export (https://support.google.com/analytics/answer/7029846): `event_date` (text, `YYYYMMDD`, India Standard Time), `event_timestamp` (microseconds, UTC, when received), `event_name`, `event_params` and `user_properties` (lists of key/value structs), `user_id`, `user_pseudo_id`, `device`, `geo`, `traffic_source`, `ecommerce` (`transaction_id`, `purchase_revenue` in rupees) and `items` (a list of structs). A subset of GA4's columns. |
| Why synthetic | Google's own GA4 sample (`bigquery-public-data.ga4_obfuscated_sample_ecommerce`) states no licence for its rows (read 21 and 22 Dec 2026), so the workbook ships this copy of its shape and learners query the real sample in their own BigQuery sandbox (Charan's decision 22). |
| Licence | Ours. Published openly with the workbook: use, change and share it freely. |
| Size | 30 files, 940,512 bytes together |

### The experiment in the data

Each visitor is in one of two checkout variants, kept on every event as the user property `checkout_variant`, split at random, half and half. `register_required` visitors who aren't logged in must sign up or log in after `begin_checkout`; `guest_allowed` visitors needn't. The generator makes some of the first group give up at that step, so the variants differ by design.

### What's odd about it

On purpose, in kinds that GA4's real exports also show. Counts are in `make_data.py`'s answer key, printed when it runs; reading it before finishing the project spoils it.

- Some purchases are sent twice with the same `transaction_id` (a thank-you page reloaded).
- Some events have no `ga_session_id` parameter at all.
- `ga_session_id` is the session's start time in seconds, as in GA4, so a few visitors share one.
- Some sessions cross midnight, so their events sit in two daily files.
- For about 3% of sessions, everything after the first page was received hours or days late (a phone offline): `event_timestamp` falls on a later day than `event_date`.
- `geo.region` and `traffic_source` carry `(not set)` for some visitors.

### Rebuild it

```bash
cd content/workbook/data/level-2/product-analytics
python make_data.py
```

Needs `duckdb`; any Python 3.10 or newer.

---

## `mandi-2/`: the market moves of 31 December 2025 (ours, sourced) and backfill test rows (made up)

Used by the project page `proj-mandi-2` (Mandi price tracker, version 2), with the shared mandi snapshot in `../mandi/raw/`.

### `market_moves.csv`

| | |
|---|---|
| What it is | The four markets in the mandi snapshot whose district changed when Andhra Pradesh reorganised its districts: `state, market, district_before, district_after, changed_on`, 4 rows |
| Sources | The Hans India, "Madanapalle becomes district headquarters from today", 1 Jan 2026 (https://www.thehansindia.com/andhra-pradesh/madanapalle-becomes-district-headquarters-from-today-1035505): Rajampet constituency to Kadapa district, Railway Koduru constituency to Tirupati district, Gudur, Kota and Chillakur mandals to Nellore district, four Punganur mandals to Annamayya. Wikipedia, "Annamayya district" (read 22 Dec 2026; https://en.wikipedia.org/wiki/Annamayya_district): reorganised 31 December 2025; Rajampet back to Kadapa, Kodur to Tirupati, Punganur from Chittoor to Annamayya. |
| Effective date | 31 Dec 2025. Hans India says the government notified the change on Tuesday (30 Dec 2025) and the district began working from Madanapalle on Wednesday (31 Dec 2025); Wikipedia gives 31 Dec 2025. |
| Made by | By hand on 22 Dec 2026, from the two reports, matching each moved area to the market of the same name in the snapshot. District names are spelled the way the price feed spells them (`Chittor`, `Tirupathi`, `SPSR Nellore`, `YSR Kadapa`), so the file joins to the snapshot. |
| Licence | Ours; the facts belong to no one, and the file credits the reports. Publish it with the workbook. |
| Known limits | Only the markets in this snapshot (Andhra Pradesh, 19 Nov to 18 Dec 2026). The "before" district is the one each area left on 31 Dec 2025; earlier changes, such as the 4 Apr 2022 reorganisation, aren't in the file. |

### `backfill_test_rows.csv`

| | |
|---|---|
| What it is | Ten rows shaped like a backfill of 29 Dec 2025 to 2 Jan 2026 might bring them: `arrival_date, state, district, market, commodity`, with the district each moved market would have been reported under on that date |
| Real or made up | **Made up**, for testing joins only. The rows carry **no prices**, so they can't be mistaken for real data. |
| Licence | Ours. |
