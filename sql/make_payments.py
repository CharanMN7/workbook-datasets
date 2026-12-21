"""Make payments.sql and payments/*.csv: one month of UPI-style payments for
five made-up small merchants, for the SQL workbook (S.6, S.8, S.10, Lab 2).

Everything here is synthetic: the merchants, customers, handles, amounts,
references and times are invented. Handles end in @example, so none can
belong to a real person. Run with any Python 3.8 or later, from this folder:

    python3 make_payments.py

It writes payments.sql (for PostgreSQL) and payments/merchants.csv,
payments/orders.csv, payments/payments.csv (the same rows, for DuckDB).
The seed is fixed, so the output is the same on every run. The README.md
next to this file is the data card; it lists the problems planted on purpose.
"""

import csv
import random
from datetime import date, datetime, timedelta
from pathlib import Path

SEED = 20261130
rng = random.Random(SEED)

FIRST_DAY = date(2026, 11, 1)
LAST_DAY = date(2026, 11, 30)
# The gateway export was taken at 22:00 IST on 30 Nov 2026: nothing later is in it.
EXPORT_AT = datetime(2026, 11, 30, 22, 0, 0)
HERE = Path(__file__).resolve().parent

# merchant_id, name, city, category, joined_on
MERCHANTS = [
    (1, "Lakshmi Tiffin Centre", "Hyderabad", "food", date(2024, 3, 11)),
    (2, "Mehta Kirana Store", "Pune", "grocery", date(2023, 8, 2)),
    (3, "Fix-It Mobile Repairs", "Chennai", "repairs", date(2025, 1, 20)),
    (4, "Ward 12 Medicals", "Bengaluru", "pharmacy", date(2022, 11, 15)),
    (5, "Station Road Tea Stall", "Hyderabad", "food", date(2025, 6, 1)),
]

# opening windows (start hour, start minute, end hour, end minute), orders a day (low, high)
PROFILE = {
    1: ([(7, 0, 11, 0), (18, 0, 22, 0)], (6, 10)),
    2: ([(8, 0, 21, 30)], (4, 8)),
    3: ([(10, 30, 20, 0)], (1, 3)),
    4: ([(9, 0, 21, 45)], (3, 7)),
    5: ([(6, 30, 21, 0)], (7, 11)),
}

NAMES = """aarav aditi akash amit ananya anil anjali arjun asha ayesha bhavna chetan
deepa devi dinesh divya farhan gauri harish imran irfan jaya john kamala karan kavya
kiran lakshmi latha madhu mahesh manoj meena mohan nandini naveen neha nikhil
pooja prakash priya rahul rajesh ramesh rani ravi rekha rohit sameer sanjay
sara shalini shankar sneha sunil suresh swati tanvi uma varun venkat vijay yusuf""".split()


def amount_for(mid):
    if mid == 1:
        return rng.choice([40, 50, 60, 60, 70, 80, 80, 90, 100, 120, 150, 180, 220, 250])
    if mid == 2:
        return round(min(2600, max(60, rng.lognormvariate(5.6, 0.7))))
    if mid == 3:
        return rng.choice([299, 349, 499, 650, 899, 1200, 1500, 2400, 3800])
    if mid == 4:
        return round(rng.uniform(45, 1800), 2)
    return rng.choice([10, 12, 15, 20, 20, 24, 30, 30, 40, 45, 60, 90, 120])


def handles():
    pool = []
    seen = set()
    while len(pool) < 160:
        h = f"{rng.choice(NAMES)}{rng.randint(1, 99)}@example"
        if h not in seen:
            seen.add(h)
            pool.append((h, f"{rng.randint(0, 9999):04d}"))
    return pool


HANDLES = handles()
PHONE = dict(HANDLES)
# each merchant has its own regulars, with some overlap
REGULARS = {m[0]: rng.sample([h for h, _ in HANDLES], 45) for m in MERCHANTS}


def secs(lo, hi):
    return timedelta(seconds=rng.randint(lo, hi))


