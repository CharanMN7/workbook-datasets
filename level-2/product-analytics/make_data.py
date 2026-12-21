"""Make the synthetic events for the Level 2 project "Product analytics: funnels and retention".

Everything here is made up: one online kitchenware shop's website events for
November 2026, in the shape of Google Analytics 4's BigQuery export. No row
describes a real person, device or shop. The columns follow GA4's export schema
(https://support.google.com/analytics/answer/7029846): one table per day,
events_YYYYMMDD; event_params and user_properties as lists of key/value
structs; items as a list of structs; event_timestamp in microseconds, UTC,
"when the event was received"; event_date the day it was logged, here in
India Standard Time.

Google's own GA4 sample (bigquery-public-data.ga4_obfuscated_sample_ecommerce)
states no licence for its rows, so the workbook ships this synthetic copy of its
shape instead, and learners query the real one in their own BigQuery sandbox.

The shop ran an experiment: each visitor is in one of two checkout variants,
kept as the user property checkout_variant. "register_required" asks shoppers
to sign up or log in after begin_checkout; "guest_allowed" doesn't.

The planted faults are the project's answer key, printed when this file runs.

Needs duckdb (run on 22 Dec 2026 with duckdb 1.5.1):  python make_data.py
Writes events_20261101.parquet … events_20261130.parquet next to itself.
The same seed always writes the same rows.
"""
import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

import duckdb

HERE = Path(__file__).parent
rng = random.Random(202611)
IST = timezone(timedelta(hours=5, minutes=30))
START = datetime(2026, 11, 1, tzinfo=IST)
DAYS = 30

PRODUCTS = [  # item_id, name, price in rupees
    ("KS-101", "Cast iron tawa", 1299.0), ("KS-102", "Steel pressure cooker 5 L", 2499.0),
    ("KS-103", "Brass diya set", 649.0), ("KS-104", "Wooden spice box", 899.0),
    ("KS-105", "Copper water bottle", 1099.0), ("KS-106", "Non-stick kadai", 1799.0),
    ("KS-107", "Stone mortar and pestle", 749.0), ("KS-108", "Glass storage jars, set of 6", 999.0),
    ("KS-109", "Bamboo chopping board", 549.0), ("KS-110", "Idli steamer", 1399.0),
]
REGIONS = ["Maharashtra", "Karnataka", "Tamil Nadu", "Telangana", "Delhi", "West Bengal", "Gujarat", "Kerala"]
SOURCES = [("google", "organic"), ("(direct)", "(none)"), ("instagram", "social"), ("newsletter", "email"),
           ("google", "cpc")]


def pid():
    return f"{rng.randint(10**9, 2 * 10**9)}.{rng.randint(10**9, 2 * 10**9)}"


def item(p, qty=1):
    return {"item_id": p[0], "item_name": p[1], "price": p[2], "quantity": qty}


def param(key, s=None, i=None):
    return {"key": key, "value": {"string_value": s, "int_value": i, "float_value": None, "double_value": None}}


# --- visitors ------------------------------------------------------------------------
users = []
for n in range(3400):
    first = START + timedelta(days=rng.random() ** 1.15 * DAYS)
    users.append({
        "user_pseudo_id": pid(),
        "first_visit": first,
        "variant": "register_required" if rng.random() < 0.5 else "guest_allowed",
        "device": rng.choices(["mobile", "desktop", "tablet"], [74, 24, 2])[0],
        "region": rng.choice(REGIONS) if rng.random() > 0.03 else "(not set)",
        "source": rng.choices(SOURCES, [38, 24, 18, 8, 12])[0] if rng.random() > 0.04 else ("(not set)", "(not set)"),
        "loyal": rng.random(),
        "user_id": None,
    })

events = []
answer = {"duplicate_purchases": [], "late_sessions": 0, "no_session_id": 0, "midnight_sessions": 0}
txn_no = 50000

