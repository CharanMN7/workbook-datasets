"""A synthetic month of usage events, for the usage-metering project.

Everything here is made up by this file, with a fixed seed: the company, its
20 customers and every event. Run it twice with the same settings and you get
the same rows.

The product (an illustration): an API that reads scanned documents. Each call
is one usage event, and its `pages` is the number of pages read. Customers
pay for pages each calendar month in India Standard Time (UTC+05:30).

Three things are modelled:

  1. The truth: every call the API gateway served in November 2026 (IST),
     with a few from the end of October and the start of December.
  2. The meter's log: what the billing consumer received from the queue
     between 1 Nov 00:00 IST and 5 Dec 00:00 IST, one row per delivery:
     event_id, customer_id, pages, event_time, received_time,
     kafka_partition, kafka_offset. Times are UTC, written like
     2026-11-03T10:15:22Z.
  3. The gateway's daily counters: requests and pages per customer per IST
     day, counted at the gateway itself.

Faults planted in the log, on purpose:

  - Retries: about 2% of events are delivered twice, with the same event_id
    and the same pages, a few seconds apart, under a new offset.
  - Lost events: about 0.5% of events never reach the meter. Only the
    gateway's counters show the gap. replay(customer_id, day) asks the
    gateway to send one customer-day again, from its own log.
  - A consumer outage on 12 Nov: partition 2 stops for 90 minutes and then
    catches up.
  - A burst at the month boundary: customer cus_07 runs a script that sends
    about 1,500 calls between 23:00 and 23:59 IST on 30 Nov. The queue falls
    behind, so many of them are received after midnight IST.
  - A stuck shipper: all of cus_12's calls from 28 Nov (IST) are delivered
    on 4 Dec, after the invoice cutoff.
  - Stragglers from October: calls made just before midnight IST on
    31 Oct, received just after it.

    log = read_log()                    # the meter's log, as dicts
    replay("cus_04", "2026-11-17")      # one customer-day, from the gateway
    write_files("data/level-5/metering")
"""

import random
from datetime import datetime, timedelta, timezone

IST = timedelta(hours=5, minutes=30)
UTC = timezone.utc
MONTH_START = datetime(2026, 11, 1, tzinfo=UTC) - IST       # 1 Nov 00:00 IST
MONTH_END = datetime(2026, 12, 1, tzinfo=UTC) - IST         # 1 Dec 00:00 IST
CUTOFF = datetime(2026, 12, 3, tzinfo=UTC) - IST            # 3 Dec 00:00 IST: the invoice run
LOG_END = datetime(2026, 12, 5, tzinfo=UTC) - IST           # 5 Dec 00:00 IST: when the log was exported
REPLAY_TIME = datetime(2026, 12, 2, 18, 0, tzinfo=UTC)      # 2 Dec 23:30 IST, before the cutoff
PARTITIONS = 4
CUSTOMERS = [f"cus_{i:02d}" for i in range(1, 21)]
# calls a day, roughly, for each customer
DAILY = [2, 6, 120, 15, 40, 9, 25, 3, 60, 12, 30, 18, 4, 75, 8, 22, 5, 35, 10, 50]

_cache = {}


def _iso(t):
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse(s):
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)


def ist_day(t):
    """The IST calendar day of a UTC time, as 'YYYY-MM-DD'."""
    return (t + IST).strftime("%Y-%m-%d")


def _calls(rng, customer, start, end, per_day):
    """Calls for one customer between start and end, busier in Indian daytime."""
    out = []
    day = start
    while day < end:
        n = max(0, int(rng.gauss(per_day, per_day ** 0.5 + 1)))
        for _ in range(n):
            while True:
                s = rng.randint(0, 86399)
                ist_hour = ((day + timedelta(seconds=s)) + IST).hour
                if 8 <= ist_hour <= 22 or rng.random() < 0.25:
                    break
            t = day + timedelta(seconds=s)
            if start <= t < end:
                pages = min(40, max(1, int(rng.expovariate(1 / 5)) + 1))
                out.append({"customer_id": customer, "pages": pages, "event_time": t})
        day += timedelta(days=1)
    return out


