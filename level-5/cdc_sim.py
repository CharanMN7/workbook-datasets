"""A synthetic change stream from a payments table, for the payments CDC project.

Everything here is made up by this file, with a fixed seed: no real person,
bank, merchant or payment. Run it twice with the same settings and you get the
same messages, byte for byte.

What it imitates: the messages Debezium's PostgreSQL connector writes to Kafka
for one table, `public.payments`, with Kafka Connect's JSON converter and
schemas turned off, and the table set to REPLICA IDENTITY FULL. Each message
has a key, {"id": ...}, and a value, the change event:

    {"before": {...} or None, "after": {...} or None,
     "source": {..., "lsn": 24000184, "txId": 812, "snapshot": "false"},
     "op": "c" | "u" | "d" | "r", "ts_ms": ..., "transaction": None}

`op` is c (create), u (update), d (delete) or r (read during the first
snapshot). A delete is followed by a tombstone: the same key with value None.
`source.lsn` is the change's position in PostgreSQL's write-ahead log; it only
goes up. Field names follow Debezium's documented event shape; the values, and
the exact set of `source` fields, are this file's own.

The story, 14 Dec 2026, 03:30 to 06:30 UTC (09:00 to 12:00 IST):

  - 30 payments already exist. The connector's first snapshot reads them (r).
  - New payments arrive as `pending` (c). Most become `success` or `failed`
    within seconds (u). A few `success` payments are `refunded` later (u).
    A few stay `pending`; the app deletes them after 30 minutes (d, then a
    tombstone).
  - At 05:00 UTC someone runs ALTER TABLE payments ADD COLUMN failure_reason.
    From then on every row image carries `failure_reason` (None unless the
    payment failed). Debezium needs no restart for this.
  - At about 04:45 UTC the connector restarts and sends its last 15 messages
    again (Debezium delivers at least once). They get new Kafka offsets but
    keep their old LSNs.
  - At 06:31 UTC an operator re-publishes 3 old messages from a dead-letter
    topic, where an earlier consumer had parked them. They are older than
    what the table holds now.

The topic has 3 partitions. A message's partition comes from its key (here
simply id % 3; Kafka hashes the key bytes), so one payment's messages stay in
order in one partition. Messages are listed in the order a consumer would
receive them.

    messages, source_rows = generate()           # the project's stream
    messages, source_rows = generate(seed=7)     # another, for tests
    write_files("data/level-5/cdc")              # the files in data/level-5/cdc/
"""

import json
import random
from datetime import datetime, timedelta, timezone

TOPIC = "shop.public.payments"
PARTITIONS = 3
START = datetime(2026, 12, 14, 3, 30, tzinfo=timezone.utc)
HOURS = 3
COLUMNS = ["id", "merchant_id", "amount_paise", "status", "created_at", "updated_at"]
NEW_COLUMN = "failure_reason"
REASONS = ["bank_timeout", "insufficient_funds", "risk_declined", "wrong_pin"]
MERCHANTS = ["m_chai_point", "m_book_nook", "m_city_pharma", "m_kirana_42", "m_metro_cabs", "m_tiffin_box"]
AMOUNTS = [2000, 4900, 9900, 15000, 24900, 49900, 120000, 350000]


