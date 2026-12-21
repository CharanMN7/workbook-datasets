"""Make the synthetic bhavcopy sample for the point-in-time NSE prices project (Level 3).

None of this is NSE data. The companies, symbols, ISINs, prices and volumes are
invented. Only three things are real: the trading days (NSE was closed on
Wednesday 17 July 2024 for Muharram), the date of the format change (old files
ran in parallel with the UDiFF files until 5 July 2024 and stopped from 8 July
2024), and the two files' column layouts. The seed makes the output the same
every time.

    python make_sample.py
"""
import csv
import random
from datetime import date, timedelta
from pathlib import Path

SEED = 8072024
OUT = Path(__file__).parent / "downloads"
FIRST, LAST = date(2024, 6, 24), date(2024, 7, 19)
HOLIDAYS = {date(2024, 7, 17)}
OLD_LAST = date(2024, 7, 5)       # old-format files: up to here
UDIFF_FIRST = date(2024, 7, 1)    # UDiFF files: from here (both formats for 1 to 5 July)
NOT_DOWNLOADED = {date(2024, 7, 11)}   # a trading day whose UDiFF file the learner "missed"

OLD_COLS = ["SYMBOL", "SERIES", "OPEN", "HIGH", "LOW", "CLOSE", "LAST", "PREVCLOSE",
            "TOTTRDQTY", "TOTTRDVAL", "TIMESTAMP", "TOTALTRADES", "ISIN", ""]
UDIFF_COLS = ["TradDt", "BizDt", "Sgmt", "Src", "FinInstrmTp", "FinInstrmId", "ISIN", "TckrSymb", "SctySrs",
              "XpryDt", "FininstrmActlXpryDt", "StrkPric", "OptnTp", "FinInstrmNm", "OpnPric", "HghPric",
              "LwPric", "ClsPric", "LastPric", "PrvsClsgPric", "UndrlygPric", "SttlmPric", "OpnIntrst",
              "ChngInOpnIntrst", "TtlTradgVol", "TtlTrfVal", "TtlNbOfTxsExctd", "SsnId", "NewBrdLotQty",
              "Rmks", "Rsvd01", "Rsvd02", "Rsvd03", "Rsvd04"]

# symbol, series, name, token, ISIN, first price, first day, last day, (ex_date, factor) or None
SECURITIES = [
    ("SYNTEA", "EQ", "SYNTHETIC TEA ESTATES LTD", 990001, "INESYN000011", 952.0, FIRST, LAST, (date(2024, 7, 10), 5)),
    ("SYNBANK", "EQ", "SYNTHETIC BANK LTD", 990002, "INESYN000029", 418.0, FIRST, LAST, (date(2024, 7, 2), 2)),
    ("SYNSTEEL", "EQ", "SYNTHETIC STEEL LTD", 990003, "INESYN000037", 131.0, FIRST, LAST, None),
    ("SYNPHARMA", "EQ", "SYNTHETIC PHARMA LTD", 990004, "INESYN000045", 86.0, FIRST, date(2024, 7, 5), None),
    ("SYNCEMENT", "EQ", "SYNTHETIC CEMENT LTD", 990005, "INESYN000052", 1790.0, date(2024, 7, 15), LAST, None),
    ("SYNAUTO", "BE", "SYNTHETIC AUTO PARTS LTD", 990006, "INESYN000060", 61.0, FIRST, LAST, None),
]


def trading_days():
    d = FIRST
    while d <= LAST:
        if d.weekday() < 5 and d not in HOLIDAYS:
            yield d
        d += timedelta(days=1)


def r2(x):
    return f"{x:.2f}"


def main():
    rng = random.Random(SEED)
    days = list(trading_days())
    rows = {d: [] for d in days}
    for sym, series, name, token, isin, price, first, last, action in SECURITIES:
        prev = None
        for d in days:
            if d < first or d > last:
                continue
            if action and d == action[0]:
                price = price / action[1]          # the ex-date: the price per share drops by the factor
            drift = rng.gauss(0, 0.012)
            open_ = price * (1 + rng.gauss(0, 0.004))
            close = price * (1 + drift)
            high = max(open_, close) * (1 + abs(rng.gauss(0, 0.006)))
            low = min(open_, close) * (1 - abs(rng.gauss(0, 0.006)))
            last_ = close * (1 + rng.gauss(0, 0.001))
            vol = int(rng.lognormvariate(11, 0.5) * (5 if action and d >= action[0] else 1))
            trades = max(1, vol // rng.randrange(40, 120))
            turnover = vol * (open_ + close) / 2
            rows[d].append(dict(sym=sym, series=series, name=name, token=token, isin=isin, open=open_, high=high,
                                low=low, close=close, last=last_, prev=prev if prev is not None else close,
                                vol=vol, turnover=turnover, trades=trades))
            prev = close
            price = close

    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.csv"):
        old.unlink()
    n_files = 0
    for d in days:
        if d <= OLD_LAST:
            p = OUT / f"cm{d.strftime('%d')}{d.strftime('%b').upper()}{d.year}bhav.csv"
            with p.open("w", newline="", encoding="utf-8") as f:
                w = csv.writer(f, lineterminator="\n")
                w.writerow(OLD_COLS)
                for r in rows[d]:
                    w.writerow([r["sym"], r["series"], r2(r["open"]), r2(r["high"]), r2(r["low"]), r2(r["close"]),
                                r2(r["last"]), r2(r["prev"]), r["vol"], r2(r["turnover"]),
                                f"{d.strftime('%d')}-{d.strftime('%b').upper()}-{d.year}", r["trades"], r["isin"], ""])
            n_files += 1
        if d >= UDIFF_FIRST and d not in NOT_DOWNLOADED:
            p = OUT / f"BhavCopy_NSE_CM_0_0_0_{d.strftime('%Y%m%d')}_F_0000.csv"
            with p.open("w", newline="", encoding="utf-8") as f:
                w = csv.writer(f, lineterminator="\n")
                w.writerow(UDIFF_COLS)
                for r in rows[d]:
                    w.writerow([d.isoformat(), d.isoformat(), "CM", "NSE", "STK", r["token"], r["isin"], r["sym"],
                                r["series"], "", "", "", "", r["name"], r2(r["open"]), r2(r["high"]), r2(r["low"]),
                                r2(r["close"]), r2(r["last"]), r2(r["prev"]), "", r2(r["close"]), "", "",
                                r["vol"], r2(r["turnover"]), r["trades"], "F1", 1, "", "", "", "", ""])
            n_files += 1
    print(n_files, "files in", OUT.name)


if __name__ == "__main__":
    main()
