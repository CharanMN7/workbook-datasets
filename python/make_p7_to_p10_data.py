"""Make the data files for the Python workbook's sessions P.7 to P.10 and Labs 2 and 3.

Run from this folder with Python 3.12 or later:  python3 make_p7_to_p10_data.py

It writes two files (see README.md, the data card):
  practice-issues.json        95 made-up GitHub-style issues for the practice API (synthetic)
  messy-market-prices.csv     40 price rows with faults planted on purpose (synthetic)

mock_api.py, the practice API itself, is written by hand and isn't made here.
The output is the same on every run (fixed random seed).
"""

import csv
import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).parent


# 1. Issues for a made-up repository, workbook-practice/mandi-tracker.
def issues():
    rnd = random.Random(20261222)
    users = ["practice-asha", "practice-ravi", "practice-meena", "practice-farhan", "practice-lakshmi"]
    markets = ["Kolar APMC", "Madanapalli APMC", "Bowenpally APMC", "Warangal APMC", "Mysuru APMC", "Kurnool APMC"]
    titles = [
        ("Prices missing for {m} on {d}", ["bug", "data"]),
        ("{m} appears twice after the {d} load", ["bug", "data"]),
        ("Add a freshness check for {m}", ["enhancement"]),
        ("Market name with a trailing space splits {m} in two", ["bug", "data"]),
        ("Docs: explain modal price, minimum and maximum", ["docs"]),
        ("Sunday volume check raises a false alarm", ["bug"]),
        ("Retry the fetch when the API answers 429", ["enhancement"]),
        ("Write the daily file as Parquet, not CSV", ["enhancement"]),
        ("README: how to get a data.gov.in API key", ["docs", "good first issue"]),
        ("Rank ties the same way in every report", ["bug"]),
        ("Price for {m}, {d} is 100 times too high", ["bug", "data"]),
        ("Add Telangana to the daily fetch", ["enhancement"]),
        ("Rerunning {d} doubles the rows", ["bug"]),
        ("Typo in the setup steps for Windows", ["docs", "good first issue"]),
    ]
    start = datetime(2026, 9, 1, 3, 30, tzinfo=timezone.utc)
    out = []
    t = start
    for number in range(1, 96):
        t += timedelta(minutes=rnd.randint(300, 1500))
        template, labels = titles[rnd.randrange(len(titles))]
        day = (t - timedelta(days=rnd.randint(1, 5))).strftime("%d %b")
        title = template.format(m=rnd.choice(markets), d=day.lstrip("0"))
        closed = number <= 70 and rnd.random() < 0.8
        closed_at = (t + timedelta(hours=rnd.randint(2, 200))).strftime("%Y-%m-%dT%H:%M:%SZ") if closed else None
        out.append(
            {
                "number": number,
                "title": title,
                "state": "closed" if closed else "open",
                "user": {"login": rnd.choice(users)},
                "labels": [{"name": n} for n in labels],
                "comments": rnd.randint(0, 6),
                "created_at": t.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "closed_at": closed_at,
            }
        )
    # Two records broken on purpose, for the lab to set aside.
    del out[58 - 1]["created_at"]
    out[3 - 1]["created_at"] = "yesterday"
    # Newest first, as GitHub lists issues by default.
    out.sort(key=lambda i: i["number"], reverse=True)
    return out