def _iso(t):
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def generate(seed=2026, snapshot_rows=30, new_payments=120, schema_change=True,
             restart_replay=15, dlq_retry=True):
    """Return (messages, source_rows).

    messages: list of dicts {"topic", "partition", "offset", "key", "value"},
    in the order a consumer receives them. source_rows: the table as it
    stands after the last change, sorted by id: the answer key.
    """
    rng = random.Random(seed)
    table = {}          # id -> current row
    ops = []            # (time, id, op, before, after) in commit order
    pending_ops = []    # (time, kind, id) still to happen

    added_at = START + timedelta(minutes=90) if schema_change else None

    def image(row, t):
        img = {c: row[c] for c in COLUMNS}
        if added_at is not None and t >= added_at:
            img[NEW_COLUMN] = row.get(NEW_COLUMN)
        return img

    # rows that exist before the connector starts: the snapshot
    snap = []
    for i in range(snapshot_rows):
        pid = 5001 + i
        made = START - timedelta(minutes=rng.randint(5, 600))
        status = rng.choices(["success", "failed", "refunded", "pending"], [80, 12, 5, 3])[0]
        row = {"id": pid, "merchant_id": rng.choice(MERCHANTS), "amount_paise": rng.choice(AMOUNTS),
               "status": status, "created_at": _iso(made),
               "updated_at": _iso(made + timedelta(seconds=rng.randint(3, 60)))}
        table[pid] = row
        snap.append(pid)

    # new payments during the three hours
    next_id = 5001 + snapshot_rows
    span = HOURS * 3600 - 15 * 60
    arrivals = sorted(rng.randint(30, span) for _ in range(new_payments))
    for s in arrivals:
        t = START + timedelta(seconds=s)
        pending_ops.append((t, "create", next_id))
        r = rng.random()
        if r < 0.84:
            done = t + timedelta(seconds=rng.randint(2, 40))
            pending_ops.append((done, "success", next_id))
            if rng.random() < 0.06:
                pending_ops.append((done + timedelta(minutes=rng.randint(10, 50)), "refund", next_id))
        elif r < 0.96:
            pending_ops.append((t + timedelta(seconds=rng.randint(5, 60)), "fail", next_id))
        else:
            pending_ops.append((t + timedelta(minutes=30), "delete", next_id))
        next_id += 1
    pending_ops.sort(key=lambda x: (x[0], x[2]))

    for t, kind, pid in pending_ops:
        if t >= START + timedelta(hours=HOURS):
            continue
        if kind == "create":
            row = {"id": pid, "merchant_id": rng.choice(MERCHANTS), "amount_paise": rng.choice(AMOUNTS),
                   "status": "pending", "created_at": _iso(t), "updated_at": _iso(t)}
            if added_at is not None and t >= added_at:
                row[NEW_COLUMN] = None
            table[pid] = row
            ops.append((t, pid, "c", None, image(row, t)))
            continue
        if pid not in table:
            continue
        before = image(table[pid], t)
        row = dict(table[pid])
        if kind == "delete":
            del table[pid]
            ops.append((t, pid, "d", before, None))
            continue
        row["status"] = {"success": "success", "fail": "failed", "refund": "refunded"}[kind]
        row["updated_at"] = _iso(t)
        if added_at is not None and t >= added_at:
            row[NEW_COLUMN] = rng.choice(REASONS) if kind == "fail" else row.get(NEW_COLUMN)
        table[pid] = row
        ops.append((t, pid, "u", before, image(row, t)))

    # assign LSNs and transaction ids, then build the messages
    lsn = 24_000_000
    tx = 800
    snap_lsn = lsn
    offsets = [0] * PARTITIONS
    messages = []

    def emit(key_id, value):
        p = key_id % PARTITIONS
        m = {"topic": TOPIC, "partition": p, "offset": offsets[p], "key": {"id": key_id}, "value": value}
        offsets[p] += 1
        messages.append(m)
        return m

    def source(t, this_lsn, txid, snapshot):
        return {"version": "3.8.0.Final", "connector": "postgresql", "name": "shop",
                "ts_ms": int(t.timestamp() * 1000), "snapshot": snapshot, "db": "shop",
                "schema": "public", "table": "payments", "txId": txid, "lsn": this_lsn}

    snap_time = START
    for k, pid in enumerate(sorted(snap)):
        flag = "first" if k == 0 else ("last" if k == len(snap) - 1 else "true")
        emit(pid, {"before": None, "after": image(table_at_snapshot(snap, pid, ops, table), snap_time),
                   "source": source(snap_time, snap_lsn, tx, flag), "op": "r",
                   "ts_ms": int(snap_time.timestamp() * 1000) + 40 + k, "transaction": None})

    restart_at = START + timedelta(minutes=75)
    replayed = False
    for t, pid, op, before, after in ops:
        if restart_replay and not replayed and t >= restart_at:
            replayed = True
            again = [m for m in messages if m["value"] is None or m["value"]["op"] != "r"][-restart_replay:]
            for m in again:
                emit(m["key"]["id"], json.loads(json.dumps(m["value"])))
        lsn += rng.randint(56, 420)
        tx += 1
        value = {"before": before, "after": after, "source": source(t, lsn, tx, "false"),
                 "op": op, "ts_ms": int(t.timestamp() * 1000) + rng.randint(20, 900), "transaction": None}
        emit(pid, value)
        if op == "d":
            emit(pid, None)

    if dlq_retry:
        # three stale messages: a payment's first "pending" image after it
        # succeeded, a "success" image after a refund, and the "pending"
        # image of a payment the app has since deleted
        stale = []
        firsts = {}
        for m in messages:
            v = m["value"]
            if v and v["op"] in ("c", "u") and m["key"]["id"] not in firsts:
                firsts[m["key"]["id"]] = m
        current = {r["id"]: r for r in table.values()}
        deleted = [v["before"]["id"] for v in (m["value"] for m in messages) if v and v["op"] == "d"]
        succeeded = [i for i, r in sorted(current.items()) if r["status"] == "success" and i in firsts]
        refunded = [i for i, r in sorted(current.items()) if r["status"] == "refunded" and i in firsts]
        if succeeded:
            stale.append(firsts[succeeded[len(succeeded) // 2]])
        if refunded:
            pid = refunded[0]
            ups = [m for m in messages if m["value"] and m["value"]["op"] == "u" and m["key"]["id"] == pid
                   and m["value"]["after"]["status"] == "success"]
            if ups:
                stale.append(ups[0])
        if deleted:
            pid = deleted[0]
            if pid in firsts:
                stale.append(firsts[pid])
        for m in stale:
            emit(m["key"]["id"], json.loads(json.dumps(m["value"])))

    source_rows = []
    for pid in sorted(table):
        row = {c: table[pid][c] for c in COLUMNS}
        if added_at is not None:
            row[NEW_COLUMN] = table[pid].get(NEW_COLUMN)
        source_rows.append(row)
    return messages, source_rows


def table_at_snapshot(snap, pid, ops, table):
    """The row as the snapshot read it: before any change the stream carries."""
    for t, i, op, before, after in ops:
        if i == pid and before is not None:
            return {c: before[c] for c in COLUMNS}
    return {c: table[pid][c] for c in COLUMNS}


def write_files(folder, seed=2026):
    """Write payments.changes.jsonl and payments.source.csv into folder."""
    import csv
    from pathlib import Path
    out = Path(folder)
    out.mkdir(parents=True, exist_ok=True)
    messages, rows = generate(seed=seed)
    with open(out / "payments.changes.jsonl", "w", encoding="utf-8", newline="\n") as f:
        for m in messages:
            f.write(json.dumps(m, separators=(",", ":")) + "\n")
    with open(out / "payments.source.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()), lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k: ("" if v is None else v) for k, v in r.items()})
    return len(messages), len(rows)


if __name__ == "__main__":
    import sys
    print(write_files(sys.argv[1] if len(sys.argv) > 1 else "cdc"))
