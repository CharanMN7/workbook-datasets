"""Make the data files for the Python workbook's sessions P.1 to P.6 and Lab 1.

Run from this folder with Python 3.12 or later:  python3 make_p1_to_p6_data.py

It writes three files (see README.md, the data card):
  mandi-rows-2026-12-15.json   31 real rows from the mandi snapshot, typed
  mandi-messy-rows.json        20 rows built from real ones, six broken on purpose (synthetic)
  bank-statement-2026-q4.csv   a made-up UPI bank statement, Oct to Dec 2026 (synthetic)

The output is the same on every run (fixed random seed).
"""

import csv
import json
import random
from datetime import date, datetime, timedelta
from pathlib import Path

HERE = Path(__file__).parent
RAW = HERE.parent / "mandi" / "raw" / "2026-12-15_andhra-pradesh.csv"


# 1. Real rows, typed: every row for five fruits and vegetables, in file order.
def mandi_rows():
    keep = {"Tomato", "Banana", "Lemon", "Coconut", "Onion"}
    out = []
    with RAW.open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r["Commodity"] not in keep:
                continue
            d, m, y = r["Arrival_Date"].split("/")
            out.append({
                "date": f"{y}-{m}-{d}",
                "state": r["State"],
                "district": r["District"],
                "market": r["Market"],
                "commodity": r["Commodity"],
                "variety": r["Variety"],
                "grade": r["Grade"],
                "min_price": int(r["Min_Price"]),
                "max_price": int(r["Max_Price"]),
                "modal_price": int(r["Modal_Price"]),
            })
    return out


# 2. Messy rows: 20 rows as text, the way a CSV gives them. Fourteen are fine
# (two with harmless spaces or a leading zero); six are broken on purpose.
def messy_rows():
    cols = ["Arrival_Date", "District", "Market", "Commodity", "Variety", "Min_Price", "Max_Price", "Modal_Price"]
    real = []
    with RAW.open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r["Commodity"] in {"Tomato", "Banana", "Onion"}:
                real.append({c: r[c] for c in cols})
    rows = [dict(r) for r in real[:20]]
    # harmless: spaces around a number, a leading zero
    rows[1]["Modal_Price"] = " " + rows[1]["Modal_Price"] + " "
    rows[3]["Min_Price"] = "0" + rows[3]["Min_Price"]
    # broken
    rows[4]["Modal_Price"] = "NR"            # not reported
    rows[7]["Min_Price"] = ""                # empty
    rows[9]["Max_Price"] = "{:,}".format(int(rows[9]["Max_Price"]))  # 2,000 with a comma
    del rows[12]["Modal_Price"]              # the field is missing
    rows[15]["Min_Price"], rows[15]["Max_Price"] = rows[15]["Max_Price"], rows[15]["Min_Price"]  # min above max
    rows[18]["Modal_Price"] = str(int(rows[18]["Max_Price"]) + 500)  # modal above max
    return rows


