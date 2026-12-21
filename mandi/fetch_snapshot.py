"""Build the mandi price snapshot used by the pilot (session 1.1 and the mandi project).

Source: data.gov.in resource "Variety-wise Daily Market Prices Data of Commodity"
(id 35985678-0d79-46b4-9ed6-6f13308a1d24), generated through the Agmarknet portal.
Page: https://www.data.gov.in/resource/variety-wise-daily-market-prices-data-commodity
Licence: Government Open Data License - India (stated in the page footer).

One CSV per state per day, exactly as the API returns it. Nothing is cleaned here:
the files are the raw source the course works from.

Usage (Python 3.12, standard library only):
    DATA_GOV_IN_API_KEY=<key> python fetch_snapshot.py 2026-11-19 2026-12-18 "Andhra Pradesh" Telangana Karnataka

A key comes with a free data.gov.in account (My Account, then Generate API Key).
"""

import csv
import io
import os
import sys
import time
import urllib.parse
import urllib.request
from datetime import date, timedelta
from pathlib import Path

RESOURCE = "35985678-0d79-46b4-9ed6-6f13308a1d24"
BASE = f"https://api.data.gov.in/resource/{RESOURCE}"
OUT = Path(__file__).parent / "raw"


def fetch(key: str, state: str, day: date) -> bytes:
    params = {
        "api-key": key,
        "format": "csv",
        "offset": "0",
        "limit": "all",
        "filters[State]": state,
        "filters[Arrival_Date]": day.strftime("%d/%m/%Y"),
    }
    url = BASE + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": "workbook-snapshot/1.0"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                return resp.read()
        except Exception as exc:  # retry with backoff, then give up loudly
            if attempt == 3:
                raise
            wait = 2 ** attempt * 5
            print(f"  retry {attempt + 1} after {exc!r}; waiting {wait}s", file=sys.stderr)
            time.sleep(wait)
    raise RuntimeError("unreachable")


def main() -> None:
    key = os.environ.get("DATA_GOV_IN_API_KEY")
    if not key:
        sys.exit("Set DATA_GOV_IN_API_KEY first.")
    start, end = date.fromisoformat(sys.argv[1]), date.fromisoformat(sys.argv[2])
    states = sys.argv[3:]
    OUT.mkdir(parents=True, exist_ok=True)
    day = start
    while day <= end:
        for state in states:
            body = fetch(key, state, day)
            rows = list(csv.reader(io.StringIO(body.decode("utf-8"))))
            slug = state.lower().replace(" ", "-")
            path = OUT / f"{day.isoformat()}_{slug}.csv"
            path.write_bytes(body)
            print(f"{path.name}: {len(rows) - 1} rows, {len(body)} bytes")
            time.sleep(1)  # be polite to a free public API
        day += timedelta(days=1)


if __name__ == "__main__":
    main()
