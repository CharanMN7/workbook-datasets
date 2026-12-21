"""Make the synthetic data for the Level 2 project "Payment reconciliation".

Everything here is made up: one small online shop's November 2026 orders and
refunds, its payment gateway's transaction report, and its bank statement. No
row describes a real payment, person or company. The gateway's columns follow
the shape Razorpay documents for its settlement reconciliation report
(entity_id, type, debit, credit, fee, tax, settlement_id, settlement_utr, with
amounts in paise): https://razorpay.com/docs/payments/settlements/reconciliation

Rules this made-up gateway follows:
- It settles captured payments T+2 working days after capture (Razorpay's
  standard domestic cycle: https://razorpay.com/docs/payments/settlements/).
- Working days are Monday to Saturday, except the second and fourth Saturdays
  (bank holidays in India since 1 Sep 2015). This calendar has no festival holidays.
- The contract fee is 2% of each payment, plus GST of 18% on the fee.
- A refund is deducted from the settlement on the next working day after it's created.
- A chargeback is deducted as an adjustment on the next working day after it's raised.
- Each settlement reaches the bank as one NEFT credit on the settlement day.

The planted faults are the project's answer key, listed at the bottom of this
file and printed when it runs. Reading them before you finish the project
spoils it.

Run with any Python 3.10+:  python make_data.py
It writes orders.csv, refunds.csv, gateway_report.csv and bank_statement.csv
next to itself. The same seed always writes the same files.
"""
import csv
import random
from datetime import date, datetime, timedelta
from pathlib import Path

HERE = Path(__file__).parent
rng = random.Random(20261130)
ALNUM = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789"
# Prices in paise: every price is a multiple of 100 paise, so 2% of it is a whole number of paise.
PRICES = [49900, 89900, 129900, 189900, 249900, 349900, 499900, 799900]
WEIGHTS = [14, 18, 16, 14, 14, 10, 9, 5]


def rid(prefix):
    return prefix + "_" + "".join(rng.choice(ALNUM) for _ in range(14))


def is_working(d):
    if d.weekday() == 6:  # Sunday
        return False
    if d.weekday() == 5 and (d.day - 1) // 7 in (1, 3):  # second and fourth Saturday
        return False
    return True


def add_working_days(d, n):
    while n:
        d += timedelta(days=1)
        if is_working(d):
            n -= 1
    return d


def next_working(d):
    return add_working_days(d, 1)


def half_up(num, den):
    """Round num/den to the nearest whole number, halves away from zero (as SQL's round does)."""
    return (2 * num + den) // (2 * den)


# --- payments: captured from 28 Oct to 2 Dec 2026 ---------------------------------
payments = []
day = date(2026, 10, 28)
order_no = 70000
while day <= date(2026, 12, 2):
    n = rng.randint(52, 80) if day.weekday() < 5 else rng.randint(70, 95)
    for _ in range(n):
        t = datetime(day.year, day.month, day.day, 7, 0) + timedelta(seconds=rng.randint(0, 16 * 3600))
        qty = rng.choice([1, 1, 1, 1, 2])
        amount = rng.choices(PRICES, WEIGHTS)[0] * qty
        method = rng.choices(["upi", "card", "netbanking"], [62, 29, 9])[0]
        payments.append({"payment_id": rid("pay"), "captured_at": t, "amount": amount, "method": method,
                         "status": "captured"})
    day += timedelta(days=1)
payments.sort(key=lambda p: p["captured_at"])
for p in payments:
    order_no += 1
    p["order_id"] = f"KH-{order_no}"

nov = [p for p in payments if p["captured_at"].month == 11]


def pick(d, k, method=None):
    pool = [p for p in nov if p["captured_at"].date() == d and (method is None or p["method"] == method)]
    return pool[k]


# --- planted faults ----------------------------------------------------------------
F_DUPLICATE = pick(date(2026, 11, 6), 11)                 # webhook delivered twice: the order row is in the export twice
F_FAILED = [pick(date(2026, 11, 3), 20, "upi"),          # shop marked paid from the checkout page; the gateway's
            pick(date(2026, 11, 16), 7, "upi"),          # payment failed and the customer's bank returned the money
            pick(date(2026, 11, 24), 3, "netbanking")]
F_NO_ORDER = pick(date(2026, 11, 19), 40)                # gateway captured it, but the shop has no order (webhook lost)
F_LATE = pick(date(2026, 11, 9), 15)                     # settled 2 working days later than T+2
F_CHARGEBACK = pick(date(2026, 11, 5), 4, "card")        # disputed by the customer's bank; deducted on 18 Nov
F_OVERCHARGE_DAYS = {date(2026, 11, 18), date(2026, 11, 19)}  # card payments charged 2.5% instead of 2%
F_MISSING_CREDIT_DAY = date(2026, 11, 20)                # this settlement never reached the bank
F_SPLIT_CREDIT_DAY = date(2026, 11, 25)                  # this settlement reached the bank in two credits, 25 and 26 Nov

