"""A small model of a consumer that crashes, for session 5.4.

A teaching model, not Kafka. The "log" is a Python list of payment events
(synthetic, made up by this file), and an event's offset is its place in the
list. A consumer reads a batch from its committed offset, writes the batch to a
sink, and commits the offset after the batch. It can crash between the two
steps, then restart from the last committed offset.

Synthetic data: 40 UPI-style payments, each with two or three status events
(created, then success or failed, sometimes a refund). Amounts are in paise.
Nothing here describes a real person, bank or payment.
"""

import random

STATUSES_OK = ["created", "success"]
STATUSES_FAIL = ["created", "failed"]


def payment_events(n=40, seed=54, late=True):
    """Return the log: a list of event dicts in the order they were written.

    Each event has event_id, payment_id, version (1, 2, 3 per payment),
    status and amount_paise. With late=True, three payments have their
    "created" event written again after a newer event (a producer retry that
    arrived late), so an older version follows a newer one in the log.
    """
    rng = random.Random(seed)
    per_payment = []
    for i in range(n):
        pid = f"pay_{1001 + i}"
        amount = rng.choice([4900, 9900, 19900, 49900, 120000, 250000])
        path = list(STATUSES_OK if rng.random() < 0.8 else STATUSES_FAIL)
        if path[-1] == "success" and rng.random() < 0.15:
            path.append("refunded")
        per_payment.append([(pid, v + 1, s, amount) for v, s in enumerate(path)])
    # interleave the payments' events, keeping each payment's own order
    log = []
    cursors = [0] * n
    while any(cursors[i] < len(per_payment[i]) for i in range(n)):
        live = [i for i in range(n) if cursors[i] < len(per_payment[i])]
        i = live[0] if len(live) == 1 else rng.choice(live[: max(2, len(live) // 3)])
        log.append(per_payment[i][cursors[i]])
        cursors[i] += 1
    if late:
        for pid_index in (2, 9, 17):
            first = per_payment[pid_index][0]
            log.append(first)  # the late copy of version 1
    events = []
    for k, (pid, version, status, amount) in enumerate(log):
        events.append({
            "event_id": f"{pid}-v{version}",
            "payment_id": pid,
            "version": version,
            "status": status,
            "amount_paise": amount,
        })
    return events


def final_status(events):
    """The status each payment should end with: the one with its highest version."""
    best = {}
    for e in events:
        cur = best.get(e["payment_id"])
        if cur is None or e["version"] > cur["version"]:
            best[e["payment_id"]] = e
    return {pid: e["status"] for pid, e in sorted(best.items())}


def consume(events, write, mode="process_then_commit", batch_size=10, crash_after_batches=()):
    """Read the log in batches and call write(batch) for each.

    mode="process_then_commit": write the batch, then commit its offset.
    mode="commit_then_process": commit the offset, then write the batch.
    crash_after_batches: batch numbers (1, 2, 3 ...) after whose first step
    the consumer crashes; it restarts from the last committed offset, and
    doesn't crash at the same batch twice.

    Returns a dict: deliveries (how many times write() was handed an event),
    batches_written and restarts.
    """
    if mode not in ("process_then_commit", "commit_then_process"):
        raise ValueError('mode must be "process_then_commit" or "commit_then_process"')
    committed = 0
    crashes = set(crash_after_batches)
    batch_no = 0
    deliveries = 0
    written = 0
    restarts = 0
    while committed < len(events):
        batch_no += 1
        start = committed
        batch = events[start:start + batch_size]
        end = start + len(batch)
        crash = batch_no in crashes
        if mode == "process_then_commit":
            write(batch)
            deliveries += len(batch)
            written += 1
            if crash:
                crashes.discard(batch_no)
                restarts += 1
                batch_no -= 1  # the same batch number comes round again
                continue      # never committed: read the batch again
            committed = end
        else:
            committed = end
            if crash:
                crashes.discard(batch_no)
                restarts += 1
                continue      # committed but never written: the batch is lost
            write(batch)
            deliveries += len(batch)
            written += 1
    return {"deliveries": deliveries, "batches_written": written, "restarts": restarts}


def run(mode="process_then_commit", idempotent=False, crash_after_batches=(3, 7), batch_size=10):
    """Run the consumer into a simple sink and count what went wrong."""
    events = payment_events(late=False)
    if idempotent:
        sink = {}
        def write(batch):
            for e in batch:
                sink[e["event_id"]] = e
        rows = lambda: list(sink.values())
    else:
        sink = []
        def write(batch):
            sink.extend(batch)
        rows = lambda: sink
    stats = consume(events, write, mode=mode, batch_size=batch_size, crash_after_batches=crash_after_batches)
    ids = [e["event_id"] for e in rows()]
    expected = {e["event_id"] for e in events}
    return {
        "mode": mode,
        "idempotent": idempotent,
        "events_in_log": len(events),
        "rows_written": len(ids),
        "duplicates": len(ids) - len(set(ids)),
        "missing": len(expected - set(ids)),
        "restarts": stats["restarts"],
    }


def show(r):
    print(f"{r['mode']}, idempotent writes {'on' if r['idempotent'] else 'off'}, {r['restarts']} crashes")
    print(f"events in the log {r['events_in_log']}, rows written {r['rows_written']}")
    print(f"duplicates {r['duplicates']}, missing {r['missing']}")
