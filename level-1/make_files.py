"""Make Level 1's practice files from the mandi snapshot. Standard library only.

    python make_files.py        # run from this folder; reads ../mandi/raw/

Every file this writes is described in README.md, next to this script. The
changed and broken files are labelled as made by us; none of them is real data
as data.gov.in sent it.
"""

import csv
import io
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
RAW = HERE.parent / "mandi" / "raw"

HEADER = "Arrival_Date,Commodity,Commodity_Code,District,Grade,Market,Max_Price,Min_Price,Modal_Price,State,Variety"


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="")
    print(f"{path.relative_to(HERE)}: {len(text.encode('utf-8'))} bytes")


def lines(name: str) -> list[str]:
    return RAW.joinpath(name).read_text(encoding="utf-8").splitlines(keepends=True)


# 1.3: real rows from 23 Nov 2026 (Telangana), each changed by hand to break one
# rule, or left alone, so every cleaning rule has a row to catch.
PLANTED = """\
23/11/2026,Tomato,78,Adilabad,Local,"Adilabad (Rythu Bazar)",3200,3000,3000,Telangana,Local
23/11/2026,Cabbage,154,Adilabad,Local,"Adilabad (Rythu Bazar) ",5200,5000,5000,Telangana,Cabbage
23/11/2026,Cotton,15,Adilabad,FAQ,"Adilabad APMC",8550,9080,9080,Telangana,"Cotton (Unginned)"
23/11/2026,Soyabean,13,Adilabad,Local,"Boath APMC",7000,7000,0,Telangana,Yellow
23/11/2026,Maize,4,Jagtial,FAQ,"Jagtial APMC",3076,2686,"3,069",Telangana,Fine
23/11/2026,Soyabean,13,Adilabad,FAQ,"Jainath APMC",7200,,7100,Telangana,Soyabeen
31/11/2026,Cotton,15,Adilabad,FAQ,"Echoda APMC",9200,8900,9200,Telangana,Bramha
2026-11-23,Maize,4,Adilabad,Local,"Boath APMC",2800,2800,2800,Telangana,Local
23/11/2026,Paddy(Common),2,Jagtial,FAQ,"Jagtial APMC",2881,2401,2931,Telangana,HMT
23/11/2026,Paddy(Common),2,Jagtial,Local,"Medipally APMC",3000,3000,3000,Telangana,Paddy
"""
write(HERE / "test" / "2026-11-23_planted-bad-rows.csv", HEADER + "\n" + PLANTED)

# 1.4: the 16 Dec Andhra Pradesh file as it might have looked before the day
# filled in: the header and the first 120 rows of the real file, unchanged.
real_16 = lines("2026-12-16_andhra-pradesh.csv")
real_18 = lines("2026-12-18_andhra-pradesh.csv")
write(HERE / "early" / "2026-12-16_andhra-pradesh.csv", "".join(real_16[:121]))

# 1.5: the real 15 Dec Andhra Pradesh file, with two blank market names and one
# blank variety, for the check on blank keys.
real_15 = lines("2026-12-15_andhra-pradesh.csv")
rows = list(csv.reader(io.StringIO("".join(real_15))))
header, body = rows[0], rows[1:]
col = {name: i for i, name in enumerate(header)}
blank = [list(r) for r in body]
blank[9][col["Market"]] = ""
blank[99][col["Market"]] = ""
blank[199][col["Variety"]] = ""


def to_csv(header: list[str], body: list[list[str]]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(header)
    w.writerows(body)
    return buf.getvalue()


write(HERE / "test" / "2026-12-15_blank-keys.csv", to_csv(header, blank))

# 1.5 lab: four ways a day's file can arrive broken, all made from the real
# 15 Dec Andhra Pradesh file.
write(HERE / "broken" / "2026-12-15_empty.csv", real_15[0])
write(HERE / "broken" / "2026-12-15_sent-twice.csv", "".join(real_15) + "".join(real_15[1:]))
paise = [list(r) for r in body]
for r in paise:
    for name in ("Min_Price", "Max_Price", "Modal_Price"):
        r[col[name]] = format(Decimal(r[col[name]]) * 100, "f")
write(HERE / "broken" / "2026-12-15_paise.csv", to_csv(header, paise))
keep = [i for i, name in enumerate(header) if name != "Modal_Price"]
write(
    HERE / "broken" / "2026-12-15_no-modal-price.csv",
    to_csv([header[i] for i in keep], [[r[i] for i in keep] for r in body]),
)

# 1.3: the mapping table for Andhra Pradesh and Telangana. One row per market
# name (spaces trimmed) in its state and district, across all 30 days, with our
# own id. Medipally APMC is left out on purpose: nothing in the data proves it
# is the same market as Medipally AMC, so it waits on the review list.
LEAVE_OUT = {("Telangana", "Jagtial", "Medipally APMC")}
names = set()
for f in sorted(RAW.glob("*.csv")):
    for r in csv.DictReader(io.StringIO(f.read_text(encoding="utf-8"))):
        if r["State"] in ("Andhra Pradesh", "Telangana"):
            names.add((r["State"], r["District"].strip(), r["Market"].strip()))
prefix = {"Andhra Pradesh": "ap", "Telangana": "tg"}
out = [["state", "district", "market", "market_id"]]
count = {"ap": 0, "tg": 0}
for state, district, market in sorted(names - LEAVE_OUT):
    p = prefix[state]
    count[p] += 1
    out.append([state, district, market, f"{p}-{count[p]:03d}"])
write(HERE / "map_market.csv", to_csv(out[0], out[1:]))

# The project, milestone 4: the real 18 Dec Andhra Pradesh file with three rows'
# prices multiplied by 5, so a spike flag has something it must catch.
SPIKES = {
    ("Madanapalli APMC", "Tomato"),
    ("Kaikaluru APMC", "Paddy(Common)"),
    ("Gannavaram APMC", "Black Gram(Urd Beans)(Whole)"),
}
rows_18 = list(csv.reader(io.StringIO("".join(real_18))))
header_18, body_18 = rows_18[0], rows_18[1:]
c18 = {name: i for i, name in enumerate(header_18)}
spiked = []
for r in body_18:
    r = list(r)
    if (r[c18["Market"]], r[c18["Commodity"]]) in SPIKES:
        for name in ("Min_Price", "Max_Price", "Modal_Price"):
            r[c18[name]] = format(Decimal(r[c18[name]]) * 5, "f")
    spiked.append(r)
write(HERE / "test" / "2026-12-18_planted-spikes.csv", to_csv(header_18, spiked))
