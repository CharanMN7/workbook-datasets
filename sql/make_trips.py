"""Make trips.sql and trips/*.csv: a month of cab and auto trips in Bengaluru
for ten made-up drivers, for the SQL workbook's Lab 3 (Trip times).

Everything here is synthetic: the drivers, trips, times, distances and fares
are invented. The zone names are real Bengaluru neighbourhoods, but their
positions, distances and wait times are made up. Run with any Python 3.8 or
later, from this folder:

    python3 make_trips.py

It writes trips/drivers.csv, trips/zones.csv and trips/trips.csv (for DuckDB)
and trips.sql (the same rows, for PostgreSQL). The seed is fixed, so the output
is the same on every run. The README.md next to this file is the data card.
"""

import csv
import math
import random
from datetime import date, datetime, timedelta
from pathlib import Path

SEED = 20261101
rng = random.Random(SEED)
HERE = Path(__file__).resolve().parent

FIRST_DAY = date(2026, 11, 1)
LAST_DAY = date(2026, 11, 30)

# zone_id, name, a made-up position in km (x, y), extra minutes a rider waits there
ZONES = [
    (1, "Koramangala", (6, -3), 0),
    (2, "Indiranagar", (8, 1), 0),
    (3, "HSR Layout", (7, -6), 1),
    (4, "Whitefield", (18, 2), 4),
    (5, "Electronic City", (8, -15), 4),
    (6, "Jayanagar", (1, -4), 0),
    (7, "Malleshwaram", (-1, 4), 1),
    (8, "Hebbal", (3, 9), 2),
    (9, "MG Road", (4, 1), 0),
    (10, "Yelahanka", (3, 16), 5),
]
POS = {z[0]: z[2] for z in ZONES}
EXTRA_WAIT = {z[0]: z[3] for z in ZONES}
ZONE_WEIGHT = {1: 9, 2: 8, 3: 6, 4: 7, 5: 5, 6: 6, 7: 5, 8: 4, 9: 9, 10: 3}

# driver_id, vehicle, joined_on
DRIVERS = [
    (101, "auto", date(2023, 4, 3)),
    (102, "auto", date(2024, 1, 15)),
    (103, "auto", date(2025, 7, 22)),
    (104, "auto", date(2026, 2, 9)),
    (105, "mini", date(2022, 10, 30)),
    (106, "mini", date(2024, 6, 11)),
    (107, "mini", date(2025, 3, 5)),
    (108, "mini", date(2026, 8, 18)),
    (109, "sedan", date(2023, 12, 1)),
    (110, "sedan", date(2025, 11, 27)),
]
# base fare and rupees per km, by vehicle (made up)
FARE = {"auto": (30, 15), "mini": (50, 14), "sedan": (80, 18)}


def pick_zone(exclude=None):
    zs = [z for z in ZONE_WEIGHT if z != exclude]
    return rng.choices(zs, weights=[ZONE_WEIGHT[z] for z in zs])[0]


def distance(a, b):
    (x1, y1), (x2, y2) = POS[a], POS[b]
    return max(1.2, math.hypot(x1 - x2, y1 - y2) * 1.35 + rng.uniform(-0.8, 1.5))


def peak(t):
    return t.hour in (8, 9, 17, 18, 19)