def make_orders():
    orders = []  # dicts: merchant_id, amount, created_at, handle
    day = FIRST_DAY
    while day <= LAST_DAY:
        for mid, (windows, (lo, hi)) in PROFILE.items():
            if mid == 3 and day.weekday() == 6:
                continue  # the repair shop is shut on Sundays
            n = rng.randint(lo, hi)
            for _ in range(n):
                sh, sm, eh, em = rng.choice(windows)
                start = datetime(day.year, day.month, day.day, sh, sm)
                end = datetime(day.year, day.month, day.day, eh, em)
                if day == LAST_DAY:
                    end = min(end, datetime(2026, 11, 30, 21, 30))
                if end <= start:
                    continue
                t = start + timedelta(seconds=rng.randint(0, int((end - start).total_seconds())))
                orders.append({"merchant_id": mid, "amount": amount_for(mid), "created_at": t,
                               "handle": rng.choice(REGULARS[mid])})
        day += timedelta(days=1)
    return orders


def main():
    orders = make_orders()

    # Planted orders (see the data card): placed explicitly so they exist.
    def add_order(mid, when, amount):
        o = {"merchant_id": mid, "amount": amount, "created_at": when, "handle": rng.choice(REGULARS[mid])}
        orders.append(o)
        return o

    stuck_old_retried = add_order(2, datetime(2026, 11, 9, 19, 42, 5), 865)
    stuck_old_unpaid = add_order(4, datetime(2026, 11, 21, 13, 7, 51), 412.30)
    stuck_new = add_order(1, datetime(2026, 11, 30, 21, 10, 12), 180)
    pending_recent = add_order(4, datetime(2026, 11, 30, 21, 48, 30), 236.75)
    # two customers paying the tiffin centre in the same second on 12 Nov
    same_a = add_order(1, datetime(2026, 11, 12, 19, 31, 7), 120)
    same_b = add_order(1, datetime(2026, 11, 12, 19, 31, 7), 90)
    same_b["handle"] = [h for h in REGULARS[1] if h != same_a["handle"]][0]

    orders.sort(key=lambda o: (o["created_at"], o["merchant_id"], o["amount"]))
    for i, o in enumerate(orders):
        o["order_id"] = 10001 + i

    payments = []  # dicts: order, created_at, events [(status, at)]

    def pay(o, created, events):
        p = {"order": o, "created_at": created, "events": events}
        payments.append(p)
        return p

    special = {id(x) for x in (stuck_old_retried, stuck_old_unpaid, stuck_new, pending_recent, same_a, same_b)}

    # Choose the orders that get double payments: spread over the month and the merchants.
    plain = [o for o in orders if id(o) not in special and o["created_at"].date() < date(2026, 11, 28)]
    doubles = []
    for mid, n in ((1, 2), (2, 2), (4, 2), (5, 1)):
        doubles += rng.sample([o for o in plain if o["merchant_id"] == mid], n)
    triple = rng.choice([o for o in plain if o["merchant_id"] == 2 and o not in doubles])
    double_ids = {id(o) for o in doubles} | {id(triple)}

    for o in orders:
        t0 = o["created_at"] + secs(2, 40)
        if o is same_a or o is same_b:
            t0 = o["created_at"] + timedelta(seconds=14)
            pay(o, t0, [("pending", t0), ("success", t0 + timedelta(seconds=6))])
        elif o is stuck_old_retried:
            pay(o, t0, [("pending", t0)])  # never resolved
            t1 = t0 + secs(80, 100)
            pay(o, t1, [("pending", t1), ("success", t1 + secs(3, 9))])
        elif o is stuck_old_unpaid or o is stuck_new or o is pending_recent:
            pay(o, t0, [("pending", t0)])
        elif id(o) in double_ids:
            # first payment hangs in pending, the customer pays again, then both succeed
            late = t0 + secs(150, 400)
            pay(o, t0, [("pending", t0), ("success", late)])
            t1 = t0 + secs(45, 110)
            if o is triple:
                late1 = t1 + secs(160, 300)
                pay(o, t1, [("pending", t1), ("success", late1)])
                t2 = t1 + secs(40, 80)
                pay(o, t2, [("pending", t2), ("success", t2 + secs(3, 15))])
            else:
                pay(o, t1, [("pending", t1), ("success", t1 + secs(3, 15))])
        else:
            r = rng.random()
            if r < 0.055:  # fails, then the retry works (or fails once more)
                f = t0 + secs(3, 40)
                pay(o, t0, [("pending", t0), ("failed", f)])
                t1 = f + secs(15, 120)
                if rng.random() < 0.85:
                    pay(o, t1, [("pending", t1), ("success", t1 + secs(2, 25))])
                else:
                    f1 = t1 + secs(3, 40)
                    pay(o, t1, [("pending", t1), ("failed", f1)])
                    t2 = f1 + secs(20, 90)
                    pay(o, t2, [("pending", t2), ("success", t2 + secs(2, 25))])
            elif r < 0.065:  # fails, and the customer pays some other way
                pay(o, t0, [("pending", t0), ("failed", t0 + secs(3, 40))])
            else:
                pay(o, t0, [("pending", t0), ("success", t0 + secs(2, 25))])

    # Refunds. Two of the double payments were already caught and refunded.
    refunds = []  # dicts: payment or None, payment_id override, merchant_id, amount, at, reason

    def refund(p, at, reason, amount=None):
        p["events"].append(("refunded", at))
        refunds.append({"payment": p, "merchant_id": p["order"]["merchant_id"],
                        "amount": amount if amount is not None else p["order"]["amount"],
                        "at": at, "reason": reason})

    def next_morning(t, days):
        d = t + timedelta(days=days)
        return datetime(d.year, d.month, d.day, rng.randint(10, 17), rng.randint(0, 59), rng.randint(0, 59))

    by_order = {}
    for p in payments:
        by_order.setdefault(id(p["order"]), []).append(p)
    caught = rng.sample(doubles, 2)
    for o in caught:
        dup = max(by_order[id(o)], key=lambda p: p["created_at"])
        refund(dup, next_morning(dup["created_at"], rng.randint(1, 2)), "duplicate payment")

    singles = [ps[0] for k, ps in by_order.items()
               if len(ps) == 1 and ps[0]["events"][-1][0] == "success"
               and ps[0]["order"]["merchant_id"] in (2, 3, 4)
               and ps[0]["created_at"].date() < date(2026, 11, 26)
               and k not in special]
    for p in rng.sample(singles, 12):
        reason = {2: "item returned", 3: "repair not done", 4: "item returned"}[p["order"]["merchant_id"]]
        refund(p, next_morning(p["created_at"], rng.randint(1, 4)), reason)

    for p in payments:
        assert all(at < EXPORT_AT for _, at in p["events"]), p
        p["status"] = p["events"][-1][0]

    payments.sort(key=lambda p: (p["created_at"], p["order"]["order_id"]))
    refs = set()
    for i, p in enumerate(payments):
        p["payment_id"] = 500001 + i
        while True:
            ref = f"{rng.randint(10**11, 10**12 - 1)}"
            if ref not in refs:
                refs.add(ref)
                p["reference"] = ref
                break

    # Refunds that match no payment: two with a payment id that doesn't exist,
    # one entered by hand with no payment id at all.
    max_id = payments[-1]["payment_id"]
    refunds.append({"payment": None, "pid": max_id + 8817, "merchant_id": 4, "amount": 318.40,
                    "at": datetime(2026, 11, 14, 12, 20, 44), "reason": "item returned"})
    refunds.append({"payment": None, "pid": max_id + 9025, "merchant_id": 2, "amount": 540,
                    "at": datetime(2026, 11, 23, 16, 5, 9), "reason": "item returned"})
    refunds.append({"payment": None, "pid": None, "merchant_id": 2, "amount": 150,
                    "at": datetime(2026, 11, 27, 11, 42, 30), "reason": "manual adjustment"})
    refunds.sort(key=lambda r: r["at"])

    events = []
    for p in payments:
        for status, at in p["events"]:
            events.append((at, p["payment_id"], status))
    events.sort()

    # S.6: make two merchants tie on one day's revenue, so RANK and DENSE_RANK
    # differ. Find the day (1 to 15 Nov) where two neighbouring merchants in the
    # day's ranking are closest, with a merchant ranked below them, and raise one
    # payment of the lower of the two (the kirana store or the medical shop) by the gap.
    best = None
    day = FIRST_DAY
    while day <= date(2026, 11, 15):
        rev = {}
        for p in payments:
            if p["status"] == "success" and p["created_at"].date() == day:
                rev[p["order"]["merchant_id"]] = rev.get(p["order"]["merchant_id"], 0) + p["order"]["amount"]
        ranked = sorted(rev.items(), key=lambda kv: -kv[1])
        for k in range(len(ranked) - 2):
            (m_hi, r_hi), (m_lo, r_lo) = ranked[k], ranked[k + 1]
            gap = round(r_hi - r_lo, 2)
            if m_lo in (2, 4) and 0 < gap and (best is None or gap < best[0]):
                best = (gap, day, m_hi, m_lo, r_hi)
        day += timedelta(days=1)
    gap, tie_day, m_hi, m_lo, r_hi = best
    bump = max((p for p in payments if p["status"] == "success" and p["created_at"].date() == tie_day
                and p["order"]["merchant_id"] == m_lo and len(by_order[id(p["order"])]) == 1),
               key=lambda p: p["order"]["amount"])
    bump["order"]["amount"] = round(bump["order"]["amount"] + gap, 2)

    def ts(t):
        return f"'{t:%Y-%m-%d %H:%M:%S}+05:30'"

    def lit(v):
        if v is None:
            return "NULL"
        if isinstance(v, str):
            return "'" + v.replace("'", "''") + "'"
        if isinstance(v, datetime):
            return ts(v)
        if isinstance(v, date):
            return f"'{v.isoformat()}'"
        return str(v)

    def money(v):
        return "NULL" if v is None else f"{v:.2f}"

    out = []
    w = out.append
    w("-- payments.sql: one month (1 to 30 Nov 2026) of UPI-style payments for five made-up small merchants.")
    w("-- SYNTHETIC DATA. The merchants, customers, handles, amounts, references and times are invented;")
    w("-- every handle ends in @example, so none can belong to a real person.")
    w("-- Made by make_payments.py (seed 20261130); data card: README.md in the same folder.")
    w("-- Runs on PostgreSQL 15 or later (the workbook runs it in PGlite). Times are India Standard Time.")
    w("")
    w("SET TIME ZONE 'Asia/Kolkata';")
    w("")
    w("DROP TABLE IF EXISTS refunds, payment_events, payments, orders, merchants, wallets;")
    w("")
    w("CREATE TABLE merchants (")
    w("  merchant_id integer PRIMARY KEY,")
    w("  name        text NOT NULL,")
    w("  city        text NOT NULL,")
    w("  category    text NOT NULL,")
    w("  joined_on   date NOT NULL")
    w(");")
    w("")
    w("-- One row per order a customer placed: what they owe the merchant.")
    w("CREATE TABLE orders (")
    w("  order_id    bigint PRIMARY KEY,")
    w("  merchant_id integer NOT NULL REFERENCES merchants,")
    w("  amount      numeric(10,2) NOT NULL,  -- rupees")
    w("  created_at  timestamptz NOT NULL")
    w(");")
    w("")
    w("-- One row per payment attempt. An order can have several: a retry gets a new payment_id.")
    w("-- status is the payment's latest status; payment_events holds every change.")
    w("CREATE TABLE payments (")
    w("  payment_id        bigint PRIMARY KEY,")
    w("  order_id          bigint NOT NULL REFERENCES orders,")
    w("  merchant_id       integer NOT NULL REFERENCES merchants,")
    w("  amount            numeric(10,2) NOT NULL,  -- rupees")
    w("  payer_handle      text NOT NULL,           -- a UPI-style handle; all end in @example")
    w("  payer_phone_last4 text NOT NULL,")
    w("  reference         text NOT NULL UNIQUE,    -- the 12-digit reference the customer's app shows")
    w("  status            text NOT NULL CHECK (status IN ('pending', 'success', 'failed', 'refunded')),")
    w("  created_at        timestamptz NOT NULL")
    w(");")
    w("")
    w("-- Every status change of every payment, as the gateway reported it.")
    w("CREATE TABLE payment_events (")
    w("  event_id   bigint PRIMARY KEY,")
    w("  payment_id bigint NOT NULL REFERENCES payments,")
    w("  status     text NOT NULL,")
    w("  event_at   timestamptz NOT NULL")
    w(");")
    w("")
    w("-- The gateway's refund report, loaded as it came: payment_id isn't checked against payments.")
    w("CREATE TABLE refunds (")
    w("  refund_id   integer PRIMARY KEY,")
    w("  payment_id  bigint,                  -- NULL when a refund was entered by hand")
    w("  merchant_id integer NOT NULL REFERENCES merchants,")
    w("  amount      numeric(10,2) NOT NULL CHECK (amount > 0),")
    w("  refunded_at timestamptz NOT NULL,")
    w("  reason      text NOT NULL")
    w(");")
    w("")
    w("-- Four customers' wallet balances in an app, for session S.8's transfers.")
    w("CREATE TABLE wallets (")
    w("  wallet_id    integer PRIMARY KEY,")
    w("  owner_handle text NOT NULL UNIQUE,")
    w("  balance      numeric(10,2) NOT NULL CHECK (balance >= 0)")
    w(");")
    w("")

    def insert(table, cols, rows):
        w(f"INSERT INTO {table} ({', '.join(cols)}) VALUES")
        for i, r in enumerate(rows):
            w("  (" + ", ".join(r) + ")" + ("," if i < len(rows) - 1 else ";"))
        w("")

    insert("merchants", ["merchant_id", "name", "city", "category", "joined_on"],
           [[str(m[0]), lit(m[1]), lit(m[2]), lit(m[3]), lit(m[4])] for m in MERCHANTS])
    insert("orders", ["order_id", "merchant_id", "amount", "created_at"],
           [[str(o["order_id"]), str(o["merchant_id"]), money(o["amount"]), lit(o["created_at"])] for o in orders])
    insert("payments", ["payment_id", "order_id", "merchant_id", "amount", "payer_handle", "payer_phone_last4",
                        "reference", "status", "created_at"],
           [[str(p["payment_id"]), str(p["order"]["order_id"]), str(p["order"]["merchant_id"]),
             money(p["order"]["amount"]), lit(p["order"]["handle"]), lit(PHONE[p["order"]["handle"]]),
             lit(p["reference"]), lit(p["status"]), lit(p["created_at"])] for p in payments])
    insert("payment_events", ["event_id", "payment_id", "status", "event_at"],
           [[str(i + 1), str(pid), lit(status), lit(at)] for i, (at, pid, status) in enumerate(events)])
    insert("refunds", ["refund_id", "payment_id", "merchant_id", "amount", "refunded_at", "reason"],
           [[str(i + 1), lit(r["payment"]["payment_id"] if r["payment"] else r.get("pid")), str(r["merchant_id"]),
             money(r["amount"]), lit(r["at"]), lit(r["reason"])] for i, r in enumerate(refunds)])
    insert("wallets", ["wallet_id", "owner_handle", "balance"],
           [["1", lit("asha@example"), "1200.00"], ["2", lit("bilal@example"), "300.00"],
            ["3", lit("chitra@example"), "5000.00"], ["4", lit("dev@example"), "0.00"]])
    (HERE / "payments.sql").write_text("\n".join(out), encoding="utf-8")

    # The same merchants, orders and payments as CSV, for DuckDB (session S.10).
    # Times are India Standard Time, written without an offset.
    d = HERE / "payments"
    d.mkdir(exist_ok=True)

    def write_csv(name, header, rows):
        with (d / name).open("w", newline="", encoding="utf-8") as f:
            cw = csv.writer(f, lineterminator="\n")
            cw.writerow(header)
            cw.writerows(rows)

    write_csv("merchants.csv", ["merchant_id", "name", "city", "category", "joined_on"],
              [[m[0], m[1], m[2], m[3], m[4].isoformat()] for m in MERCHANTS])
    write_csv("orders.csv", ["order_id", "merchant_id", "amount", "created_at"],
              [[o["order_id"], o["merchant_id"], f"{o['amount']:.2f}", f"{o['created_at']:%Y-%m-%d %H:%M:%S}"]
               for o in orders])
    write_csv("payments.csv", ["payment_id", "order_id", "merchant_id", "amount", "payer_handle",
                               "payer_phone_last4", "reference", "status", "created_at"],
              [[p["payment_id"], p["order"]["order_id"], p["order"]["merchant_id"], f"{p['order']['amount']:.2f}",
                p["order"]["handle"], PHONE[p["order"]["handle"]], p["reference"], p["status"],
                f"{p['created_at']:%Y-%m-%d %H:%M:%S}"] for p in payments])

    print(f"{len(orders)} orders, {len(payments)} payments, {len(events)} events, {len(refunds)} refunds; "
          f"tie on {tie_day}: merchants {m_hi} and {m_lo} at {r_hi:.2f} (bumped payment {bump['payment_id']} by {gap:.2f})")


if __name__ == "__main__":
    main()