# 3. A made-up bank statement in the ReBIT Account Aggregator field names.
def statement():
    rng = random.Random(2026)
    start = date(2026, 10, 1)
    end = date(2026, 12, 31)
    balance = 4235000  # paise: Rs 42,350.00 at the start
    events = []  # (timestamp, type, mode, paise, narration)

    def ref():
        return str(rng.randrange(600000000000, 699999999999))

    def upi_dr(ts, paise, payee, vpa, note="UPI"):
        events.append((ts, "DEBIT", "UPI", paise, f"UPI/DR/{ref()}/{payee}/{vpa}/{note}"))

    def upi_cr(ts, paise, payer, vpa, note):
        events.append((ts, "CREDIT", "UPI", paise, f"UPI/CR/{ref()}/{payer}/{vpa}/{note}"))

    def at(d, h, m):
        return datetime(d.year, d.month, d.day, h, m, rng.randrange(60))

    d = start
    while d <= end:
        mon = d.strftime("%b").upper()
        if d.day == 1:
            events.append((at(d, 9, 5), "CREDIT", "FT", 6200000,
                           f"NEFT/CR/EXMP{ref()}/EXAMPLE TECH PVT LTD/SALARY {mon} 2026"))
            upi_dr(at(d, 10, 12), 1800000, "K SRINIVAS", "ksrinivas@examplebank", f"house rent {mon.lower()}")
        if d.day == 5:
            upi_dr(at(d, 19, 40), 129900 + rng.randrange(0, 40000), "ELECTRICITY BILL PAYMENT", "power.bills@examplebank")
            upi_dr(at(d, 19, 45), 58900, "FIBERNET BROADBAND", "fibernet@examplebank")
        if d.day == 8:
            upi_dr(at(d, 8, 30), 29900, "MOBILE RECHARGE", "recharge@examplebank")
        if d.day in (3, 13, 23):
            upi_dr(at(d, 9, 15), 50000, "METRO RAIL RECHARGE", "metrocard@examplebank")
        if d.weekday() == 5:  # Saturdays: groceries by card or UPI
            if rng.random() < 0.5:
                events.append((at(d, 11, rng.randrange(60)), "DEBIT", "CARD",
                               rng.randrange(80000, 320000),
                               f"POS/{ref()}/FRESH BASKET SUPERMART/HYDERABAD"))
            else:
                upi_dr(at(d, 18, rng.randrange(60)), rng.randrange(30000, 150000),
                       "SRI LAKSHMI KIRANA", "srilakshmikirana@examplebank")
        if d.weekday() in (1, 4):  # Tuesdays and Fridays: vegetables
            upi_dr(at(d, 7, rng.randrange(60)), rng.randrange(4000, 25000), "RAMU VEGETABLES", "ramuveg@examplebank")
        if d.weekday() in (0, 2, 3) and rng.random() < 0.6:
            upi_dr(at(d, 8, rng.randrange(60)), rng.choice([6000, 7000, 8000, 9000]),
                   "ANNAPURNA TIFFIN CENTRE", "annapurnatiffin@examplebank")
        if d.weekday() == 6 and rng.random() < 0.7:
            upi_dr(at(d, 20, rng.randrange(60)), rng.randrange(25000, 70000),
                   "FOODIE EXPRESS DELIVERY", "foodie.express@examplebank")
        if d.day in (11, 26):
            upi_dr(at(d, 18, 20), rng.randrange(80000, 200000), "CITY FUEL STATION", "cityfuel@examplebank")
        if d.day == 17:
            events.append((at(d, 13, 2), "DEBIT", "ATM", 300000,
                           f"ATM/WDL/{ref()}/ATM EXMP0042/HYDERABAD"))
        d += timedelta(days=1)

    # Planted cases for the lab
    upi_dr(datetime(2026, 10, 9, 21, 14, 3), 120000, "RAVI KUMAR", "ravi.k@examplebank", "dinner share")
    upi_cr(datetime(2026, 10, 12, 10, 2, 41), 60000, "ANIL R", "anil.r@examplebank", "movie tickets")
    upi_dr(datetime(2026, 10, 20, 12, 30, 9), 1500000, "S RAO", "s.rao@examplebank", "money for parents")
    upi_dr(datetime(2026, 11, 1, 0, 20, 17), 45999, "WELLNESS PHARMACY", "wellness.pharmacy@examplebank")
    upi_dr(datetime(2026, 11, 14, 16, 45, 55), 249950, "BIRYANI HOUSE", "biryanihouse@examplebank")
    upi_dr(datetime(2026, 11, 22, 9, 11, 30), 1999, "PARKING ATTENDANT", "parking.lot@examplebank", "two wheeler")
    upi_cr(datetime(2026, 12, 2, 17, 25, 12), 120000, "RAVI KUMAR", "ravi.k@examplebank", "returned")
    upi_dr(datetime(2026, 12, 19, 15, 5, 44), 1234529, "MEENA JEWELLERS", "meenajewellers@examplebank", "gift")
    upi_dr(datetime(2026, 12, 31, 23, 50, 2), 64900, "FOODIE EXPRESS DELIVERY", "foodie.express@examplebank")

    events.sort(key=lambda e: e[0])
    rows = []
    for n, (ts, typ, mode, paise, narration) in enumerate(events, start=1):
        balance += paise if typ == "CREDIT" else -paise
        ref_no = narration.split("/")[2]
        rows.append({
            "txnId": f"TXN{ts:%Y%m%d}{n:04d}",
            "transactionTimestamp": ts.isoformat() + "+05:30",
            "valueDate": ts.date().isoformat(),
            "type": typ,
            "mode": mode,
            "amount": f"{paise // 100}.{paise % 100:02d}",
            "currentBalance": f"{balance // 100}.{balance % 100:02d}",
            "narration": narration,
            "reference": ref_no,
        })
    return rows


if __name__ == "__main__":
    rows = mandi_rows()
    (HERE / "mandi-rows-2026-12-15.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    messy = messy_rows()
    (HERE / "mandi-messy-rows.json").write_text(json.dumps(messy, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    st = statement()
    with (HERE / "bank-statement-2026-q4.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(st[0]))
        w.writeheader()
        w.writerows(st)
    print(len(rows), "mandi rows;", len(messy), "messy rows;", len(st), "statement rows")
