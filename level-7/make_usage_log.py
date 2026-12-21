"""Make the synthetic LLM usage log for the Level 7 project "LLM usage, cost and latency warehouse".

Run it on your laptop with Python 3.14 (no packages needed):

    python make_usage_log.py --out usage-data
    python make_usage_log.py --out usage-data --requests-per-day 2000

It writes three files into the folder you name:

- spans.jsonl: one OpenTelemetry-style span per line, shaped like the GenAI
  semantic conventions v0.1.0 and flattened (the same shape as session 7.4's
  spans.jsonl). A request is a root span with app.feature and app.user_hash;
  its model calls are child spans with the gen_ai.* attributes.
- prices.csv: the provider's prices per million tokens, with the dates each
  price was valid.
- provider_daily_costs.csv: the provider's own daily usage and cost report,
  per model, with costs in US cents as decimal strings.

Everything is synthetic. Tamarind Bank's assistant, the provider "Saaral" and
its models and prices are made up for the Data Engineering Workbook. The
output is deterministic: the same arguments give the same files.

The data has the kinds of trouble real logs have, on purpose: a deprecated
attribute name in the first days, retried calls, two bad days, and at least
one day on which your spans and the provider's report won't agree. Finding
and explaining them is the project.
"""

import argparse
import csv
import hashlib
import json
import random
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

IST = timezone(timedelta(hours=5, minutes=30))
PROVIDER = "saaral"
LITE, LITE_SNAP = "saaral-lite", "saaral-lite-2026-10-01"
PRO, PRO_SNAP = "saaral-pro", "saaral-pro-2026-09-15"

# model, valid_from, valid_to (exclusive, empty if still valid), USD per million tokens: input, cached input, output
PRICES = [
    (LITE_SNAP, "2026-10-01", "", "0.20", "0.02", "0.80"),
    (PRO_SNAP, "2026-09-15", "2026-11-16", "1.00", "0.10", "4.00"),
    (PRO_SNAP, "2026-11-16", "", "1.25", "0.125", "5.00"),
]
SHARE = {"help_answers": 0.6, "complaint_triage": 0.25, "statement_summary": 0.15}


