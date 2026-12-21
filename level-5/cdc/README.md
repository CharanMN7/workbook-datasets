# Data card: payments change stream (synthetic)

Used by the project page `level-5/10-proj-payments-cdc.md` (lesson `proj-payments-cdc`).

**Synthetic.** Every payment, merchant id and amount here was made up by `../cdc_sim.py` with a fixed seed (2026). No real person, merchant, bank or payment is in it. You may copy, change and publish it.

## Files

| File | What it is |
|---|---|
| `payments.changes.jsonl` | 296 Kafka messages, one per line, in the order a consumer of the topic `shop.public.payments` receives them: `{"topic", "partition", "offset", "key": {"id"}, "value"}`. `value` is a change event, or `null` for a tombstone. |
| `payments.source.csv` | The source table `payments` after the last change: 145 rows, the answer key. Empty `failure_reason` means NULL. |
| `../cdc_sim.py` | The generator. `generate(seed=…)` returns the messages and the final rows for any seed; `write_files(folder)` rewrites the two files above. |

## Shape

The change events follow the shape Debezium's PostgreSQL connector writes with Kafka Connect's JSON converter and `schemas.enable=false`, for a table with `REPLICA IDENTITY FULL`: `before`, `after`, `source` (with `lsn` and `txId`), `op` (`c`, `u`, `d`, `r`), `ts_ms`, `transaction`. Field names follow Debezium's documentation (https://debezium.io/documentation/reference/stable/connectors/postgresql.html#postgresql-change-event-structure); the values and the exact set of `source` fields are ours. Times are UTC, written `2026-12-14T03:31:50Z`; amounts are integer paise.

## What happens in it (14 Dec 2026, 03:30 to 06:30 UTC)

- 30 payments already exist: the snapshot reads them (`op` `r`, all with one LSN).
- 120 new payments: created `pending`, then mostly `success` or `failed`; a few `refunded` later; abandoned `pending` ones deleted after 30 minutes (a `d`, then a tombstone).
- 05:00 UTC: a column `failure_reason` added; every row image from then on carries it.
- About 04:45 UTC: the connector restarts and sends its last 15 messages again, with new offsets and their old LSNs (14 change events and 1 tombstone).
- At the end: 3 old messages re-published from a dead-letter topic (a `pending` image of a payment that succeeded, a `success` image of a payment later refunded, a `pending` image of a payment the app deleted).
- The topic has 3 partitions; a message's partition is `id % 3`, so one payment's messages stay in one partition, in order.

## What's odd about it, on purpose

17 (id, LSN) pairs appear twice. Applying the messages with a plain upsert in arrival order gets 3 rows wrong (ids 5049, 5059, 5093); applying them with a log-position check gets none wrong, in any order.

Counts on this card come from our run of `cdc_sim.generate()` on 22 Dec 2026 and are checked by the workbook's verifier.