# 2. A messy file of market prices: names spelled several ways, three date
# formats, prices per quintal and per kilo, and rows no rule can fix.
MESSY = [
    # market, commodity, price_date, price, unit
    ("Madanapalli APMC", "Tomato", "15/12/2026", "1800", "Rs/Quintal"),
    ("  Madanapalli APMC", "Tomato", "2026-12-16", "1750", "Rs/Quintal"),
    ("Madanapalli apmc", "Tomato", "17 Dec 2026", "17.50", "Rs/Kg"),
    ("Madanapalle APMC", "Tomato", "18/12/2026", "₹1,900", "Rs/Quintal"),
    ("Kolar APMC ", "Tomato", "15/12/2026", "1330", "Rs/Quintal"),
    ("Kolar  APMC", "Tomato", "2026-12-16", "13", "Rs/Kg"),
    ("KOLAR APMC", "Tomato", "17 Dec 2026", "1,400", "Rs/Quintal"),
    ("Kolar APMC", "Onion", "15/12/2026", "2600", "Rs/Quintal"),
    ("Bangarpet APMC", "Tomato", "15/12/2026", "1500", "Rs/Quintal"),
    ("Bangarpet Apmc", "Tomato", "2026-12-16", "16", "Rs/Kg"),
    ("Bangarpet APMC", "Tomato", "31/02/2026", "1550", "Rs/Quintal"),
    ("Mulbagal APMC", "Tomato", "15/12/2026", "900", "Rs/Quintal"),
    ("Mulbagal APMC", "Tomato", "16 Dec 2026", "NR", "Rs/Quintal"),
    ("Mulbagal APMC", "Tomato", "2026-12-17", "9.5", "Rs/Kg"),
    ("Bowenpally APMC", "Tomato", "15/12/2026", "1200", "Rs/Quintal"),
    ("Bowenpally APMC", "Tomato", "2026-12-16", "1250", "Rs/Box"),
    ("Bowenpalli APMC", "Tomato", "17 Dec 2026", "12", "Rs/Kg"),
    ("Bowenpally APMC", "Onion", "15/12/2026", "", "Rs/Quintal"),
    ("Warangal APMC", "Tomato", "15/12/2026", "1750", "Rs/Quintal"),
    ("warangal apmc", "Tomato", "2026-12-16", "1,800", "Rs/Quintal"),
    ("Warangal APMC", "Tomato", "17-12-26", "1800", "Rs/Quintal"),
    ("Warangal APMC", "Brinjal", "15/12/2026", "2200", "Rs/Quintal"),
    ("", "Tomato", "15/12/2026", "1600", "Rs/Quintal"),
    ("Kalikiri APMC", "Tomato", "15/12/2026", "1700", "Rs/Quintal"),
    ("Kalikiri APMC", "Tomato", "16 Dec 2026", "17", "rs/kg"),
    ("Kalikiri APMC", "Tomato", "2026-12-17", "₹ 1,650", "Rs/Quintal"),
    ("Punganur APMC", "Tomato", "15/12/2026", "1600", "Rs/Quintal"),
    ("Punganur APMC", "Tomato", "2026-12-16", "-1600", "Rs/Quintal"),
    ("Punganur APMC", "Tomato", "17 Dec 2026", "15.75", "Rs/Kg"),
    ("Valmikipuram APMC", "Tomato", "15/12/2026", "1800", "Rs/Quintal"),
    ("Valmikipuram  APMC ", "Tomato", "16/12/2026", "1,850", "Rs/Quintal"),
    ("Valmikipuram APMC", "Tomato", "17 Dec 2026", "18", "Rs/Kg"),
    ("Shankarapally APMC", "Tomato", "15/12/2026", "1750", "Rs/Quintal"),
    ("Shankarapally APMC", "Tomato", "Dec 16 2026", "1700", "Rs/Quintal"),
    ("Shankarapally APMC", "Tomato", "2026-12-17", "17.25", "Rs/Kg"),
    ("Chevella APMC", "Tomato", "15/12/2026", "1000", "Rs/Quintal"),
    ("Chevella APMC", "Tomato", "2026-12-16", "1,05O", "Rs/Quintal"),
    ("Chevella APMC", "Tomato", "17 Dec 2026", "10.5", "Rs/Kg"),
    ("Mysuru APMC", "Tomato", "15/12/2026", "2800", "Rs/Quintal"),
    ("Mysuru APMC", "Tomato", "2026-12-16", "29", "Rs/Kg"),
]


def messy_rows():
    return [
        {"row_id": i, "market": m, "commodity": c, "price_date": d, "price": p, "unit": u}
        for i, (m, c, d, p, u) in enumerate(MESSY, start=1)
    ]


def main():
    (HERE / "practice-issues.json").write_text(json.dumps(issues(), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    with (HERE / "messy-market-prices.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["row_id", "market", "commodity", "price_date", "price", "unit"], lineterminator="\n")
        w.writeheader()
        w.writerows(messy_rows())


if __name__ == "__main__":
    main()
