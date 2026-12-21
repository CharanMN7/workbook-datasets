"""Make shop.sql: two months of a made-up kirana shop, for the SQL workbook.

Everything here is synthetic: the shop, its customers, its products, prices
and sales are invented. Run with any Python 3.8 or later:

    python3 make_shop.py > shop.sql

The seed is fixed, so the output is the same on every run. The README.md
next to this file is the data card; it lists the problems planted on purpose.
"""

import random
from datetime import date, timedelta

SEED = 20261201
rng = random.Random(SEED)

FIRST_DAY = date(2026, 10, 1)
LAST_DAY = date(2026, 11, 30)

# product_id, name, category, selling price (rupees), popularity weight
PRODUCTS = [
    (1, "Sona masoori rice 5 kg", "rice", 340, 6),
    (2, "Sona masoori rice 1 kg", "rice", 72, 9),
    (3, "Basmati rice 1 kg", "rice", 145, 3),
    (4, "Idli rice 1 kg", "rice", 58, 5),
    (5, "Poha 500 g", "rice", 38, 4),
    (6, "Toor dal 1 kg", "dal", 165, 6),
    (7, "Moong dal 1 kg", "dal", 128, 3),
    (8, "Chana dal 1 kg", "dal", 96, 4),
    (9, "Urad dal 500 g", "dal", 74, 4),
    (10, "Masoor dal 1 kg", "dal", 105, 2),
    (11, "Chakki atta 5 kg", "flour", 265, 5),
    (12, "Chakki Atta 10 kg", "flour", 510, 0),  # never sold
    (13, "Multigrain ATTA 1 kg", "flour", 69, 2),
    (14, "Besan 500 g", "flour", 62, 3),
    (15, "Rava 1 kg", "flour", 54, 4),
    (16, "Maida 1 kg", "flour", 48, 2),
    (17, "Sunflower oil 1 L", "oil", 155, 7),
    (18, "Groundnut oil 1 L", "oil", 210, 4),
    (19, "Mustard oil 1 L", "oil", 178, 0),  # never sold
    (20, "Ghee 500 ml", "oil", 330, 2),
    (21, "Turmeric powder 100 g", "spices", 32, 4),
    (22, "Chilli powder 200 g", "spices", 66, 3),
    (23, "Jeera 100 g", "spices", 45, 3),
    (24, "Garam masala 50 g", "spices", 40, 0),  # never sold
    (25, "Salt 1 kg", "staples", 28, 6),
    (26, "Sugar 1 kg", "staples", 46, 9),
    (27, "Tea powder 250 g", "staples", 135, 5),
    (28, "Jaggery 1 kg", "staples", 70, 2),  # sells in October only
    (29, "Milk 500 ml", "dairy", 27, 16),
    (30, "Curd 400 g", "dairy", 35, 8),
    (31, "Paneer 200 g", "dairy", 95, 3),
    (32, "Butter 100 g", "dairy", 60, 2),
    (33, "Atta biscuits 250 g", "snacks", 30, 5),
    (34, "Glucose biscuits 200 g", "snacks", 20, 7),
    (35, "Namkeen mixture 400 g", "snacks", 90, 3),
    (36, "Instant noodles 4-pack", "snacks", 56, 5),
    (37, "Soft drink 750 ml", "beverages", 42, 4),
    (38, "Filter coffee powder 200 g", "beverages", 120, 3),
    (39, "Washing powder 1 kg", "household", 125, 3),
    (40, "Bath soap 4-pack", "household", 150, 3),
    (41, "Dishwash bar 3-pack", "household", 34, 4),
    (42, "Agarbatti pack", "household", 25, 3),
]
PRICE = {p[0]: p[3] for p in PRODUCTS}

# customer_id, name, area, credit limit (None: no credit account)
CUSTOMERS = [
    (1, "Lakshmi R", "Gandhi Nagar", 2000),
    (2, "Imran S", "Station Road", 1500),
    (3, "Priya K", "Gandhi Nagar", 600),
    (4, "Ramesh B", "Temple Street", 3000),
    (5, "Fatima N", "Station Road", 2000),
    (6, "Suresh M", None, 1000),
    (7, "Anitha P", None, 2000),
    (8, "Venkat T", "Market Street", 2500),
    (9, "Joseph D", "Temple Street", 1500),  # buys in October only
    (10, "Kavya G", "Gandhi Nagar", 1000),
    (11, "Arjun V", "Market Street", None),
    (12, "Meena L", "Station Road", None),
    (13, "Rahul J", None, None),
    (14, "Deepa S", "Temple Street", None),  # never buys
]
CREDIT_CUSTOMERS = [c[0] for c in CUSTOMERS if c[3] is not None]
CREDIT_WEIGHT = {1: 5, 2: 3, 3: 5, 4: 6, 5: 3, 6: 5, 7: 3, 8: 4, 9: 2, 10: 2}
REGULARS = [c[0] for c in CUSTOMERS if c[0] != 14]

