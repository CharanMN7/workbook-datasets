"""A live ball-by-ball feed, replayed from a Cricsheet match, for the live cricket project.

The cricket is real: every delivery, run, wicket and review comes from the
Cricsheet match file you pass in, unchanged. The feed around it is synthetic,
made up by this file with a fixed seed:

  - Cricsheet's files carry no times. Every event_time (when a ball was
    bowled) and sent_time (when our app received the message) is made up.
  - The message format is this file's own, not any real data provider's.
  - When a review was upheld, Cricsheet records the outcome after the
    review. The feed first sends the on-field decision, then a correction.
    If the review overturned an "out", the kind of dismissal in the first
    message is a guess ("caught", no fielder named).

Each message is a dict:

    {"msg_id": "1535465-0042", "match_id": "1535465", "seq": 42,
     "type": "delivery" | "correction" | "status",
     "innings": 1, "super_over": False, "over": 0, "ball": 5,
     "batter": ..., "bowler": ..., "non_striker": ...,
     "runs_batter": 0, "wides": 1, "noballs": 0, "byes": 0, "legbyes": 0,
     "penalty": 0, "runs_total": 1,
     "wicket": None or {"kind": ..., "player_out": ..., "fielders": [...]},
     "status": None or "in_progress" | "waiting_for_review" | "innings_break" | "completed",
     "event_time": "2026-05-31T14:00:40Z", "sent_time": "2026-05-31T14:00:42Z"}

`seq` counts up through the match: a message sent later has a higher seq,
and a resent message keeps its msg_id and seq. `over` starts at 0, as in
Cricsheet; `ball` is the delivery's place in its over, counting wides and
no-balls, starting at 1. (match_id, innings, over, ball) names one delivery.
A Super Over's innings are numbered 3 and 4, with super_over True.

Faults planted, on purpose:

  - A connection drop late in the second innings, from the last two balls
    of one over into the next: messages wait about four minutes, then
    arrive in a rush, some out of order, and the two deliveries sent just
    before the drop arrive a second time.
  - A scorer's slip in the first innings: leg byes first sent as runs off
    the bat, then corrected three overs later. (Made up; Cricsheet's value
    is the one in the correction.)
  - Corrections after upheld reviews, each preceded by a
    "waiting_for_review" status message.
  - In a match with a Super Over, its deliveries arrive like any others.

    messages = feed("data/level-5/cricket/ipl-2026/1535465.json")
    messages = feed(path, seed=7)        # same match, other times and faults
"""

import json
import random
from datetime import datetime, timedelta, timezone

def _iso(t):
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def _flat(d):
    ex = d.get("extras", {})
    w = d.get("wickets", [])
    wicket = None
    if w:
        wicket = {"kind": w[0]["kind"], "player_out": w[0]["player_out"],
                  "fielders": [f["name"] for f in w[0].get("fielders", []) if "name" in f]}
    return {"batter": d["batter"], "bowler": d["bowler"], "non_striker": d["non_striker"],
            "runs_batter": d["runs"]["batter"], "wides": ex.get("wides", 0), "noballs": ex.get("noballs", 0),
            "byes": ex.get("byes", 0), "legbyes": ex.get("legbyes", 0), "penalty": ex.get("penalty", 0),
            "runs_total": d["runs"]["total"], "wicket": wicket}


