"""Make the synthetic data for session 2.5 (Proving two systems agree).

Everything here is made up: an online shop's November 2026 orders, its payment
gateway's settlement report, and its bank statement. Field names follow the
shapes payment gateways document (Razorpay's settlement recon rows carry
payment ids, fees, tax, settlement ids and UTRs, with amounts in paise:
https://razorpay.com/docs/payments/settlements/reconciliation), but no row
describes a real payment, person or company.

Run with any Python 3.10+:  python make_data.py
It writes orders.csv, gateway_settlements.csv and bank_credits.csv next to
itself. The planted faults are listed in README.md (the answer key).
"""
import csv
import random
from datetime import date, datetime, timedelta
from pathlib import Path

HERE = Path(__file__).parent
rng = random.Random(2026_11)

PRICES = [49900, 79900, 99900, 129900, 149900, 199900, 249900, 349900]
ALNUM = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789"


def pay_id():
    return "pay_" + "".join(rng.choice(ALNUM) for _ in range(12))


def fee_of(gross):
    fee = round(gross * 2 / 100)  # 2% fee in this made-up data
    tax = round(fee * 18 / 100)  # tax on the fee, 18% in this made-up data
    return fee, tax


# Orders paid from 31 Oct to 30 Nov 2026. The shop's export covers November only;
# the 31 Oct payments appear only in the gateway's November settlement report.
orders = []
n = 11000
day = date(2026, 10, 31)
while day <= date(2026, 11, 30):
    for _ in range(rng.randint(14, 24)):
        t = datetime(day.year, day.month, day.day, 9, 0) + timedelta(minutes=rng.randint(0, 14 * 60 + 29))
        amount = rng.choice(PRICES) * rng.choice([1, 1, 1, 2])
        orders.append({"payment_id": pay_id(), "paid_at": t, "amount_paise": amount})
    day += timedelta(days=1)
orders.sort(key=lambda o: o["paid_at"])
for o in orders:
    n += 1
    o["order_id"] = f"ORD-{n}"


def first_on(d, skip=0):
    return [o for o in orders if o["paid_at"].date() == d][skip]


# Planted faults (the answer key in README.md)
dup = first_on(date(2026, 11, 7), 3)  # a duplicate webhook: the order row appears twice
missing = first_on(date(2026, 11, 12), 5)  # marked paid by the shop, never captured by the gateway
double = first_on(date(2026, 11, 18), 2)  # the customer paid twice; the shop kept the first payment
short = first_on(date(2026, 11, 21), 4)  # the gateway captured ₹50 less than the order
refunded = first_on(date(2026, 11, 9), 6)  # a partial refund of ₹500, settled on 15 Nov
late = first_on(date(2026, 11, 24), 1)  # settled four days after payment, not the next day

gateway = []
for o in orders:
    if o is missing:
        continue
    gross = o["amount_paise"] - (5000 if o is short else 0)
    fee, tax = fee_of(gross)
    lag = 4 if o is late else 1
    gateway.append({"payment_id": o["payment_id"], "type": "payment", "paid_at": o["paid_at"],
                    "settled_on": o["paid_at"].date() + timedelta(days=lag), "amount_paise": gross,
                    "fee_paise": fee, "tax_paise": tax})
    if o is double:
        t2 = o["paid_at"] + timedelta(minutes=3)
        gateway.append({"payment_id": pay_id(), "type": "payment", "paid_at": t2,
                        "settled_on": t2.date() + timedelta(days=1), "amount_paise": gross,
                        "fee_paise": fee, "tax_paise": tax})
    if o is refunded:
        gateway.append({"payment_id": o["payment_id"], "type": "refund", "paid_at": datetime(2026, 11, 14, 16, 5),
                        "settled_on": date(2026, 11, 15), "amount_paise": -50000, "fee_paise": 0, "tax_paise": 0})

# The gateway's November report: everything settled from 1 to 30 Nov
gateway = [g for g in gateway if date(2026, 11, 1) <= g["settled_on"] <= date(2026, 11, 30)]
gateway.sort(key=lambda g: (g["settled_on"], g["paid_at"]))
utr = {}
for g in gateway:
    d = g["settled_on"]
    if d not in utr:
        utr[d] = f"UTR{d:%Y%m%d}{rng.randint(100000, 999999)}"
    g["settlement_id"] = f"setl_{d:%Y%m%d}"
    g["utr"] = utr[d]

# The bank statement: one credit per settlement, except two planted faults
bank = []
for d in sorted(utr):
    net = sum(g["amount_paise"] - g["fee_paise"] - g["tax_paise"] for g in gateway if g["settled_on"] == d)
    if d == date(2026, 11, 14):
        continue  # this settlement's credit never reached the bank
    if d == date(2026, 11, 26):
        part = round(net * 0.6)
        bank.append({"credit_date": d, "utr": utr[d], "amount_paise": part, "narration": f"NEFT CR GATEWAY SETTLEMENT {utr[d]} PART 1"})
        bank.append({"credit_date": d + timedelta(days=1), "utr": utr[d], "amount_paise": net - part, "narration": f"NEFT CR GATEWAY SETTLEMENT {utr[d]} PART 2"})
        continue
    bank.append({"credit_date": d, "utr": utr[d], "amount_paise": net, "narration": f"NEFT CR GATEWAY SETTLEMENT {utr[d]}"})

shop = [o for o in orders if o["paid_at"].date() >= date(2026, 11, 1)]
i = shop.index(dup)
shop.insert(i + 1, dict(dup))

with open(HERE / "orders.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["order_id", "payment_id", "paid_at", "amount_paise"])
    for o in shop:
        w.writerow([o["order_id"], o["payment_id"], f"{o['paid_at']:%Y-%m-%d %H:%M:%S}", o["amount_paise"]])

with open(HERE / "gateway_settlements.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["payment_id", "type", "paid_at", "amount_paise", "fee_paise", "tax_paise", "settlement_id", "settled_on", "utr"])
    for g in gateway:
        w.writerow([g["payment_id"], g["type"], f"{g['paid_at']:%Y-%m-%d %H:%M:%S}", g["amount_paise"], g["fee_paise"],
                    g["tax_paise"], g["settlement_id"], g["settled_on"], g["utr"]])

with open(HERE / "bank_credits.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["credit_date", "utr", "amount_paise", "narration"])
    for b in bank:
        w.writerow([b["credit_date"], b["utr"], b["amount_paise"], b["narration"]])

print("planted:")
for name, o in [("duplicate", dup), ("missing at gateway", missing), ("paid twice", double), ("short", short),
                ("refunded", refunded), ("late", late)]:
    print(f"  {name:<20} {o['order_id']} {o['payment_id']} {o['paid_at']} {o['amount_paise']}")
print(f"orders rows {len(shop)}, gateway rows {len(gateway)}, bank rows {len(bank)}")
