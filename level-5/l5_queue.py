"""A small model of a partitioned log and a classic consumer group, for session 5.2.

A teaching model, not Kafka. It moves events in steps of 0.1 seconds, as
amounts rather than one object per event, so a half-hour run with millions of
events stays fast in the browser. Seeded randomness keeps every run with the
same settings identical.

What it models:
  - A producer writes BASE_RATE events a second, and BURST_X times that during
    a burst. Each event's key decides its partition, so a hot key's events all
    land in one partition.
  - A classic consumer group: each partition is read by exactly one consumer;
    consumer i gets partitions i, i + consumers, i + 2 * consumers ...; a
    consumer with no partition sits idle.
  - Each event takes PROCESS_MS of a consumer's time. A consumer splits its
    time between its partitions that have events waiting.
  - Optional: events that always fail ("poison" events), a dead-letter queue
    after N attempts, retention that deletes unread events, and a bounded
    buffer that makes the producer wait (back-pressure).
"""

import random
from collections import deque

TICK = 0.1  # seconds per step


def _weighted_pct(buckets, p):
    total = sum(buckets.values())
    if total <= 0:
        return 0.0
    target = p / 100 * total
    run = 0.0
    keys = sorted(buckets)
    for v in keys:
        run += buckets[v]
        if run >= target - 1e-9:
            return v
    return keys[-1]