def feed(path, seed=31):
    """Return the feed's messages for one match, in the order our app receives them."""
    with open(path, encoding="utf-8") as f:
        match = json.load(f)
    rng = random.Random(seed)
    match_id = str(path).replace("\\", "/").split("/")[-1].split(".")[0]
    day = datetime.strptime(match["info"]["dates"][0], "%Y-%m-%d")
    clock = day.replace(hour=14, tzinfo=timezone.utc)   # 19:30 IST; made up
    events = []   # (event_time, fields) in the order things happened

    def status(t, s):
        events.append((t, {"type": "status", "status": s}))

    status(clock, "in_progress")
    fix = None   # the scorer's mistake, waiting for its correction: (due_over, key, fields)
    for inn_no, inn in enumerate(match["innings"], start=1):
        so = bool(inn.get("super_over"))
        if inn_no > 1:
            clock += timedelta(minutes=10 if so else 20)
            status(clock, "in_progress")
        for over in inn["overs"]:
            clock += timedelta(seconds=rng.randint(45, 70))
            if fix and fix[0] == (inn_no, over["over"]):
                events.append((clock, {"type": "correction", **fix[1], **fix[2]}))
                fix = None
            for k, d in enumerate(over["deliveries"], start=1):
                key = {"innings": inn_no, "super_over": so, "over": over["over"], "ball": k}
                fields = _flat(d)
                legal = fields["wides"] == 0 and fields["noballs"] == 0
                clock += timedelta(seconds=rng.randint(36, 48) if legal else rng.randint(25, 35))
                review = d.get("review")
                if (fix is None and inn_no == 1 and over["over"] >= 6 and fields["legbyes"] > 0
                        and not fields["wicket"] and not review and over["over"] + 3 < len(inn["overs"])):
                    # the scorer first credits the leg byes to the batter; a correction
                    # three overs later moves them back
                    wrong = dict(fields, runs_batter=fields["legbyes"], legbyes=0)
                    events.append((clock, {"type": "delivery", **key, **wrong}))
                    fix = ((inn_no, over["over"] + 3), key, fields)
                elif review and review.get("decision") == "upheld":
                    batting = inn["team"]
                    first = dict(fields)
                    if review["by"] == batting:
                        # the batter was given out on the field; the review overturned it
                        first["wicket"] = {"kind": "caught", "player_out": review.get("batter", d["batter"]),
                                           "fielders": []}
                    else:
                        # given not out on the field; the fielding side's review overturned it
                        first["wicket"] = None
                    events.append((clock, {"type": "delivery", **key, **first}))
                    status(clock + timedelta(seconds=5), "waiting_for_review")
                    clock += timedelta(seconds=rng.randint(80, 140))
                    events.append((clock, {"type": "correction", **key, **fields}))
                    status(clock + timedelta(seconds=2), "in_progress")
                else:
                    events.append((clock, {"type": "delivery", **key, **fields}))
                if fields["wicket"]:
                    clock += timedelta(seconds=rng.randint(60, 100))
                elif fields["runs_batter"] >= 4:
                    clock += timedelta(seconds=rng.randint(10, 20))
        if inn_no < len(match["innings"]):
            status(clock + timedelta(seconds=30), "innings_break")
    status(clock + timedelta(minutes=3), "completed")

    # number the messages and work out when each one reaches us
    messages = []
    for seq, (t, fields) in enumerate(events, start=1):
        m = {"msg_id": f"{match_id}-{seq:04d}", "match_id": match_id, "seq": seq, "type": fields["type"]}
        for name in ["innings", "super_over", "over", "ball", "batter", "bowler", "non_striker",
                     "runs_batter", "wides", "noballs", "byes", "legbyes", "penalty", "runs_total", "wicket"]:
            m[name] = fields.get(name)
        m["status"] = fields.get("status")
        m["event_time"] = _iso(t)
        m["_sent"] = t + timedelta(seconds=rng.randint(1, 3))
        messages.append(m)

    # the connection drop: from the last two balls of an over near the end of
    # the second innings, for about four minutes, into the next over
    out = list(messages)
    overs2 = sorted({m["over"] for m in messages if m["innings"] == 2 and m["type"] == "delivery"})
    if len(overs2) >= 6:
        k = overs2[-3]
        balls = [m for m in messages if m["innings"] == 2 and m["over"] == k and m["type"] == "delivery"]
        dropped_at = balls[-2]["_sent"]
        back_at = dropped_at + timedelta(seconds=rng.randint(230, 260))
        stuck = [m for m in messages if dropped_at <= m["_sent"] < back_at]
        for m in stuck:
            m["_sent"] = back_at + timedelta(milliseconds=rng.randint(0, 4000))
        # the two deliveries sent just before the drop, sent again after it
        before = [m for m in messages if m["_sent"] < dropped_at and m["type"] == "delivery"][-2:]
        for m in before:
            again = dict(m)
            again["_sent"] = back_at + timedelta(milliseconds=rng.randint(4000, 5000))
            out.append(again)
    out.sort(key=lambda m: (m["_sent"], m["seq"]))
    for m in out:
        m["sent_time"] = _iso(m.pop("_sent"))
    return [json.loads(json.dumps(m)) for m in out]


if __name__ == "__main__":
    import sys
    msgs = feed(sys.argv[1])
    print(len(msgs), "messages")
    for m in msgs[:3]:
        print(json.dumps(m))
