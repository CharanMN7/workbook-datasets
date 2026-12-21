# Data card: a month of usage events (synthetic)

Used by the project page `level-5/11-proj-usage-metering.md` (lesson `proj-usage-metering`).

**Synthetic.** The company, its 20 customers (`cus_01` to `cus_20`) and every event were made up by `../meter_sim.py` with a fixed seed (2611). Nothing here describes a real company or customer. You may copy, change and publish it.

## The product (an illustration)

An API that reads scanned documents. Each call is one usage event; `pages` is how many pages it read. Customers pay for pages each calendar month in India Standard Time (UTC+05:30): the first 1,000 pages free, then 50 paise a page up to 10,000, then 30 paise a page.

## Files

| File | What it is |
|---|---|
| `meter_log_2026-11.csv.gz` | The meter's log: every delivery the billing consumer received from the queue between 1 Nov 00:00 IST and 5 Dec 00:00 IST, one row per delivery, in the order received. Columns: `event_id`, `customer_id`, `pages`, `event_time`, `received_time` (UTC, `2026-11-03T10:15:22Z`), `kafka_partition`, `kafka_offset`. 18,853 rows. |
| `gateway_daily_2026-11.csv` | The API gateway's own counters: `customer_id`, `day` (IST), `requests`, `pages`, for every customer-day of November with traffic. 569 rows. |
| `../meter_sim.py` | The generator. `read_log()`, `gateway_counters()`, `replay(customer_id, day)` (the gateway sending one customer-day again), `generate(seed)`; `write_files(folder)` rewrites the two files above. |

## Faults planted on purpose

- **Retries**: 362 deliveries repeat an event already delivered (same `event_id`, same `pages`, a new offset a few seconds later).
- **Lost events**: 79 events never reached the meter (78 of them in November); only the gateway's counters show the gaps.
- **A consumer outage**: partition 2 stopped for 90 minutes on 12 Nov and caught up afterwards.
- **A burst at the month boundary**: `cus_07` sent about 1,500 calls between 23:00 and 23:59 IST on 30 Nov; the queue fell behind, and 899 of them were received after midnight IST.
- **A stuck shipper**: all 12 of `cus_12`'s calls on 28 Nov (IST) were delivered on 4 Dec, after the invoice cutoff (3 Dec 00:00 IST).
- **Stragglers from October**: 12 calls made in the last minutes of 31 Oct IST, received just after midnight.

Counts on this card come from our run of `meter_sim.generate()` on 22 Dec 2026 and are checked by the workbook's verifier.