def run(
    partitions=4,
    consumers=1,
    seconds=1800,
    base_rate=150,
    burst_start=300,
    burst_seconds=300,
    burst_x=10,
    process_ms=2.0,
    hot_key_share=0.0,
    fail_rate=0.0,
    dlq_after=None,
    retry_ms=5.0,
    retention_s=None,
    max_buffer=None,
    seed=52,
):
    """Run the model and return a dict of readouts."""
    if partitions < 1 or consumers < 1:
        raise ValueError("partitions and consumers must be at least 1")
    rng = random.Random(seed)
    P, C = int(partitions), int(consumers)
    owned = [[p for p in range(P) if p % C == c] for c in range(C)]
    idle = sum(1 for o in owned if not o)
    hot = 0 if hot_key_share > 0 else None  # the hot key hashes to partition 0

    queues = [deque() for _ in range(P)]   # each item: [tick produced, events]
    backlog = [0.0] * P
    done = [0.0] * P                       # events handled per partition (for poison spacing)
    next_poison = [(1 / fail_rate if fail_rate > 0 else None) for _ in range(P)]
    retry_spent = [0.0] * P               # ms spent on the current poison event
    blocked = [False] * P
    lat = {}                               # latency in seconds -> events
    produced = processed = lost = dlq = 0.0
    held_back = 0.0
    producer_wait_ticks = 0
    max_lag = 0.0
    max_lag_part = [0.0] * P
    lag_at = {}
    caught_up_at = None
    n_ticks = int(round(seconds / TICK))
    burst_end = burst_start + burst_seconds

    for k in range(n_ticks):
        t = k * TICK
        rate = base_rate * (burst_x if burst_start <= t < burst_end else 1)
        want = rate * TICK + held_back
        if max_buffer is not None:
            room = max(0.0, max_buffer - sum(backlog))
            sent = min(want, room)
            held_back = want - sent
            if held_back > 1e-9:
                producer_wait_ticks += 1
        else:
            sent, held_back = want, 0.0
        # split this tick's events over partitions by key
        shares = []
        for p in range(P):
            s = (1 - hot_key_share) / P * (1 + 0.1 * rng.gauss(0, 1))
            if p == hot:
                s += hot_key_share
            shares.append(max(0.0, s))
        tot = sum(shares)
        for p in range(P):
            n = sent * shares[p] / tot
            if n > 0:
                queues[p].append([k, n])
                backlog[p] += n
                produced += n

        # retention: unread events older than retention_s are deleted
        if retention_s is not None:
            cutoff = k - retention_s / TICK
            for p in range(P):
                q = queues[p]
                while q and q[0][0] < cutoff and not blocked[p]:
                    lost += q[0][1]
                    backlog[p] -= q[0][1]
                    q.popleft()

        # consumers
        for c in range(C):
            parts = owned[c]
            if not parts:
                continue
            budget = TICK * 1000  # ms this tick
            stuck = [p for p in parts if blocked[p]]
            if stuck:  # a poison event with nowhere to go: the consumer retries it forever
                continue
            active = [p for p in parts if backlog[p] > 1e-9]
            alloc = {p: 0.0 for p in active}
            left = budget
            while active and left > 1e-9:
                share = left / len(active)
                nxt = []
                for p in active:
                    need = backlog[p] * process_ms - alloc[p]
                    give = min(share, need)
                    alloc[p] += give
                    left -= give
                    if need - give > 1e-9:
                        nxt.append(p)
                if len(nxt) == len(active):
                    break
                active = nxt
            for p, ms in alloc.items():
                while ms > 1e-9 and backlog[p] > 1e-9 and not blocked[p]:
                    can = ms / process_ms
                    if next_poison[p] is not None and done[p] + can >= next_poison[p]:
                        before = max(0.0, next_poison[p] - done[p])
                        can = min(can, before)
                    else:
                        before = None
                    q = queues[p]
                    take = min(can, backlog[p])
                    got = 0.0
                    while take - got > 1e-9 and q:
                        tk, n = q[0]
                        use = min(n, take - got)
                        key = round((k - tk) * TICK + TICK, 1)
                        lat[key] = lat.get(key, 0.0) + use
                        got += use
                        if use >= n - 1e-12:
                            q.popleft()
                        else:
                            q[0][1] = n - use
                    backlog[p] -= got
                    done[p] += got
                    processed += got
                    ms -= got * process_ms
                    if before is not None and done[p] >= next_poison[p] - 1e-9 and backlog[p] > 1e-9:
                        # the next event is poison
                        if dlq_after is None:
                            blocked[p] = True
                            break
                        cost = dlq_after * (process_ms + retry_ms)
                        spend = min(ms, cost - retry_spent[p])
                        retry_spent[p] += spend
                        ms -= spend
                        if retry_spent[p] >= cost - 1e-9:
                            retry_spent[p] = 0.0
                            q = queues[p]
                            tk, n = q[0]
                            if n <= 1 + 1e-9:
                                q.popleft()
                            else:
                                q[0][1] = n - 1
                            backlog[p] -= min(1.0, backlog[p])
                            done[p] += 1
                            dlq += 1
                            next_poison[p] += 1 / fail_rate
                    if got < 1e-9 and before is None:
                        break

        lag = sum(backlog)
        for p in range(P):
            max_lag_part[p] = max(max_lag_part[p], backlog[p])
        max_lag = max(max_lag, lag)
        if abs(t - round(t)) < 1e-9 and int(round(t)) % 60 == 0:
            lag_at[int(round(t))] = round(lag)
        if t >= burst_end and caught_up_at is None and lag < rate * 1.0:
            caught_up_at = round(t)

    return {
        "partitions": P,
        "consumers": C,
        "idle_consumers": idle,
        "produced": round(produced),
        "processed": round(processed),
        "lost_to_retention": round(lost),
        "in_dlq": round(dlq),
        "blocked_partitions": [p for p in range(P) if blocked[p]],
        "max_lag": round(max_lag),
        "max_lag_by_partition": [round(x) for x in max_lag_part],
        "final_lag": round(sum(backlog)),
        "p50_s": round(_weighted_pct(lat, 50), 1),
        "p95_s": round(_weighted_pct(lat, 95), 1),
        "caught_up_at_s": caught_up_at,
        "producer_waited_s": round(producer_wait_ticks * TICK),
        "consumer_seconds": C * int(seconds),
        "lag_every_minute": lag_at,
    }


def _n(x):
    return f"{x:,} event" + ("" if x == 1 else "s")


def show(r):
    """Print the main readouts of one run."""
    print(f"partitions {r['partitions']}, consumers {r['consumers']} ({r['idle_consumers']} idle)")
    print(f"events produced {r['produced']:,}, processed {r['processed']:,}")
    print(f"worst lag {_n(r['max_lag'])}; lag at the end {_n(r['final_lag'])}")
    print(f"worst lag by partition {r['max_lag_by_partition']}")
    print(f"latency p50 {r['p50_s']} s, p95 {r['p95_s']} s")
    caught = r["caught_up_at_s"]
    print(f"caught up after the burst at {caught} s" if caught is not None else "never caught up")
    if r["lost_to_retention"]:
        print(f"deleted by retention before anyone read them: {r['lost_to_retention']:,}")
    if r["blocked_partitions"] or r["in_dlq"]:
        print(f"blocked partitions {r['blocked_partitions']}; in the dead-letter queue {r['in_dlq']:,}")
    if r["producer_waited_s"]:
        print(f"the producer was told to wait for {r['producer_waited_s']} s")
    print(f"consumer-seconds {r['consumer_seconds']:,}")
