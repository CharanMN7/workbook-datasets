# Data card: a week of pipeline runs (partly synthetic)

Used by session 6.4 (cost per run) and the mandi-cloud project page.

| | |
|---|---|
| File | `job_runs_week.csv`, one row per run of the mandi pipeline's Lambda function, 7 rows |
| Made by | The workbook, on 22 Dec 2026. **Not a measurement of AWS.** |
| Licence | Ours; publish and reuse freely |
| Grain | One row per invocation of the function (a rerun of a day would be a second row) |

## What's real and what isn't

- **Real**, from running the course's `pipeline.py` with DuckDB 2.0.1 over the mandi snapshot (`data/mandi/raw/`, three states) for run dates 12 to 18 Dec 2026: `rows_in`, `rows_out`, `bytes_in`, `bytes_out`, `files_written`.
- **Synthetic**, made up for the exercise and labelled so in the lessons: `request_id` (they say `synthetic-run-…`), `billed_ms`, `max_memory_mb`, `init_ms` and `log_bytes`. They are plausible shapes, not timings anyone measured on Lambda. A learner's own week replaces them.
- **Fixed by the design**: `memory_mb` is the 1,024 MB set in `pipeline.tf`; `scheduled_at` is 07:00 India time (01:30 UTC) two days after each run date; `s3_puts` is five pipeline files plus one run record; `secret_calls` is one `GetSecretValue` per run.

## Columns

`run_date` (date), `scheduled_at` (UTC timestamp), `request_id` (text), `billed_ms` (integer, the REPORT line's Billed Duration), `memory_mb`, `max_memory_mb` (integers), `init_ms` (decimal), `rows_in`, `rows_out`, `bytes_in`, `bytes_out`, `files_written`, `s3_puts`, `secret_calls`, `log_bytes` (integers).

## What's odd about it

- 13 December is a Sunday, and the mandi data is thin on Sundays (the mandi data card's item 6), so that run reads fewer rows.
- Every row here has an `init_ms`, as if each run started a fresh copy of the function. Lambda's REPORT line shows an Init Duration only for the first request a copy serves (Lambda Developer Guide, "Log and monitor Python Lambda functions"), so a real week can have rows without one.
