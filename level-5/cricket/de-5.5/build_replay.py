"""Build session 5.5's replay files from Cricsheet's IPL JSON.

Usage: python -I build_replay.py <folder with Cricsheet's 1535465.json and 1535464.json> <output folder>

Deliveries, runs and wickets come from Cricsheet unchanged. Cricsheet's files
carry no times, so event_time (when a ball was bowled) and arrival_time (when
the stream received it) are synthetic: made up here, with a fixed seed, and
planted with late deliveries on purpose. See README.md.
"""

import csv
import json
import random
import sys
from datetime import datetime, timedelta
from pathlib import Path

FIELDS = ["seq", "match_id", "stage", "innings", "batting_team", "ball", "over_no", "batter", "bowler",
          "runs_batter", "runs_extras", "runs_total", "is_wicket", "wicket_kind", "player_out",
          "event_time", "arrival_time"]


def deliveries(match):
    out = []
    for inn_no, inn in enumerate(match["innings"], start=1):
        for over in inn["overs"]:
            for k, d in enumerate(over["deliveries"]):
                w = d.get("wickets", [])
                out.append({
                    "innings": inn_no,
                    "batting_team": inn["team"],
                    "over": over["over"],
                    "ball": d.get("actual_delivery", f"{over['over']}.{k + 1}"),
                    "over_no": over["over"] + 1,
                    "batter": d["batter"],
                    "bowler": d["bowler"],
                    "runs_batter": d["runs"]["batter"],
                    "runs_extras": d["runs"]["extras"],
                    "runs_total": d["runs"]["total"],
                    "is_wicket": 1 if w else 0,
                    "wicket_kind": w[0]["kind"] if w else "",
                    "player_out": w[0]["player_out"] if w else "",
                    "last_in_over": k == len(over["deliveries"]) - 1,
                })
    return out


def clock(ds, start, rng):
    t = start
    prev_innings = 1
    for d in ds:
        if d["innings"] != prev_innings:
            t += timedelta(minutes=20)  # innings break
            prev_innings = d["innings"]
        d["event_dt"] = t
        d["arrival_dt"] = t + timedelta(seconds=round(1 + min(7.0, rng.expovariate(1 / 1.5)), 1))
        t += timedelta(seconds=rng.uniform(30, 46))
        if d["last_in_over"]:
            t += timedelta(seconds=rng.uniform(50, 70))


def write(path, match_id, stage, ds):
    ds = sorted(ds, key=lambda d: (d["arrival_dt"], d["seq"]))
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
        w.writeheader()
        for d in ds:
            row = {k: d.get(k, "") for k in FIELDS}
            row.update(match_id=match_id, stage=stage,
                       event_time=d["event_dt"].strftime("%Y-%m-%d %H:%M:%S"),
                       arrival_time=d["arrival_dt"].strftime("%Y-%m-%d %H:%M:%S"))
            w.writerow(row)


def main(src, out):
    src, out = Path(src), Path(out)

    # The final (workshop)
    m = json.loads((src / "1535465.json").read_text(encoding="utf-8"))
    ds = deliveries(m)
    for i, d in enumerate(ds, start=1):
        d["seq"] = i
    rng = random.Random(55)
    clock(ds, datetime(2026, 5, 31, 19, 30, 0), rng)
    # planted 1: the chase's 14th over (13.1 to 13.6) is held back and arrives
    # together, just after ball 14.3 arrived
    held = [d for d in ds if d["innings"] == 2 and d["over"] == 13]
    after = next(d for d in ds if d["innings"] == 2 and d["ball"] == "14.3")
    for j, d in enumerate(held):
        d["arrival_dt"] = after["arrival_dt"] + timedelta(seconds=2 + j)
    # planted 2: three first-innings deliveries re-sent 7 to 9 minutes late
    for d, mins in zip([ds[30], ds[61], ds[95]], (7.2, 8.1, 9.0)):
        d["arrival_dt"] = d["event_dt"] + timedelta(minutes=mins)
    write(out / "final-2026.csv", "1535465", "Final", ds)

    # Qualifier 2 (lab)
    m = json.loads((src / "1535464.json").read_text(encoding="utf-8"))
    ds = deliveries(m)
    for i, d in enumerate(ds, start=1):
        d["seq"] = i
    rng = random.Random(56)
    clock(ds, datetime(2026, 5, 29, 19, 30, 0), rng)
    # planted: ten deliveries 1 to 4 minutes late, two 11 minutes late
    for idx in rng.sample(range(10, len(ds) - 10), 12)[:10]:
        ds[idx]["arrival_dt"] = ds[idx]["event_dt"] + timedelta(seconds=rng.uniform(60, 240))
    for idx in (70, 180):
        ds[idx]["arrival_dt"] = ds[idx]["event_dt"] + timedelta(minutes=11)
    write(out / "qualifier2-2026.csv", "1535464", "Qualifier 2", ds)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
