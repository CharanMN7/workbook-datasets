# Data card: the Python workbook's files

Files the Python workbook's lessons read, served at `/workbook/data/python/`. Each section below covers the files for one group of lessons. The files are small, each well under 1 MB. Files we made ourselves are published openly (decision 22 in `docs/workbook/outline/decisions.md`); a file cut from someone else's data keeps that data's licence, given in its section.

## Sessions P.1 to P.6 and Python Lab 1

Made on 22 Dec 2026 by `make_p1_to_p6_data.py` in this folder (Python 3.15.3; run it again and you get the same bytes, because the random seed is fixed).

| File | What it is | Rows | Real or synthetic |
|---|---|---|---|
| `mandi-rows-2026-12-15.json` | Every row for Tomato, Banana, Lemon, Coconut and Onion in the mandi snapshot's Andhra Pradesh file for 15 Dec 2026, with prices turned into whole numbers and the date written as ISO 8601. Used in P.2 and the placement check. | 31 | Real: an extract of `mandi/raw/2026-12-15_andhra-pradesh.csv` |
| `mandi-messy-rows.json` | Twenty rows shaped like the mandi CSV (every value text), built from real rows, with six broken on purpose: a price of `NR`, an empty price, a price with a thousands comma, a missing `Modal_Price` field, a minimum above the maximum, a modal price above the maximum. Two more carry harmless spaces or a leading zero. Used in P.4. | 20 | **Synthetic**: the faults are planted; the real snapshot has none of them |
| `bank-statement-2026-q4.csv` | A made-up savings account statement for one person, 1 Oct to 31 Dec 2026: salary, rent, bills, groceries, UPI payments to shops and friends, card and ATM entries. Used in Python Lab 1. | 112 | **Synthetic**: every name, account, VPA, reference and amount is invented |

### Where the real rows come from