for p in F_FAILED:
    p["status"] = "failed"

for p in payments:
    if p["status"] != "captured":
        p["fee"] = p["tax"] = 0
        p["settled_on"] = None
        continue
    rate = (25, 1000) if (p["method"] == "card" and p["captured_at"].date() in F_OVERCHARGE_DAYS) else (2, 100)
    p["fee"] = half_up(p["amount"] * rate[0], rate[1])
    p["tax"] = half_up(p["fee"] * 18, 100)
    p["settled_on"] = add_working_days(p["captured_at"].date(), 4 if p is F_LATE else 2)

# --- refunds: about 2% of November orders, plus a few October ones -------------------
refund_pool = [p for p in payments if p["status"] == "captured" and p is not F_NO_ORDER
               and date(2026, 10, 28) <= p["captured_at"].date() <= date(2026, 11, 29) and p is not F_CHARGEBACK]
refunds = []
for p in rng.sample(refund_pool, 46):
    created = p["captured_at"] + timedelta(days=rng.randint(1, 6), hours=rng.randint(0, 5), minutes=rng.randint(0, 59))
    if created.date() > date(2026, 11, 30):
        created = datetime(2026, 11, 30, 18, rng.randint(0, 59))
    amount = p["amount"] if rng.random() < 0.6 else rng.choice([10000, 20000, 25000, 50000])
    amount = min(amount, p["amount"])
    refunds.append({"refund_id": rid("rfnd"), "payment_id": p["payment_id"], "order_id": p["order_id"],
                    "created_at": created, "amount": amount, "settled_on": next_working(created.date())})
refunds.sort(key=lambda r: r["created_at"])

adjustments = [{"adjustment_id": rid("adj"), "payment_id": F_CHARGEBACK["payment_id"], "order_id": F_CHARGEBACK["order_id"],
                "dispute_id": rid("disp"), "created_at": datetime(2026, 11, 17, 15, 42), "amount": F_CHARGEBACK["amount"],
                "settled_on": date(2026, 11, 18)}]

# --- settlements: one per working day with anything to settle -------------------------
settle_days = sorted({p["settled_on"] for p in payments if p["settled_on"]} | {r["settled_on"] for r in refunds}
                     | {a["settled_on"] for a in adjustments})
settlement = {}
for d in settle_days:
    settlement[d] = {"id": f"setl_{d:%Y%m%d}" + "".join(rng.choice(ALNUM) for _ in range(6)),
                     "utr": f"UTRN{d:%y%m%d}" + "".join(rng.choice("0123456789") for _ in range(10)),
                     "at": datetime(d.year, d.month, d.day, 11, 0) + timedelta(minutes=rng.randint(0, 90))}

# --- the gateway's transaction report: settlements from 1 Nov to 4 Dec ---------------
END = date(2026, 12, 4)
rows = []
for p in payments:
    s = settlement.get(p["settled_on"])
    in_report = (s is not None and date(2026, 11, 1) <= p["settled_on"] <= END) or \
                (p["status"] == "failed")
    if not in_report:
        continue
    rows.append({"entity_id": p["payment_id"], "type": "payment", "payment_id": "", "order_receipt": p["order_id"],
                 "method": p["method"], "created_at": p["captured_at"], "status": p["status"],
                 "credit_paise": p["amount"] if p["status"] == "captured" else 0, "debit_paise": 0,
                 "fee_paise": p["fee"], "tax_paise": p["tax"], "dispute_id": "",
                 "settlement_id": s["id"] if s else "", "settlement_utr": s["utr"] if s else "",
                 "settled_at": s["at"] if s else None, "_amount": p["amount"]})
for r in refunds:
    if not date(2026, 11, 1) <= r["settled_on"] <= END:
        continue
    s = settlement[r["settled_on"]]
    rows.append({"entity_id": r["refund_id"], "type": "refund", "payment_id": r["payment_id"], "order_receipt": r["order_id"],
                 "method": "", "created_at": r["created_at"], "status": "processed", "credit_paise": 0,
                 "debit_paise": r["amount"], "fee_paise": 0, "tax_paise": 0, "dispute_id": "",
                 "settlement_id": s["id"], "settlement_utr": s["utr"], "settled_at": s["at"]})
for a in adjustments:
    s = settlement[a["settled_on"]]
    rows.append({"entity_id": a["adjustment_id"], "type": "adjustment", "payment_id": a["payment_id"],
                 "order_receipt": a["order_id"], "method": "", "created_at": a["created_at"], "status": "processed",
                 "credit_paise": 0, "debit_paise": a["amount"], "fee_paise": 0, "tax_paise": 0,
                 "dispute_id": a["dispute_id"], "settlement_id": s["id"], "settlement_utr": s["utr"], "settled_at": s["at"]})
rows.sort(key=lambda r: (r["settled_at"] or datetime(2100, 1, 1), r["created_at"]))
report_settlements = {r["settlement_utr"] for r in rows if r["settlement_utr"]}

