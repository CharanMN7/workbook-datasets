# Data card: synthetic payment-event feed (Iceberg small-files lab)

**Synthetic.** Every merchant, payment, amount and time in `payment-events.csv` was made up by `make_feed.py` in this folder (seed 3121) on 22 Dec 2026. The events look like the life of UPI, card and net-banking payments at a payment company; none of them happened.

| | |
|---|---|
| Used by | Level 3 project "Iceberg small-files lab" (`proj-iceberg-small-files`) |
| File | `payment-events.csv`: 8,105 events for 2,751 payments, 571,457 bytes |
| Window | Two hours of event time, 10:00 to 12:00 UTC on 21 Dec 2026 |
| Columns | `event_id` (`ev_000001`…), `event_time` (ISO 8601, UTC, milliseconds), `payment_id`, `merchant_id` (60 merchants), `amount_paise` (an integer: ₹1 is 100 paise), `method` (`upi`, `card`, `netbanking`), `status` |
| Statuses | Each payment is `created`, then `authorised` and `captured`; about 7% are `failed` after `created`; about 2% of captured payments are `refunded` 5 to 45 minutes later (192 failed and 56 refunded in this file) |
| Order | Sorted by `event_time`, which is the order a replay sends them |
| Licence | Made for the workbook and published with it, like the rest of the course |

## What's odd about it, on purpose

1. **A payment's status changes after it's written.** A table of payments (one row per payment, its latest status) needs updates, which is what makes copy-on-write and merge-on-read differ in milestone 3.
2. **Refunds arrive late,** up to 45 minutes after the capture, so a payment's row keeps changing after it looked finished.
3. **Amounts are integers in paise,** never floating-point rupees.
4. **Events near the end of the window are cut off:** a payment created at 11:59:58 may have no `captured` event in the file.

## Remake it

```bash
python make_feed.py
```
