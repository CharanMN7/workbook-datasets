"""A small model of a load balancer in front of app servers, for session 5.3.

A teaching model, not a measurement of any real system. Seeded randomness keeps
every run with the same settings identical.

What it models:
  - Requests arrive at RATE a second (and BURST_RATE during a burst). Most
    take FAST_MS of a server's time; a share SLOW_SHARE take SLOW_MS.
  - Each server works on one request at a time, first come first served.
  - The balancer picks a server for each request: "round_robin" (the next
    one in turn) or "least_outstanding" (the one with the fewest requests in
    progress or waiting).
  - Health checks every CHECK_EVERY seconds; a server that fails
    UNHEALTHY_AFTER checks in a row stops getting requests.
  - Autoscaling on average busy time, with a warm-up before a new server
    takes requests, and a floor and a ceiling on the number of servers.
  - A rate limit at the edge: a token bucket that answers 429 Too Many
    Requests when it is empty.
"""

import math
import random
from collections import deque


def _pct(xs, p):
    if not xs:
        return 0
    s = sorted(xs)
    k = max(0, min(len(s) - 1, math.ceil(p / 100 * len(s)) - 1))
    return s[k]


def run(
    policy="round_robin",
    servers=4,
    rate=40,
    seconds=300,
    slow_share=0.1,
    fast_ms=20,
    slow_ms=400,
    burst_start=None,
    burst_end=None,
    burst_rate=None,
    kill_at=None,
    kill_server=1,
    check_every=5,
    unhealthy_after=2,
    autoscale=False,
    target_busy=0.6,
    min_servers=2,
    max_servers=10,
    warmup_s=60,
    eval_every=10,
    rate_limit=None,
    bucket_size=None,
    timeout_ms=2000,
    seed=53,
):
    """Run the model; return a dict of readouts. Times are in milliseconds inside."""
    if policy not in ("round_robin", "least_outstanding"):
        raise ValueError('policy must be "round_robin" or "least_outstanding"')
    rng = random.Random(seed)
    end_ms = seconds * 1000

    # arrivals, generated up front
    arrivals = []
    t = 0.0
    while True:
        in_burst = burst_rate is not None and burst_start is not None and burst_start * 1000 <= t < burst_end * 1000
        r = burst_rate if in_burst else rate
        t += rng.expovariate(r) * 1000
        if t >= end_ms:
            break
        svc = slow_ms if rng.random() < slow_share else fast_ms
        arrivals.append((t, svc))

    class Server:
        def __init__(self, sid, ready_at):
            self.sid = sid
            self.ready_at = ready_at
            self.free_at = 0.0
            self.finishes = deque()
            self.alive = True
            self.in_rotation = ready_at <= 0
            self.fails = 0
            self.removed_at = None
            self.busy = {}  # second -> busy ms

    fleet = [Server(i, 0) for i in range(servers)]
    rr = 0
    lat = []
    failed = 0
    rejected = 0
    timed_out = 0
    removed_after_s = None
    next_check = check_every * 1000
    next_eval = eval_every * 1000
    timeline = {}
    tokens = float(bucket_size if bucket_size is not None else (rate_limit or 0))
    last_refill = 0.0
    killed = False

    def rotation(now):
        return [s for s in fleet if s.in_rotation]

    for at, svc in arrivals:
        # periodic jobs up to this arrival
        while next_check <= at or next_eval <= at or (kill_at is not None and not killed and kill_at * 1000 <= at):
            soonest = min(next_check, next_eval, kill_at * 1000 if (kill_at is not None and not killed) else math.inf)
            now = soonest
            if kill_at is not None and not killed and now == kill_at * 1000:
                fleet[kill_server].alive = False
                killed = True
                continue
            if now == next_check:
                for s in fleet:
                    if s.ready_at <= now and s.removed_at is None:
                        if not s.alive:
                            s.fails += 1
                            if s.in_rotation and s.fails >= unhealthy_after:
                                s.in_rotation = False
                                s.removed_at = now
                                if removed_after_s is None and kill_at is not None:
                                    removed_after_s = round((now - kill_at * 1000) / 1000, 1)
                        else:
                            s.fails = 0
                            if not s.in_rotation and s.removed_at is None:
                                s.in_rotation = True
                next_check += check_every * 1000
            if now == next_eval:
                if autoscale:
                    live = [s for s in fleet if s.in_rotation]
                    sec = int(now // 1000)
                    window = range(max(0, sec - 60), sec)
                    busy_ms = sum(s.busy.get(x, 0) for s in live for x in window)
                    avg = busy_ms / (max(1, len(live)) * 1000 * max(1, len(window)))
                    pending = [s for s in fleet if s.alive and not s.in_rotation and s.removed_at is None]
                    current = len(live) + len(pending)
                    desired = max(min_servers, min(max_servers, math.ceil(len(live) * avg / target_busy))) if live else min_servers
                    if desired > current:
                        for _ in range(desired - current):
                            fleet.append(Server(len(fleet), now + warmup_s * 1000))
                    elif desired < current and len(live) > min_servers and not pending:
                        victim = live[-1]  # scale in one at a time
                        victim.in_rotation = False
                        victim.removed_at = now
                for s in fleet:
                    if s.ready_at <= now and s.alive and s.removed_at is None and not s.in_rotation:
                        s.in_rotation = True
                next_eval += eval_every * 1000
            if int(now // 1000) % 10 == 0:
                timeline[int(now // 1000)] = len([s for s in fleet if s.in_rotation])

        # the edge: a token bucket
        if rate_limit is not None:
            cap = bucket_size if bucket_size is not None else rate_limit
            tokens = min(cap, tokens + (at - last_refill) / 1000 * rate_limit)
            last_refill = at
            if tokens < 1:
                rejected += 1
                continue
            tokens -= 1

        pool = rotation(at)
        if not pool:
            failed += 1
            continue
        if policy == "round_robin":
            s = pool[rr % len(pool)]
            rr += 1
        else:
            for x in pool:
                while x.finishes and x.finishes[0] <= at:
                    x.finishes.popleft()
            s = min(pool, key=lambda x: (len(x.finishes), x.sid))
        if not s.alive:
            failed += 1
            continue
        start = max(at, s.free_at)
        finish = start + svc
        s.free_at = finish
        s.finishes.append(finish)
        sec = int(start // 1000)
        s.busy[sec] = s.busy.get(sec, 0) + svc
        ms = finish - at
        if ms > timeout_ms:
            timed_out += 1
        lat.append(ms)

    return {
        "policy": policy,
        "requests": len(arrivals),
        "served": len(lat),
        "failed": failed,
        "rejected_429": rejected,
        "slower_than_2s": timed_out,
        "p50_ms": round(_pct(lat, 50)),
        "p95_ms": round(_pct(lat, 95)),
        "p99_ms": round(_pct(lat, 99)),
        "removed_after_s": removed_after_s,
        "servers_over_time": dict(sorted(timeline.items())),
        "servers_at_end": len([s for s in fleet if s.in_rotation]),
        "server_seconds": round(sum(
            (min(end_ms, s.removed_at if s.removed_at is not None else end_ms) - min(end_ms, s.ready_at)) / 1000
            for s in fleet
        )),
    }


def show(r):
    """Print the main readouts of one run."""
    print(f"{r['policy']}: {r['requests']:,} requests, {r['served']:,} served")
    print(f"latency p50 {r['p50_ms']} ms, p95 {r['p95_ms']} ms, p99 {r['p99_ms']} ms")
    print(f"slower than 2 s: {r['slower_than_2s']:,}")
    if r["failed"]:
        print(f"failed (sent to a dead server): {r['failed']:,}")
    if r["removed_after_s"] is not None:
        print(f"dead server taken out of rotation after {r['removed_after_s']} s")
    if r["rejected_429"]:
        print(f"answered 429 Too Many Requests: {r['rejected_429']:,}")


def sessions(store="memory", servers=3, users=30, requests_each=5, seed=54):
    """Users log in, then make more requests through a round-robin balancer.

    store="memory": each server keeps logins in its own memory.
    store="shared": every server reads logins from one shared store.
    Returns how many requests found the user logged out.
    """
    rng = random.Random(seed)
    memory = [set() for _ in range(servers)]
    shared = set()
    rr = 0
    logged_out = 0
    total = 0
    queue = [u for u in range(users) for _ in range(requests_each)]
    rng.shuffle(queue)
    started = set()
    for u in queue:
        s = rr % servers
        rr += 1
        known = memory[s] if store == "memory" else shared
        if u not in started:  # the first request logs in
            known.add(u)
            started.add(u)
            continue
        total += 1
        if u not in known:
            logged_out += 1
    return {"store": store, "requests_after_login": total, "logged_out": logged_out}
