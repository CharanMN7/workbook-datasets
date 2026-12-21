"""Make the synthetic payment-event feed for the Iceberg small-files lab (Level 3).

Everything here is invented: merchants, payments, amounts and times. Each payment
is created, then authorised and captured, or it fails; a few captured payments
are refunded later. Two hours of events, 10:00 to 12:00 UTC on 21 Dec 2026.
The seed makes the output the same every time.

    python make_feed.py
"""
import csv
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

SEED = 3121
START = datetime(2026, 12, 21, 10, 0, tzinfo=timezone.utc)
END = START + timedelta(hours=2)
OUT = Path(__file__).parent / "payment-events.csv"


def main():
    rng = random.Random(SEED)
    merchants = [f"m{n:03d}" for n in range(1, 61)]
    events = []
    t = START
    n = 0
    while True:
        t += timedelta(seconds=rng.expovariate(1 / 2.6))   # a new payment about every 2.6 seconds
        if t >= END:
            break
        n += 1
        pid = f"pay_{n:05d}"
        merchant = rng.choice(merchants)
        amount = rng.choice([1000, 2000, 4900, 9900, 15000, 25000, 49900, 120000]) + 100 * rng.randrange(50)
        method = rng.choices(["upi", "card", "netbanking"], weights=[80, 15, 5])[0]
        steps = [("created", t)]
        at = t + timedelta(seconds=1 + rng.expovariate(1 / 4))
        if rng.random() < 0.07:
            steps.append(("failed", at))
        else:
            steps.append(("authorised", at))
            at += timedelta(seconds=1 + rng.expovariate(1 / 20))
            steps.append(("captured", at))
            if rng.random() < 0.03:
                steps.append(("refunded", at + timedelta(minutes=5 + rng.randrange(40))))
        for status, when in steps:
            if when < END:
                events.append((when, pid, merchant, amount, method, status))
    events.sort()
    with OUT.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["event_id", "event_time", "payment_id", "merchant_id", "amount_paise", "method", "status"])
        for i, (when, pid, merchant, amount, method, status) in enumerate(events, 1):
            w.writerow([f"ev_{i:06d}", when.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z", pid, merchant, amount, method, status])
    print(OUT.name, len(events), "events,", n, "payments,", OUT.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