`mandi-rows-2026-12-15.json` is cut from the mandi snapshot. Its source and licence are in `../mandi/README.md`: data.gov.in resource "Variety-wise Daily Market Prices Data of Commodity" (id `35985678-0d79-46b4-9ed6-6f13308a1d24`), generated through the Agmarknet portal, published under the Government Open Data License - India (https://www.data.gov.in/Godl), which allows republishing with attribution. Attribution: Ministry of Agriculture and Farmers Welfare, Directorate of Marketing and Inspection, Variety-wise Daily Market Prices Data of Commodity, Open Government Data Platform India (data.gov.in), accessed 21/12/2026, https://www.data.gov.in/resource/variety-wise-daily-market-prices-data-commodity.

Prices are rupees per quintal, as Agmarknet reports them. One quirk carries over from the source: Kuppam APMC appears twice for Tomato (varieties `Tomato` and `Other`), and Ravulapalem (Kothapeta APMC) six times for Banana, once per variety.

### The bank statement

- Columns follow the Transaction element of ReBIT's Account Aggregator deposit schema: `txnId`, `transactionTimestamp`, `valueDate`, `type` (`CREDIT` or `DEBIT`), `mode` (`UPI`, `FT`, `CARD`, `ATM`), `amount`, `currentBalance`, `narration`, `reference` (https://specifications.rebit.org.in/api_schema/account_aggregator/documentation/deposit.html).
- Amounts and balances are rupees with two decimal places, written as text. `currentBalance` is the running balance after each row, starting from ₹42,350.00.
- Timestamps are Indian Standard Time, written with their offset (`+05:30`).
- Narrations imitate the common `UPI/DR/<reference>/<payee>/<VPA>/<note>` pattern. Every VPA ends in `@examplebank`, which is not a real handle, and the people and shops are invented.
- Planted for the lab: a payment at 00:20 IST on 1 Nov (it belongs to November in India but to 31 October in UTC); a transfer whose note says "money for parents" (the word PARENTS contains RENT); a Metro card recharge that two rules could match; amounts such as `19.99` that go wrong when turned into paise through a float; two transfers in from friends and four payments no rule covers.

## Sessions P.7 to P.10 and Python Labs 2 and 3

`practice-issues.json` and `messy-market-prices.csv` are made on 22 Dec 2026 by `make_p7_to_p10_data.py` in this folder (run it again and you get the same bytes: the random seed is fixed). `mock_api.py` is written by hand.

| File | What it is | Rows | Real or synthetic |
|---|---|---|---|
| `mock_api.py` | The practice API for P.7 and Python Lab 2 (and anything else that needs a paginated API with failures): a Python module, no network. `MandiSession` answers like data.gov.in's resource endpoint (`api-key`, `format`, `offset`, `limit`, `filters[<Field>]`; a `total`, `count` and `records` in the reply). `IssuesSession` answers like GitHub's issues endpoint (`state`, `per_page`, `page`; a `link` header; `x-ratelimit-*` headers). Both copy the part of the `requests` API the lessons use. | n/a | Code; `MandiSession` serves real rows (below) |
| `practice-issues.json` | 95 issues of a made-up repository, `workbook-practice/mandi-tracker`, in the shape of GitHub's issue objects (`number`, `title`, `state`, `user.login`, `labels`, `comments`, `created_at`, `closed_at`); 53 closed, 42 open; newest first. Served by `IssuesSession`. | 95 | **Synthetic**: titles, users (`practice-…`), dates and counts are invented |
| `messy-market-prices.csv` | 40 price rows (`row_id`, `market`, `commodity`, `price_date`, `price`, `unit`) for twelve real market names, 15 to 18 Dec 2026, with faults planted for Python Lab 3. | 40 | **Synthetic**: the market names are real; every price, date and fault is ours |

### How the practice API behaves

- `MandiSession()` serves the 281 rows of `../mandi/raw/2026-12-15_andhra-pradesh.csv` exactly as the file holds them, every value as text, so a lesson that uses it must also list that file in its `data:`. Without an `api-key` it answers HTTP 400 `{"error": "Authorization field missing"}`, as data.gov.in's endpoint does (see `../mandi/README.md`). It sends at most 100 records a page, and 10 if `limit` is left out.
- Planned failures, keyed on what is asked for, so every run is the same: the first two requests for offset 100 get 429; the first request for offset 200 gets 503 with `Retry-After: 3`. `MandiSession(calm=True)` never fails; `MandiSession(outage=True)` fails offset 100 every time.
- `IssuesSession()`: the first request for page 2 gets 429 with `retry-after: 20`; the first request for page 3 gets 503. Leaving out `state` returns only open issues, as GitHub does. After 60 requests in one session it answers 403, like GitHub's unauthenticated limit. `calm=True` and `outage=True` (page 2 always fails) as above.
- `session.sleep(s)` doesn't wait: it records `s` in `session.waits`. `session.history` lists `(offset or page, status)` for every request. A session raises after 300 requests, so a stuck loop can't freeze the page.
- Use it from a cell's `setup` with `import sys; sys.path.insert(0, "data/python")` and `from mock_api import MandiSession`, and list `python/mock_api.py` in the lesson's `data:` (plus `python/practice-issues.json` for `IssuesSession`).

### What's planted in the files

- `practice-issues.json`: issue 58 has no `created_at`; issue 3's `created_at` is `"yesterday"`. Python Lab 2 sets both aside.
- `messy-market-prices.csv`, by row: spaces at the ends or doubled in the middle of a market name (2, 5, 6, 31); market names in other cases (`Madanapalli apmc` 3, `KOLAR APMC` 7, `Bangarpet Apmc` 10, `warangal apmc` 20); a unit in small letters, `rs/kg` (25); other spellings `Madanapalle APMC` (4) and `Bowenpalli APMC` (17); an empty market (23); dates as `dd/mm/yyyy`, `yyyy-mm-dd` and `dd Mon yyyy`, and three that fit none or don't exist: `31/02/2026` (11), `17-12-26` (21), `Dec 16 2026` (34); prices with `₹`, commas or spaces (4, 7, 20, 26, 31); per-kilo prices to multiply by 100 (3, 6, 10, 14, 17, 25, 29, 32, 35, 38, 40); prices no rule can fix: `NR` (13), empty (18), negative `-1600` (28), `1,05O` with a letter O (37); an unknown unit `Rs/Box` (16). Python Lab 3 sets aside rows 11, 13, 16, 18, 21, 23, 28, 34 and 37 and cleans the other 31.

### Real data in these lessons

P.9, P.10 and the P.8 lab read the mandi snapshot's raw files directly (`../mandi/raw/`); its source, licence (Government Open Data License - India) and quirks are in `../mandi/README.md`. One quirk found while writing P.9: 245 of the snapshot's 45,520 rows (11 of the 1,706 for 15 Dec 2026) carry a minimum, maximum or modal price with decimals, such as Machilipatnam APMC's paddy at 3390.665819 a quintal (counted with DuckDB 2.0.1 on 22 Dec 2026), so pandas reads the price columns as `float64`.