for u in users:
    # session start times: the first visit, then returns that thin out over time
    starts = [u["first_visit"]]
    t = u["first_visit"]
    while True:
        gap_days = rng.expovariate(0.35 + 1.2 * (1 - u["loyal"]))
        t = t + timedelta(days=gap_days)
        if t >= START + timedelta(days=DAYS) or rng.random() < 0.25 + 0.45 * (1 - u["loyal"]):
            break
        starts.append(t)
    for number, s in enumerate(starts, start=1):
        s = s.replace(microsecond=0)
        sid = int(s.timestamp())
        late = rng.random() < 0.03  # a phone offline: everything after the first page arrives later
        delay = timedelta(hours=rng.uniform(1, 50)) if late else timedelta(0)
        timeline = []
        clock = [s]

        def add(name, params=(), items=(), ecommerce=None, gap=(5, 90)):
            clock[0] += timedelta(seconds=rng.uniform(*gap))
            timeline.append((clock[0], name, list(params), list(items), ecommerce))

        page = "https://kitchen.example/"
        if number == 1:
            add("first_visit", [param("page_location", s=page)], gap=(0, 0))
        add("session_start", [param("page_location", s=page)], gap=(0, 1))
        add("page_view", [param("page_location", s=page)], gap=(0, 2))
        viewed = rng.sample(PRODUCTS, rng.choice([1, 1, 2, 2, 3]))
        buy_mood = 0.18 + 0.25 * u["loyal"] + 0.05 * (number > 1)
        for p in viewed:
            url = f"https://kitchen.example/p/{p[0].lower()}"
            add("page_view", [param("page_location", s=url)])
            add("view_item", [param("page_location", s=url)], [item(p)], gap=(1, 4))
        if rng.random() < buy_mood:
            cart = [item(p, rng.choice([1, 1, 1, 2])) for p in viewed[: rng.randint(1, len(viewed))]]
            add("add_to_cart", [param("page_location", s=url)], cart, gap=(10, 120))
            if rng.random() < 0.62:
                add("begin_checkout", [param("page_location", s="https://kitchen.example/checkout")], cart)
                go_on = True
                if u["variant"] == "register_required" and u["user_id"] is None:
                    if rng.random() < 0.64:
                        add("sign_up" if rng.random() < 0.7 else "login",
                            [param("page_location", s="https://kitchen.example/account"), param("method", s="email")],
                            gap=(20, 150))
                        u["user_id"] = f"u{rng.randint(100000, 999999)}"
                    else:
                        go_on = False
                if go_on and rng.random() < 0.86:
                    add("add_shipping_info", [param("page_location", s="https://kitchen.example/checkout/address")], cart,
                        gap=(30, 180))
                    if rng.random() < 0.88:
                        add("add_payment_info", [param("page_location", s="https://kitchen.example/checkout/pay"),
                                                 param("payment_type", s=rng.choice(["upi", "card", "cod"]))], cart)
                        if rng.random() < 0.83:
                            txn_no += 1
                            revenue = sum(i["price"] * i["quantity"] for i in cart)
                            ec = {"transaction_id": f"T{txn_no}", "purchase_revenue": revenue}
                            add("purchase", [param("page_location", s="https://kitchen.example/checkout/done"),
                                             param("transaction_id", s=f"T{txn_no}")], cart, ec, gap=(10, 60))
                            if rng.random() < 0.025:  # the thank-you page reloaded: the purchase is sent twice
                                add("purchase", [param("page_location", s="https://kitchen.example/checkout/done"),
                                                 param("transaction_id", s=f"T{txn_no}")], cart, ec, gap=(30, 300))
                                answer["duplicate_purchases"].append(f"T{txn_no}")
        if late:
            answer["late_sessions"] += 1
        end = timeline[-1][0]
        if end.astimezone(IST).date() != s.astimezone(IST).date():
            answer["midnight_sessions"] += 1
        for k, (at, name, params, items, ec) in enumerate(timeline):
            received = at + (delay if k >= 2 else timedelta(0))
            sid_param = [param("ga_session_id", i=sid), param("ga_session_number", i=number)]
            if rng.random() < 0.004:  # sent without a session id (consent banners and blockers do this)
                sid_param = []
                answer["no_session_id"] += 1
            local = at.astimezone(IST)
            if local >= START + timedelta(days=DAYS):
                continue
            events.append({
                "event_date": local.strftime("%Y%m%d"),
                "event_timestamp": int(received.timestamp() * 1_000_000),
                "event_name": name,
                "event_params": sid_param + params,
                "user_id": u["user_id"] if (u["user_id"] and name not in ("first_visit",)) else None,
                "user_pseudo_id": u["user_pseudo_id"],
                "user_properties": [{"key": "checkout_variant",
                                     "value": {"string_value": u["variant"], "int_value": None, "float_value": None,
                                               "double_value": None,
                                               "set_timestamp_micros": int(u["first_visit"].timestamp() * 1_000_000)}}],
                "device": {"category": u["device"]},
                "geo": {"country": "India", "region": u["region"]},
                "traffic_source": {"source": u["source"][0], "medium": u["source"][1]},
                "ecommerce": ec,
                "items": items,
            })

tmp = HERE / "_events.jsonl"
with open(tmp, "w") as f:
    for e in events:
        f.write(json.dumps(e) + "\n")
con = duckdb.connect()
con.execute(f"""
CREATE TABLE ev AS SELECT * FROM read_json('{tmp}', format = 'newline_delimited', columns = {{
  'event_date': 'VARCHAR', 'event_timestamp': 'BIGINT', 'event_name': 'VARCHAR',
  'event_params': 'STRUCT(key VARCHAR, value STRUCT(string_value VARCHAR, int_value BIGINT, float_value DOUBLE, double_value DOUBLE))[]',
  'user_id': 'VARCHAR', 'user_pseudo_id': 'VARCHAR',
  'user_properties': 'STRUCT(key VARCHAR, value STRUCT(string_value VARCHAR, int_value BIGINT, float_value DOUBLE, double_value DOUBLE, set_timestamp_micros BIGINT))[]',
  'device': 'STRUCT(category VARCHAR)',
  'geo': 'STRUCT(country VARCHAR, region VARCHAR)',
  'traffic_source': 'STRUCT(source VARCHAR, medium VARCHAR)',
  'ecommerce': 'STRUCT(transaction_id VARCHAR, purchase_revenue DOUBLE)',
  'items': 'STRUCT(item_id VARCHAR, item_name VARCHAR, price DOUBLE, quantity BIGINT)[]'
}})
""")
tmp.unlink()
for d in range(DAYS):
    day = (START + timedelta(days=d)).strftime("%Y%m%d")
    con.execute(f"""COPY (SELECT * FROM ev WHERE event_date = '{day}' ORDER BY event_timestamp, user_pseudo_id, event_name)
                    TO '{HERE / f"events_{day}.parquet"}' (FORMAT parquet, COMPRESSION zstd)""")

if __name__ == "__main__":
    print("Answer key (planted faults):")
    print(f"  purchases sent twice        {len(answer['duplicate_purchases'])}: {', '.join(answer['duplicate_purchases'])}")
    print(f"  sessions received late      {answer['late_sessions']}")
    print(f"  events with no session id   {answer['no_session_id']}")
    print(f"  sessions crossing midnight  {answer['midnight_sessions']}")
    print(con.sql("SELECT count(*) AS events, count(DISTINCT user_pseudo_id) AS users FROM ev"))