# The wholesaler's price list: what the shop pays for each product.
# Every product starts on 1 Sep 2026 at about 85% of its selling price.
# These products' cost changed later (date of change, new cost):
COST_CHANGES = {
    1: [(date(2026, 11, 5), 300)],
    6: [(date(2026, 11, 12), 150)],
    11: [(date(2026, 11, 18), 232)],
    17: [(date(2026, 10, 20), 138)],
    18: [(date(2026, 11, 15), 192)],
    26: [(date(2026, 10, 10), 41), (date(2026, 11, 20), 42)],
    27: [(date(2026, 11, 14), 128)],
    29: [(date(2026, 11, 1), 24)],
}


def lines_for(day):
    wd = day.weekday()  # Monday is 0
    if wd == 6:
        return rng.randint(6, 9)
    if wd == 5:
        return rng.randint(32, 38)
    return rng.randint(24, 30)


def weight(pid, day):
    w = PRODUCTS[pid - 1][4]
    if pid == 28 and day.month == 11:
        return 0
    # tea powder and groundnut oil sell far less in the second half of November
    if pid in (18, 27) and day >= date(2026, 11, 16):
        return w * 0.15
    return w


def quantity(price, sunday):
    if price < 60:
        q = rng.choices([1, 2, 3, 4], [5, 3, 2, 1])[0]
    elif price <= 200:
        q = rng.choices([1, 2], [4, 1])[0]
    else:
        q = rng.choices([1, 2], [6, 1])[0]
    if sunday:
        q += 1
    return q