# --- the bank statement: 1 Nov to 4 Dec ----------------------------------------------
lines = []
for d, s in settlement.items():
    if s["utr"] not in report_settlements:
        continue
    net = sum(r["credit_paise"] - r["debit_paise"] - r["fee_paise"] - r["tax_paise"]
              for r in rows if r["settlement_utr"] == s["utr"])
    if d == F_MISSING_CREDIT_DAY:
        continue
    narration = f"NEFT CR-{s['utr']}-GATEWAY SETTLEMENT"
    if d == F_SPLIT_CREDIT_DAY:
        part = half_up(net * 3, 5)
        lines.append((d, narration, s["utr"], 0, part))
        lines.append((d + timedelta(days=1), narration, s["utr"], 0, net - part))
    else:
        lines.append((d, narration, s["utr"], 0, net))
# money that has nothing to do with the gateway
lines.append((date(2026, 11, 2), "NEFT DR-RENT NOV 2026-SHOP PREMISES", "N306260011847201", 3500000, 0))
lines.append((date(2026, 11, 12), "NEFT DR-HANDLOOM WEAVERS COOP-INV 1182", "N316260021930514", 18450000, 0))
lines.append((date(2026, 11, 23), "UPI CR-WHOLESALE BUYER-DIRECT TRANSFER", "UPI/633019274615", 0, 2500000))
lines.append((date(2026, 11, 30), "SMS ALERT CHARGES NOV 2026", "", 5900, 0))
lines.sort(key=lambda x: (x[0], x[1].startswith("NEFT CR"), x[2]))
balance = 31274512  # opening balance in paise, made up

with open(HERE / "bank_statement.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["txn_date", "narration", "ref_no", "debit", "credit", "balance"])
    for d, narr, ref, dr, cr in lines:
        balance += cr - dr
        w.writerow([f"{d:%d/%m/%Y}", narr, ref, f"{dr / 100:.2f}" if dr else "", f"{cr / 100:.2f}" if cr else "",
                    f"{balance / 100:.2f}"])

with open(HERE / "gateway_report.csv", "w", newline="") as f:
    cols = ["entity_id", "type", "payment_id", "order_receipt", "method", "created_at", "status", "credit_paise",
            "debit_paise", "fee_paise", "tax_paise", "dispute_id", "settlement_id", "settlement_utr", "settled_at"]
    w = csv.writer(f)
    w.writerow(cols)
    for r in rows:
        w.writerow([r[c] if c not in ("created_at", "settled_at") else (f"{r[c]:%Y-%m-%d %H:%M:%S}" if r[c] else "")
                    for c in cols])

# --- the shop's own exports: November orders and refunds -----------------------------
shop_orders = [p for p in nov if p is not F_NO_ORDER]
with open(HERE / "orders.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["order_id", "payment_id", "paid_at", "method", "amount_paise", "status"])
    for p in shop_orders:
        row = [p["order_id"], p["payment_id"], f"{p['captured_at']:%Y-%m-%d %H:%M:%S}", p["method"], p["amount"], "paid"]
        w.writerow(row)
        if p is F_DUPLICATE:
            w.writerow(row)

with open(HERE / "refunds.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["refund_id", "order_id", "payment_id", "refunded_at", "amount_paise"])
    for r in refunds:
        if r["created_at"].month == 11:
            w.writerow([r["refund_id"], r["order_id"], r["payment_id"], f"{r['created_at']:%Y-%m-%d %H:%M:%S}", r["amount"]])

if __name__ == "__main__":
    print("Answer key (planted faults):")
    print(f"  duplicate order row      {F_DUPLICATE['order_id']} {F_DUPLICATE['payment_id']}")
    for p in F_FAILED:
        print(f"  payment failed           {p['order_id']} {p['payment_id']} {p['amount']}")
    print(f"  captured, no order       {F_NO_ORDER['order_id']} {F_NO_ORDER['payment_id']} {F_NO_ORDER['amount']}")
    print(f"  settled late             {F_LATE['order_id']} {F_LATE['payment_id']} on {F_LATE['settled_on']}")
    print(f"  chargeback               {F_CHARGEBACK['order_id']} {F_CHARGEBACK['payment_id']} {F_CHARGEBACK['amount']}")
    print(f"  fee overcharge (card)    captured on {sorted(F_OVERCHARGE_DAYS)}")
    print(f"  credit missing           settlement of {F_MISSING_CREDIT_DAY} {settlement[F_MISSING_CREDIT_DAY]['utr']}")
    print(f"  credit split in two      settlement of {F_SPLIT_CREDIT_DAY} {settlement[F_SPLIT_CREDIT_DAY]['utr']}")
    print(f"orders.csv {len(shop_orders) + 1} rows; refunds.csv {sum(r['created_at'].month == 11 for r in refunds)}; "
          f"gateway_report.csv {len(rows)}; bank_statement.csv {len(lines)}")