def main():
    trips = []
    for did, vehicle, _ in DRIVERS:
        day = FIRST_DAY
        zone = pick_zone()
        while day <= LAST_DAY:
            if rng.random() < 0.13:  # a day off
                day += timedelta(days=1)
                continue
            t = datetime(day.year, day.month, day.day, rng.randint(7, 9), rng.randint(0, 59))
            end = datetime(day.year, day.month, day.day, rng.randint(18, 21), rng.randint(0, 59))
            lunch_done = False
            while t < end:
                idle = min(60, max(1, int(rng.expovariate(1 / 11))))
                if not lunch_done and t.hour >= 13:
                    idle += rng.randint(35, 70)
                    lunch_done = True
                requested = t + timedelta(minutes=idle, seconds=rng.randint(0, 59))
                pickup_zone = zone if rng.random() < 0.7 else pick_zone()
                if rng.random() < 0.08:  # the rider cancels before pickup
                    trips.append({"driver_id": did, "pickup_zone": pickup_zone, "dropoff_zone": None,
                                  "requested_at": requested, "pickup_at": None, "dropoff_at": None,
                                  "status": "cancelled", "distance_km": None, "fare": None})
                    t = requested + timedelta(minutes=rng.randint(1, 8))
                    continue
                wait = 3 + EXTRA_WAIT[pickup_zone] + (4 if peak(requested) else 0) + rng.uniform(-1.5, 4)
                pickup = requested + timedelta(minutes=max(1.0, wait))
                drop_zone = pick_zone(exclude=pickup_zone) if rng.random() < 0.9 else pickup_zone
                km = round(distance(pickup_zone, drop_zone), 1)
                speed = 13 if peak(pickup) else 19  # km/h
                minutes = km / speed * 60 + rng.uniform(1, 6)
                dropoff = pickup + timedelta(minutes=minutes)
                base, per_km = FARE[vehicle]
                fare = round(base + per_km * km)
                trips.append({"driver_id": did, "pickup_zone": pickup_zone, "dropoff_zone": drop_zone,
                              "requested_at": requested, "pickup_at": pickup, "dropoff_at": dropoff,
                              "status": "completed", "distance_km": km, "fare": fare})
                zone = drop_zone
                t = dropoff
            day += timedelta(days=1)

    for tr in trips:
        for k in ("requested_at", "pickup_at", "dropoff_at"):
            if tr[k] is not None:
                tr[k] = tr[k].replace(microsecond=0)
    trips.sort(key=lambda tr: (tr["requested_at"], tr["driver_id"]))
    for i, tr in enumerate(trips):
        tr["trip_id"] = 1 + i

    # Planted: four trips whose drop time is before their pickup time (a phone's
    # clock was wrong), and three with zero distance but a fare (GPS lost).
    done = [tr for tr in trips if tr["status"] == "completed"]
    for tr in rng.sample(done, 4):
        tr["dropoff_at"] = tr["pickup_at"] - timedelta(minutes=rng.randint(3, 40), seconds=rng.randint(0, 59))
    for tr in rng.sample([tr for tr in done if tr["dropoff_at"] > tr["pickup_at"]], 3):
        tr["distance_km"] = 0.0

    def tstr(t):
        return "" if t is None else f"{t:%Y-%m-%d %H:%M:%S}"

    d = HERE / "trips"
    d.mkdir(exist_ok=True)

    def write_csv(name, header, rows):
        with (d / name).open("w", newline="", encoding="utf-8") as f:
            cw = csv.writer(f, lineterminator="\n")
            cw.writerow(header)
            cw.writerows(rows)

    write_csv("zones.csv", ["zone_id", "name"], [[z[0], z[1]] for z in ZONES])
    write_csv("drivers.csv", ["driver_id", "vehicle", "joined_on"], [[x[0], x[1], x[2].isoformat()] for x in DRIVERS])
    cols = ["trip_id", "driver_id", "pickup_zone_id", "dropoff_zone_id", "requested_at", "pickup_at", "dropoff_at",
            "status", "distance_km", "fare"]
    write_csv("trips.csv", cols,
              [[tr["trip_id"], tr["driver_id"], tr["pickup_zone"], "" if tr["dropoff_zone"] is None else tr["dropoff_zone"],
                tstr(tr["requested_at"]), tstr(tr["pickup_at"]), tstr(tr["dropoff_at"]), tr["status"],
                "" if tr["distance_km"] is None else f"{tr['distance_km']:.1f}",
                "" if tr["fare"] is None else tr["fare"]] for tr in trips])

    def lit(v):
        if v is None:
            return "NULL"
        if isinstance(v, str):
            return "'" + v.replace("'", "''") + "'"
        if isinstance(v, datetime):
            return f"'{v:%Y-%m-%d %H:%M:%S}'"
        if isinstance(v, date):
            return f"'{v.isoformat()}'"
        if isinstance(v, float):
            return f"{v:.1f}"
        return str(v)

    out = []
    w = out.append
    w("-- trips.sql: a month (1 to 30 Nov 2026) of cab and auto trips in Bengaluru for ten made-up drivers.")
    w("-- SYNTHETIC DATA. Drivers, trips, times, distances and fares are invented; the zone names are real")
    w("-- neighbourhoods, but everything about them here is made up.")
    w("-- Made by make_trips.py (seed 20261101); data card: README.md in the same folder.")
    w("-- The same rows as trips/*.csv. Times are India Standard Time, stored without a time zone.")
    w("")
    w("DROP TABLE IF EXISTS trips, drivers, zones;")
    w("")
    w("CREATE TABLE zones (")
    w("  zone_id integer PRIMARY KEY,")
    w("  name    text NOT NULL")
    w(");")
    w("")
    w("CREATE TABLE drivers (")
    w("  driver_id integer PRIMARY KEY,")
    w("  vehicle   text NOT NULL,  -- auto, mini or sedan")
    w("  joined_on date NOT NULL")
    w(");")
    w("")
    w("-- One row per trip request. Cancelled trips have no pickup, drop, distance or fare.")
    w("CREATE TABLE trips (")
    w("  trip_id         integer PRIMARY KEY,")
    w("  driver_id       integer NOT NULL REFERENCES drivers,")
    w("  pickup_zone_id  integer NOT NULL REFERENCES zones,")
    w("  dropoff_zone_id integer REFERENCES zones,")
    w("  requested_at    timestamp NOT NULL,")
    w("  pickup_at       timestamp,")
    w("  dropoff_at      timestamp,")
    w("  status          text NOT NULL,      -- completed or cancelled")
    w("  distance_km     numeric(5,1),")
    w("  fare            integer             -- rupees")
    w(");")
    w("")

    def insert(table, cols_, rows):
        w(f"INSERT INTO {table} ({', '.join(cols_)}) VALUES")
        for i, r in enumerate(rows):
            w("  (" + ", ".join(r) + ")" + ("," if i < len(rows) - 1 else ";"))
        w("")

    insert("zones", ["zone_id", "name"], [[str(z[0]), lit(z[1])] for z in ZONES])
    insert("drivers", ["driver_id", "vehicle", "joined_on"], [[str(x[0]), lit(x[1]), lit(x[2])] for x in DRIVERS])
    insert("trips", cols,
           [[str(tr["trip_id"]), str(tr["driver_id"]), str(tr["pickup_zone"]), lit(tr["dropoff_zone"]),
             lit(tr["requested_at"]), lit(tr["pickup_at"]), lit(tr["dropoff_at"]), lit(tr["status"]),
             lit(tr["distance_km"]), lit(tr["fare"])] for tr in trips])
    (HERE / "trips.sql").write_text("\n".join(out), encoding="utf-8")

    n_c = sum(tr["status"] == "cancelled" for tr in trips)
    print(f"{len(trips)} trips, {n_c} cancelled")


if __name__ == "__main__":
    main()
