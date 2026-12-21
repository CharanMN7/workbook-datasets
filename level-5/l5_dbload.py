"""A small model of one app database at peak, for session 5.1.

This is a teaching model, not a measurement of any real database. Every number
it prints comes from the arithmetic below, with seeded randomness so the same
settings always print the same results.

The model, one second at a time:
  - Users send requests to the primary database. Each needs USER_MS of CPU.
  - The primary has CORES cores, so CORES * 1000 ms of CPU each second.
  - Work that doesn't fit waits in a backlog. A request's latency is its own
    work, slowed as the CPU gets busy, plus the time to clear the backlog.
  - An analyst's report needs QUERY_CORES cores for QUERY_SECONDS seconds.
    Where it runs decides who pays for it:
      "primary"   it takes CPU from the users;
      "replica"   a read replica runs it; the replica pauses replaying changes
                  when the query needs rows the primary has cleaned up, and
                  cancels the query after MAX_STANDBY_DELAY seconds
                  (PostgreSQL's max_standby_streaming_delay, default 30 s);
      "warehouse" a copy loaded every night runs it; the answer is as old as
                  the last load.
"""

import random

DURATION = 300          # seconds simulated
CORES = 4               # primary database cores
USER_RPS = 520          # user requests a second at peak
USER_MS = 6             # CPU milliseconds each request needs
QUERY_START = 60        # second the analyst's report starts
QUERY_SECONDS = 120     # how long the report runs with its cores
QUERY_CORES = 1         # cores the report keeps busy while it runs
CONFLICT_AFTER = 15     # seconds into the report before replay first needs rows it holds
REPLAY_SPEED = 5        # the replica replays changes this many times faster than real time
TIMEOUT_MS = 2000       # a request slower than this counts as failed for the user


def _pct(values, p):
    s = sorted(values)
    if not s:
        return 0
    k = max(0, min(len(s) - 1, round(p / 100 * (len(s) - 1))))
    return s[k]


def run(where=None, max_standby_delay=30, now="15:00", last_load="02:00", seed=51):
    """Simulate DURATION seconds at peak. `where` is None, "primary", "replica" or "warehouse"."""
    if where not in (None, "primary", "replica", "warehouse"):
        raise ValueError('where must be None, "primary", "replica" or "warehouse"')
    rng = random.Random(seed)
    capacity = CORES * 1000
    backlog = 0.0
    lat = {"before": [], "during": [], "after": []}
    query_end = QUERY_START + QUERY_SECONDS
    query = {"where": where, "status": "not run", "seconds": 0}
    lag = 0.4
    lag_max = 0.0
    lag_series = []
    paused = False
    cancelled_at = None

    for t in range(DURATION):
        running = where is not None and QUERY_START <= t < query_end and cancelled_at is None
        phase = "before" if t < QUERY_START else ("during" if t < query_end else "after")

        # the primary
        avail = capacity - (QUERY_CORES * 1000 if (running and where == "primary") else 0)
        arrivals = USER_RPS * (1 + 0.04 * rng.gauss(0, 1))
        demand = arrivals * USER_MS
        backlog = max(0.0, backlog + demand - avail)
        busy = min(demand / avail, 0.95)
        base_ms = USER_MS / (1 - busy)
        wait_ms = backlog / avail * 1000
        for _ in range(20):  # 20 sampled requests a second
            lat[phase].append((base_ms + wait_ms) * rng.uniform(0.7, 1.6))

        # the replica
        if where == "replica":
            conflict = running and t >= QUERY_START + CONFLICT_AFTER
            if conflict and (max_standby_delay < 0 or lag < max_standby_delay):
                paused = True
                lag += 1.0
            else:
                if conflict:  # waited long enough: cancel the query, resume replay
                    cancelled_at = t
                paused = False
                lag = max(0.2 + 0.4 * rng.random(), lag - (REPLAY_SPEED - 1))
            lag_max = max(lag_max, lag)
        else:
            lag = 0.2 + 0.4 * rng.random()
        lag_series.append(round(lag, 1))

    if where is not None:
        if cancelled_at is not None:
            query["status"] = "cancelled"
            query["seconds"] = cancelled_at - QUERY_START
        else:
            query["status"] = "finished"
            query["seconds"] = QUERY_SECONDS

    def summary(xs):
        return {
            "p50_ms": round(_pct(xs, 50)),
            "p95_ms": round(_pct(xs, 95)),
            "timeouts_pct": round(100 * sum(x > TIMEOUT_MS for x in xs) / len(xs), 1),
        }

    nh, nm = map(int, now.split(":"))
    lh, lm = map(int, last_load.split(":"))
    age_h = ((nh * 60 + nm) - (lh * 60 + lm)) % (24 * 60) / 60
    return {
        "where": where,
        "users": {k: summary(v) for k, v in lat.items()},
        "query": query,
        "replica_lag_max_s": round(lag_max, 1) if where == "replica" else None,
        "replica_lag": lag_series if where == "replica" else None,
        "answer_age_h": round(age_h, 1) if where == "warehouse" else 0.0,
    }


def show(r):
    """Print a readout of one run."""
    u = r["users"]
    print(f"Report runs on: {r['where'] or 'nowhere (no report)'}")
    print(f"{'users':<26}{'before':>8}{'during':>8}{'after':>8}")
    for key, label in (("p50_ms", "p50 latency (ms)"), ("p95_ms", "p95 latency (ms)"), ("timeouts_pct", "slower than 2 s (%)")):
        print(f"{label:<26}{u['before'][key]:>8}{u['during'][key]:>8}{u['after'][key]:>8}")
    q = r["query"]
    if r["where"] is not None:
        print(f"report: {q['status']} after {q['seconds']} s")
    if r["replica_lag_max_s"] is not None:
        print(f"replica lag, worst: {r['replica_lag_max_s']} s")
    if r["where"] == "warehouse":
        print(f"answer is {r['answer_age_h']} hours old")