def main():
    sales = []
    sale_id = 0
    day = FIRST_DAY
    planted_no_customer = {date(2026, 11, 9), date(2026, 11, 24)}
    while day <= LAST_DAY:
        n = lines_for(day)
        ids = [p[0] for p in PRODUCTS]
        ws = [weight(pid, day) for pid in ids]
        for i in range(n):
            sale_id += 1
            pid = rng.choices(ids, ws)[0]
            q = quantity(PRICE[pid], day.weekday() == 6)
            gross = PRICE[pid] * q
            discount = None
            if gross >= 100 and rng.random() < 0.15:
                discount = round(gross * rng.choice([0.03, 0.05, 0.1]))
            amount = gross - (discount or 0)
            method = rng.choices(["upi", "cash", "credit", None], [55, 30, 9, 6])[0]
            customer = None
            if method == "credit":
                pool = [c for c in CREDIT_CUSTOMERS if not (c == 9 and day.month == 11)]
                customer = rng.choices(pool, [CREDIT_WEIGHT[c] for c in pool])[0]
            elif method is not None and rng.random() < 0.15:
                pool = [c for c in REGULARS if not (c == 9 and day.month == 11)]
                customer = rng.choice(pool)
            sales.append([sale_id, day, pid, q, discount, amount, method, customer])
        day += timedelta(days=1)

    # Planted: two credit sales in November where nobody wrote down the customer.
    for d in sorted(planted_no_customer):
        for s in sales:
            if s[1] == d and s[6] == "credit":
                s[7] = None
                break
        else:
            raise SystemExit(f"no credit sale on {d} to plant")

    # The credit book: one 'credit' entry per credit sale with a customer, and
    # payments the customers made. Suresh M (6) and Priya K (3) pay little.
    entries = []
    balance = {c: 0 for c in CREDIT_CUSTOMERS}
    by_day = {}
    for s in sales:
        by_day.setdefault(s[1], []).append(s)
    pay_every = {1: 8, 2: 10, 3: 21, 4: 9, 5: 12, 6: 30, 7: 11, 8: 7, 9: 14, 10: 10}
    pay_share = {1: 0.9, 2: 0.8, 3: 0.4, 4: 0.85, 5: 0.9, 6: 0.25, 7: 0.8, 8: 0.9, 9: 1.0, 10: 0.7}
    day = FIRST_DAY
    k = 0
    while day <= LAST_DAY:
        for s in by_day.get(day, []):
            if s[6] == "credit" and s[7] is not None:
                entries.append([day, s[7], "credit", s[5], s[0]])
                balance[s[7]] += s[5]
        k += 1
        for c in CREDIT_CUSTOMERS:
            if k % pay_every[c] == (c * 3) % pay_every[c] and balance[c] > 0:
                amt = int(balance[c] * pay_share[c] // 50 * 50)
                if c == 9 and day.month == 11 and amt == 0:
                    amt = balance[c]
                if amt > 0:
                    entries.append([day, c, "payment", amt, None])
                    balance[c] -= amt
        day += timedelta(days=1)

    out = []
    w = out.append
    w("-- shop.sql: two months (1 Oct to 30 Nov 2026) of a made-up kirana shop.")
    w("-- SYNTHETIC DATA. The shop, customers, products, prices and sales are invented.")
    w(f"-- Made by make_shop.py (seed {SEED}); data card: README.md in the same folder.")
    w("-- Runs on PostgreSQL 15 or later (the workbook runs it in PGlite).")
    w("")
    w("DROP VIEW IF EXISTS sales_with_products;")
    w("DROP TABLE IF EXISTS credit_entries, sales, price_list, customers, products;")
    w("")
    w("CREATE TABLE products (")
    w("  product_id integer PRIMARY KEY,")
    w("  name       text NOT NULL,")
    w("  category   text NOT NULL,")
    w("  price      numeric(8,2) NOT NULL  -- selling price in rupees")
    w(");")
    w("")
    w("CREATE TABLE customers (")
    w("  customer_id  integer PRIMARY KEY,")
    w("  name         text NOT NULL,")
    w("  area         text,")
    w("  credit_limit numeric(8,2)  -- NULL: no credit account")
    w(");")
    w("")
    w("-- The wholesaler's price list: what the shop pays. One row per product per")
    w("-- price; valid_to is the day the next price started (NULL: still current).")
    w("CREATE TABLE price_list (")
    w("  product_id integer NOT NULL REFERENCES products,")
    w("  cost_price numeric(8,2) NOT NULL,")
    w("  valid_from date NOT NULL,")
    w("  valid_to   date,")
    w("  PRIMARY KEY (product_id, valid_from)")
    w(");")
    w("")
    w("-- One row per item line sold: one product, in some quantity, paid one way.")
    w("CREATE TABLE sales (")
    w("  sale_id        integer PRIMARY KEY,")
    w("  sale_date      date NOT NULL,")
    w("  product_id     integer NOT NULL REFERENCES products,")
    w("  quantity       integer NOT NULL,")
    w("  discount       numeric(8,2),            -- NULL: no discount given")
    w("  amount         numeric(10,2) NOT NULL,  -- quantity * price - discount")
    w("  payment_method text,                    -- upi, cash, credit, or NULL: not recorded")
    w("  customer_id    integer REFERENCES customers  -- NULL: customer not known")
    w(");")
    w("")
    w("-- The credit book: what each credit customer took on credit, and paid back.")
    w("CREATE TABLE credit_entries (")
    w("  entry_id    integer PRIMARY KEY,")
    w("  customer_id integer NOT NULL REFERENCES customers,")
    w("  entry_date  date NOT NULL,")
    w("  entry_type  text NOT NULL,  -- credit (a sale on credit) or payment (money paid back)")
    w("  amount      numeric(10,2) NOT NULL,")
    w("  sale_id     integer REFERENCES sales")
    w(");")
    w("")

    def lit(v):
        if v is None:
            return "NULL"
        if isinstance(v, str):
            return "'" + v.replace("'", "''") + "'"
        if isinstance(v, date):
            return f"'{v.isoformat()}'"
        return str(v)

    def money(v):
        return "NULL" if v is None else f"{v:.2f}"

    def insert(table, cols, rows):
        w(f"INSERT INTO {table} ({', '.join(cols)}) VALUES")
        w(",\n".join("  (" + ", ".join(r) + ")" for r in rows) + ";")
        w("")

    insert("products", ["product_id", "name", "category", "price"],
           [[str(p[0]), lit(p[1]), lit(p[2]), money(p[3])] for p in PRODUCTS])
    insert("customers", ["customer_id", "name", "area", "credit_limit"],
           [[str(c[0]), lit(c[1]), lit(c[2]), money(c[3])] for c in CUSTOMERS])

    pl = []
    for p in PRODUCTS:
        pid = p[0]
        starts = [(date(2026, 9, 1), round(p[3] * 0.85))] + COST_CHANGES.get(pid, [])
        for i, (frm, cost) in enumerate(starts):
            to = starts[i + 1][0] if i + 1 < len(starts) else None
            pl.append([str(pid), money(cost), lit(frm), lit(to)])
    insert("price_list", ["product_id", "cost_price", "valid_from", "valid_to"], pl)

    insert("sales", ["sale_id", "sale_date", "product_id", "quantity", "discount", "amount", "payment_method", "customer_id"],
           [[str(s[0]), lit(s[1]), str(s[2]), str(s[3]), money(s[4]), money(s[5]), lit(s[6]), lit(s[7])] for s in sales])

    insert("credit_entries", ["entry_id", "customer_id", "entry_date", "entry_type", "amount", "sale_id"],
           [[str(i + 1), str(e[1]), lit(e[0]), lit(e[2]), money(e[3]), lit(e[4])] for i, e in enumerate(entries)])

    w("-- Each sale with its product's name and category beside it.")
    w("CREATE VIEW sales_with_products AS")
    w("SELECT s.sale_id, s.sale_date, s.product_id, p.name AS product_name, p.category,")
    w("       s.quantity, s.discount, s.amount, s.payment_method, s.customer_id")
    w("FROM sales AS s")
    w("JOIN products AS p ON p.product_id = s.product_id;")
    print("\n".join(out))


if __name__ == "__main__":
    main()
