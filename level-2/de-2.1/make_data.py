"""Make the synthetic tables for session 2.1's lab (Grain sentences).

Everything here is made up: a small online shop's payments and order lines,
three bank accounts' daily balances, three shops' monthly summaries, and a
payment app's hourly UPI counts. No row describes a real payment, person or
company.

Run with any Python 3.10+:  python make_data.py
"""
import csv
import random
from datetime import date, datetime, timedelta
from pathlib import Path

HERE = Path(__file__).parent
rng = random.Random(2026_12)
ALNUM = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789"


def write(name, header, rows):
    with open(HERE / name, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


# 1. payments: one row per payment attempt. Some orders were paid on the second try.
payments = []
start = datetime(2026, 12, 1, 9, 0)
for i in range(30):
    order = f"ORD-{2001 + i}"
    t = start + timedelta(hours=i * 5 + rng.randint(0, 3), minutes=rng.randint(0, 59))
    amount = rng.choice([49900, 79900, 129900, 249900])
    method = rng.choice(["UPI", "UPI", "UPI", "Card", "NetBanking"])
    if i % 7 == 3:  # a failed first try, then a captured retry
        payments.append(["pay_" + "".join(rng.choice(ALNUM) for _ in range(12)), order, f"{t:%Y-%m-%d %H:%M:%S}", method, amount, "failed"])
        t += timedelta(minutes=2)
    payments.append(["pay_" + "".join(rng.choice(ALNUM) for _ in range(12)), order, f"{t:%Y-%m-%d %H:%M:%S}", method, amount, "captured"])
write("payments.csv", ["payment_id", "order_id", "paid_at", "method", "amount_paise", "status"], payments)

# 2. order_lines: one row per line of an order. One order has the same product on two lines.
products = [("Cotton saree", 129900), ("Silk dupatta", 79900), ("Handloom towel", 24900), ("Kurta", 99900)]
lines = []
for i in range(20):
    order = f"ORD-{2001 + i}"
    chosen = rng.sample(products, rng.randint(1, 3))
    if i == 4:
        chosen = [products[0], products[2], products[0]]  # the same saree twice: a second line at a sale price
    for n, (name, price) in enumerate(chosen, start=1):
        if i == 4 and n == 3:
            price = 99900
        qty = rng.randint(1, 3)
        lines.append([order, n, name, qty, price, qty * price])
write("order_lines.csv", ["order_id", "line_no", "product", "quantity", "unit_price_paise", "line_total_paise"], lines)

# 3. daily_balances: each account's closing balance, one row per account per day
balances = []
bal = {"ACC-01": 2500000, "ACC-02": 900000, "ACC-03": 4100000}
for d in range(10):
    day = date(2026, 12, 1) + timedelta(days=d)
    for acc in bal:
        bal[acc] += rng.randint(-300000, 350000)
        balances.append([f"{day}", acc, bal[acc]])
write("daily_balances.csv", ["balance_date", "account_id", "balance_paise"], balances)

# 4. monthly_summary: one row per shop per month, already rolled up
summary = []
for m in ["2026-08", "2026-09", "2026-10", "2026-11"]:
    for shop in ["SHOP-A", "SHOP-B", "SHOP-C"]:
        orders = rng.randint(80, 400)
        revenue = orders * rng.randint(60000, 140000)
        repeat = rng.randint(15, 45)
        summary.append([m, shop, orders, revenue, revenue // orders, repeat])
write("monthly_summary.csv", ["month", "shop_id", "orders", "revenue_paise", "avg_order_value_paise", "repeat_customer_pct"], summary)

# 5. upi_hourly: one payment app's UPI attempts per hour, with the failure rate worked out per hour
hourly = []
for h in range(24):
    t = datetime(2026, 12, 15, h)
    for app in ["App P", "App Q"]:
        busy = 40 if 1 <= h <= 6 else 900 if 18 <= h <= 21 else 400
        n = rng.randint(busy // 2, busy)
        failed = rng.randint(0, max(1, n // 25)) + (6 if h == 3 else 0)
        hourly.append([f"{t:%Y-%m-%d %H:%M:%S}", app, n, failed, round(100 * failed / n, 2)])
write("upi_hourly.csv", ["hour_start", "app", "attempts", "failed", "failure_pct"], hourly)
print(len(payments), len(lines), len(balances), len(summary), len(hourly))
