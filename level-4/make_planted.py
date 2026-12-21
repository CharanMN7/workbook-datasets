"""Make the planted files the Level 4 sessions use, from the mandi snapshot.

Every file this script writes is SYNTHETIC: a real day's file from
data/mandi/raw/, changed on purpose in the one way its name says, so a session
has a broken file to catch. None of these changes happened in the real data.
The data card is mandi-planted/README.md.

Run from content/workbook/data/:  python level-4/make_planted.py
Standard library only. The output is the same on every run.
"""

import csv
from pathlib import Path

RAW = Path("mandi/raw")
OUT = Path("level-4/mandi-planted")
PRICES = ("Min_Price", "Max_Price", "Modal_Price")


def read(name):
    with (RAW / name).open(newline="", encoding="utf-8") as f:
        r = csv.DictReader(f)
        return r.fieldnames, list(r)


def write(path, fields, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def fmt(x):
    # whole numbers without a decimal point, others as Python writes them
    return str(int(x)) if float(x).is_integer() else repr(round(float(x), 4))


def per_kg(v):
    # rupees per quintal -> rupees per kilogram (1 quintal = 100 kg), whole rupees, at least 1
    return str(max(1, int(float(v) / 100 + 0.5)))


def with_commas(v):
    # 1800 -> "1,800"; prices that aren't whole numbers keep their decimals
    return f"{int(v):,}" if v.isdigit() else f"{float(v):,}"


def main():
    # 4.2: the history file's rows in the current-day resource's column layout
    # (that resource's columns, as recorded on data/mandi/README.md)
    fields, rows = read("2026-12-15_andhra-pradesh.csv")
    layout = ["State", "District", "Market", "Commodity", "Variety", "Grade", "Arrival_Date",
              "Min_x0020_Price", "Max_x0020_Price", "Modal_x0020_Price"]
    out = []
    for r in rows:
        out.append({
            "State": r["State"], "District": r["District"], "Market": r["Market"],
            "Commodity": r["Commodity"], "Variety": r["Variety"], "Grade": r["Grade"],
            "Arrival_Date": r["Arrival_Date"], "Min_x0020_Price": r["Min_Price"],
            "Max_x0020_Price": r["Max_Price"], "Modal_x0020_Price": r["Modal_Price"],
        })
    write(OUT / "current-day-layout_2026-12-15_andhra-pradesh.csv", layout, out)

    # 4.2: prices written with a thousands separator ("1,800")
    fields, rows = read("2026-12-16_telangana.csv")
    for r in rows:
        for p in PRICES:
            r[p] = with_commas(r[p])
    write(OUT / "commas_2026-12-16_telangana.csv", fields, rows)

    # 4.3: every price zero
    fields, rows = read("2026-12-18_telangana.csv")
    for r in rows:
        for p in PRICES:
            r[p] = "0"
    write(OUT / "zeros_2026-12-18_telangana.csv", fields, rows)

    # 4.4 lab: a planted 19 December (a Saturday). No Andhra Pradesh file at all.
    # Karnataka: only the first 200 rows of 18 December's file, re-dated.
    fields, rows = read("2026-12-18_karnataka.csv")
    rows = rows[:200]
    for r in rows:
        r["Arrival_Date"] = "19/12/2026"
    write(OUT / "2026-12-19_karnataka.csv", fields, rows)
    # Telangana: 18 December's file re-dated, every price times 10, and a new,
    # empty column Arrivals_Tonnes (the source sends columns in alphabetical order)
    fields, rows = read("2026-12-18_telangana.csv")
    for r in rows:
        r["Arrival_Date"] = "19/12/2026"
        r["Arrivals_Tonnes"] = ""
        for p in PRICES:
            r[p] = fmt(float(r[p]) * 10)
    write(OUT / "2026-12-19_telangana.csv", sorted(fields + ["Arrivals_Tonnes"]), rows)

    # 4.5: the incident. Karnataka's files for 16, 17 and 18 December with every
    # price in rupees per kilogram instead of rupees per quintal.
    for day in ("2026-12-16", "2026-12-17", "2026-12-18"):
        fields, rows = read(f"{day}_karnataka.csv")
        for r in rows:
            for p in PRICES:
                r[p] = per_kg(r[p])
        write(OUT / "incident" / f"{day}_karnataka.csv", fields, rows)


if __name__ == "__main__":
    main()