def price_on(model, day):
    for m, start, end, p_in, p_cached, p_out in PRICES:
        if m == model and start <= day and (not end or day < end):
            return Decimal(p_in), Decimal(p_cached), Decimal(p_out)
    raise KeyError((model, day))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default="usage-data", help="folder to write into")
    ap.add_argument("--start", default="2026-11-01", help="first day, YYYY-MM-DD")
    ap.add_argument("--days", type=int, default=30)
    ap.add_argument("--requests-per-day", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=20261201)
    args = ap.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    rng = random.Random(args.seed)
    users = [hashlib.sha256(f"user-{args.seed}-{i}".encode()).hexdigest()[:16] for i in range(max(50, args.requests_per_day))]
    billed = defaultdict(lambda: [0, 0, 0, Decimal(0)])   # (day, model) -> input, cached, output, cost USD

    def hexid(n):
        return "%0*x" % (n, rng.getrandbits(4 * n))

    def iso(t):
        return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.") + f"{t.microsecond // 1000:03d}Z"

    start = datetime.fromisoformat(args.start).replace(tzinfo=IST)
    bad = {(LITE, (start + timedelta(days=16)).strftime("%Y-%m-%d")): ("slow", 0.2),
           (PRO, (start + timedelta(days=25)).strftime("%Y-%m-%d")): ("errors", 0.3)}
    lossy_day = (start + timedelta(days=18)).strftime("%Y-%m-%d")   # the exporter lost some spans that day
    old_names_until = (start + timedelta(days=5)).strftime("%Y-%m-%d")

    with (out / "spans.jsonl").open("w", encoding="utf-8") as f:
        for d in range(args.days):
            day0 = start + timedelta(days=d)
            day = day0.strftime("%Y-%m-%d")
            weekend = day0.weekday() >= 5
            n_requests = int(args.requests_per_day * (0.7 if weekend else 1.0))
            for _ in range(n_requests):
                feature = rng.choices(list(SHARE), weights=list(SHARE.values()))[0]
                model, snap = (PRO, PRO_SNAP) if feature == "statement_summary" else (LITE, LITE_SNAP)
                trace = hexid(32)
                root = hexid(16)
                t0 = day0 + timedelta(seconds=rng.randint(7 * 3600, 23 * 3600), milliseconds=rng.randint(0, 999))
                t = t0 + timedelta(milliseconds=rng.randint(2, 8))
                provider_attr = {"gen_ai.system": PROVIDER} if day < old_names_until else {"gen_ai.provider.name": PROVIDER}
                lines = []
                for attempt in range(1, 4):
                    kind, p_err = bad.get((model, day), (None, 0.004))
                    failed = attempt < 3 and rng.random() < p_err
                    base = rng.lognormvariate(6.6, 0.35) if model == LITE else rng.lognormvariate(7.6, 0.35)
                    if kind == "slow":
                        base *= 3.2
                    attrs = {"gen_ai.operation.name": "chat", **provider_attr, "gen_ai.request.model": model}
                    if failed:
                        err = rng.choice(["timeout", "429", "500"])
                        ms = {"timeout": 10000, "429": rng.randint(40, 120), "500": rng.randint(200, 900)}[err]
                        attrs["error.type"] = err
                        status = "ERROR"
                    else:
                        if feature == "help_answers":
                            cached, inp, outp = 1200, 1200 + rng.randint(600, 1400), rng.randint(90, 320)
                        elif feature == "complaint_triage":
                            cached, inp, outp = 0, rng.randint(250, 700), rng.randint(5, 30)
                        else:
                            cached, inp, outp = 0, rng.randint(2200, 4200), rng.randint(200, 500)
                        attrs.update({"gen_ai.response.model": snap, "gen_ai.usage.input_tokens": inp,
                                      "gen_ai.usage.output_tokens": outp, "gen_ai.response.finish_reasons": ["stop"]})
                        if cached:
                            attrs["gen_ai.usage.cache_read.input_tokens"] = cached
                        ms = int(base)
                        status = "UNSET"
                        p_in, p_cached, p_out = price_on(snap, day)
                        b = billed[(day, snap)]
                        b[0] += inp
                        b[1] += cached
                        b[2] += outp
                        b[3] += ((inp - cached) * p_in + cached * p_cached + outp * p_out) / Decimal(1_000_000)
                    end = t + timedelta(milliseconds=ms)
                    lines.append({"trace_id": trace, "span_id": hexid(16), "parent_span_id": root,
                                  "name": f"chat {model}", "kind": "CLIENT", "start_time": iso(t), "end_time": iso(end),
                                  "status": status, "attributes": attrs})
                    t = end + timedelta(milliseconds=rng.randint(200, 1200) if failed else 0)
                    if not failed:
                        break
                root_span = {"trace_id": trace, "span_id": root, "parent_span_id": None,
                             "name": f"POST /assist/{feature}", "kind": "SERVER", "start_time": iso(t0),
                             "end_time": iso(t + timedelta(milliseconds=rng.randint(2, 15))), "status": "UNSET",
                             "attributes": {"service.name": "tamarind-assistant", "app.feature": feature,
                                            "app.user_hash": rng.choice(users)}}
                if day == lossy_day and rng.random() < 0.03:
                    continue   # the provider billed these calls, but their spans never reached the log
                for s in [root_span] + lines:
                    f.write(json.dumps(s, separators=(",", ":")) + "\n")

    with (out / "prices.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["model", "valid_from", "valid_to", "usd_per_m_input", "usd_per_m_cached_input", "usd_per_m_output"])
        w.writerows(PRICES)

    with (out / "provider_daily_costs.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["date", "model", "input_tokens", "cached_input_tokens", "output_tokens", "cost_usd_cents"])
        for (day, model), (inp, cached, outp, cost) in sorted(billed.items()):
            cents = (cost * 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            w.writerow([day, model, inp, cached, outp, str(cents)])

    for p in sorted(out.iterdir()):
        print(f"{p}  {p.stat().st_size:,} bytes")


if __name__ == "__main__":
    main()