def generate(seed=2611):
    """Return (truth, log, counters). Cached per seed."""
    if seed in _cache:
        return _cache[seed]
    rng = random.Random(seed)

    truth = []
    for customer, per_day in zip(CUSTOMERS, DAILY):
        truth += _calls(rng, customer, MONTH_START, MONTH_END, per_day)
    # stragglers from the last minutes of 31 Oct IST
    for _ in range(12):
        t = MONTH_START - timedelta(seconds=rng.randint(1, 240))
        truth.append({"customer_id": rng.choice(CUSTOMERS[:10]), "pages": rng.randint(1, 6), "event_time": t,
                      "straggler": True})
    # the first hours of December, received before the log was exported
    for customer, per_day in zip(CUSTOMERS, DAILY):
        truth += _calls(rng, customer, MONTH_END, MONTH_END + timedelta(days=2), per_day)
    # cus_07's burst, 23:00 to 23:59 IST on 30 Nov
    burst_start = MONTH_END - timedelta(hours=1)
    for _ in range(1500):
        t = burst_start + timedelta(seconds=rng.randint(0, 3599))
        truth.append({"customer_id": "cus_07", "pages": rng.randint(1, 3), "event_time": t, "burst": True})

    truth.sort(key=lambda e: (e["event_time"], e["customer_id"]))
    for e in truth:
        e["event_id"] = "evt_" + format(rng.getrandbits(48), "012x")
        e["partition"] = CUSTOMERS.index(e["customer_id"]) % PARTITIONS

    # when the meter received each event
    stuck_day = "2026-11-28"
    stuck = [e for e in truth if e["customer_id"] == "cus_12" and ist_day(e["event_time"]) == stuck_day]
    stuck_ids = {e["event_id"] for e in stuck}
    outage_from = datetime(2026, 11, 12, 9, 0, tzinfo=UTC)
    outage_to = outage_from + timedelta(minutes=90)
    burst_lag = 0.0
    deliveries = []
    for e in truth:
        t = e["event_time"]
        if e.get("burst"):
            # the queue falls further behind as the burst goes on
            burst_lag = min(5400.0, burst_lag + rng.uniform(1.0, 6.0))
            got = t + timedelta(seconds=burst_lag)
        elif e["event_id"] in stuck_ids:
            got = datetime(2026, 12, 4, 4, 30, tzinfo=UTC) + timedelta(seconds=rng.randint(0, 120))
        elif e.get("straggler"):
            got = MONTH_START + timedelta(seconds=rng.randint(1, 300))
        elif e["partition"] == 2 and outage_from <= t < outage_to:
            got = outage_to + timedelta(seconds=rng.randint(5, 600))
        else:
            got = t + timedelta(milliseconds=rng.randint(300, 4000))
        e["first_received"] = got
        if rng.random() < 0.005 and not (e.get("burst") or e.get("straggler")) and e["event_id"] not in stuck_ids:
            e["lost"] = True
            continue
        deliveries.append((got, e))
        if rng.random() < 0.02:
            deliveries.append((got + timedelta(seconds=rng.randint(2, 30)), e))

    deliveries = [d for d in deliveries if MONTH_START <= d[0] < LOG_END]
    deliveries.sort(key=lambda d: (d[0], d[1]["event_id"]))
    offsets = [0] * PARTITIONS
    log = []
    for got, e in deliveries:
        p = e["partition"]
        log.append({"event_id": e["event_id"], "customer_id": e["customer_id"], "pages": e["pages"],
                    "event_time": _iso(e["event_time"]), "received_time": _iso(got.replace(microsecond=0)),
                    "kafka_partition": p, "kafka_offset": offsets[p]})
        offsets[p] += 1

    counters = {}
    for e in truth:
        if MONTH_START <= e["event_time"] < MONTH_END:
            k = (e["customer_id"], ist_day(e["event_time"]))
            n, pages = counters.get(k, (0, 0))
            counters[k] = (n + 1, pages + e["pages"])
    counter_rows = [{"customer_id": c, "day": d, "requests": n, "pages": p}
                    for (c, d), (n, p) in sorted(counters.items())]

    by_day = {}
    for e in truth:
        by_day.setdefault((e["customer_id"], ist_day(e["event_time"])), []).append(e)
    _cache[seed] = (truth, log, counter_rows)
    _cache[("by_day", seed)] = by_day
    return _cache[seed]


def read_log(seed=2611):
    """The meter's log: one dict per delivery, in the order received."""
    return [dict(r) for r in generate(seed)[1]]


def gateway_counters(seed=2611):
    """The gateway's own count of requests and pages per customer per IST day in November."""
    return [dict(r) for r in generate(seed)[2]]


def replay(customer_id, day, seed=2611):
    """Ask the gateway to send one customer's calls for one IST day again.

    Returns every call the gateway served that day, as log rows received at
    2 Dec 23:30 IST, including the ones the meter already has.
    """
    generate(seed)
    out = []
    for e in _cache[("by_day", seed)].get((customer_id, day), []):
        out.append({"event_id": e["event_id"], "customer_id": e["customer_id"], "pages": e["pages"],
                    "event_time": _iso(e["event_time"]), "received_time": _iso(REPLAY_TIME),
                    "kafka_partition": e["partition"], "kafka_offset": None})
    return out


def write_files(folder, seed=2611):
    """Write meter_log_2026-11.csv.gz and gateway_daily_2026-11.csv into folder."""
    import csv
    import gzip
    import io
    from pathlib import Path
    out = Path(folder)
    out.mkdir(parents=True, exist_ok=True)
    truth, log, counters = generate(seed)
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(log[0].keys()), lineterminator="\n")
    w.writeheader()
    w.writerows(log)
    with open(out / "meter_log_2026-11.csv.gz", "wb") as f:
        # mtime=0 keeps the file identical from run to run
        with gzip.GzipFile(fileobj=f, mode="wb", mtime=0, filename="") as gz:
            gz.write(buf.getvalue().encode("utf-8"))
    with open(out / "gateway_daily_2026-11.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(counters[0].keys()), lineterminator="\n")
        w.writeheader()
        w.writerows(counters)
    return len(log), len(counters)


if __name__ == "__main__":
    import sys
    print(write_files(sys.argv[1] if len(sys.argv) > 1 else "metering"))
