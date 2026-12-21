"""Builds every synthetic data file in data/level-7/ for the Level 7 lessons.

Run from this folder with any Python 3.11 or later, no packages needed:

    python3 build_data.py

Everything it writes is synthetic and made up for the Data Engineering
Workbook: Tamarind Bank is a fictional bank, its policies are not the rules
of any real bank or regulator, and the spans describe a fictional app calling
fictional models from a fictional provider. The output is deterministic: the
same script writes the same files every time.
"""

import csv
import hashlib
import json
import random
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

from extract import extract, extract_text
from toy_embed import embed

HERE = Path(__file__).parent
IST = timezone(timedelta(hours=5, minutes=30))

# ---------------------------------------------------------------------------
# 1. Tamarind Bank's policy pages, as a crawler would fetch them each day
# ---------------------------------------------------------------------------

DOCS = {
    "failed-transfers": [
        (
            "Refunds for failed transfers",
            [
                ("What counts as a failed transfer",
                 "A transfer has failed when money leaves your Tamarind Bank account but the person or shop you paid does not receive it. "
                 "This can happen when the other bank's system is down or the payee's account details are wrong."),
                ("When you get your money back",
                 "We return the amount to your account within 2 working days of the failed transfer. "
                 "You do not need to ask us: the refund happens on its own."),
                ("Compensation for late refunds",
                 "If the refund takes longer than 2 working days, we add ₹50 to your account for every extra day until the refund reaches you."),
                ("If the money still has not come back",
                 "Raise a complaint in the app under Help, then Failed transfer, and quote the transaction reference. "
                 "Our complaints policy explains what happens next."),
            ],
        ),
        (
            "Refunds for failed transfers",
            [
                ("What counts as a failed transfer",
                 "A transfer has failed when money leaves your Tamarind Bank account but the person or shop you paid does not receive it. "
                 "This can happen when the other bank's system is down or the payee's account details are wrong."),
                ("When you get your money back",
                 "We return the amount to your account within 1 working day of the failed transfer. "
                 "You do not need to ask us: the refund happens on its own."),
                ("Compensation for late refunds",
                 "If the refund takes longer than 1 working day, we add ₹50 to your account for every extra day until the refund reaches you."),
                ("If the money still has not come back",
                 "Raise a complaint in the app under Help, then Failed transfer, and quote the transaction reference. "
                 "Our complaints policy explains what happens next."),
            ],
        ),
    ],
    "debit-cards": [
        (
            "Debit card charges and lost cards",
            [
                ("Annual fee",
                 "The classic debit card has an annual fee of ₹150, charged in the month the card was issued. "
                 "We waive the fee if your average monthly balance stays above ₹10,000."),
                ("Lost or stolen cards",
                 "Block a lost or stolen card at once in the app, or call the 24-hour helpline. "
                 "Once a card is blocked nobody can use it, and you are not liable for payments made after you reported the loss."),
                ("Replacement cards",
                 "A replacement card costs ₹200 and arrives by post within 7 days."),
                ("Using your card abroad",
                 "International use is switched off when a card is issued. "
                 "Switch it on in the app before you travel. Payments in a foreign currency carry a 3.5% markup."),
            ],
        ),
        (
            "Debit card charges and lost cards",
            [
                ("Annual fee",
                 "The classic debit card has an annual fee of ₹150, charged in the month the card was issued. "
                 "We waive the fee if your average monthly balance stays above ₹10,000."),
                ("Lost or stolen cards",
                 "Block a lost or stolen card at once in the app, or call the 24-hour helpline. "
                 "Once a card is blocked nobody can use it, and you are not liable for payments made after you reported the loss."),
                ("Replacement cards",
                 "A replacement card costs ₹250 and arrives by post within 5 working days. "
                 "You can track it in the app."),
                ("Using your card abroad",
                 "International use is switched off when a card is issued. "
                 "Switch it on in the app before you travel. Payments in a foreign currency carry a 3% markup."),
            ],
        ),
    ],
    "fixed-deposits": [
        (
            "Fixed deposits",
            [
                ("Opening a deposit",
                 "You can open a fixed deposit from ₹1,000, for any term from 7 days to 10 years. "
                 "The interest rate is fixed on the day you open it and does not change during the term."),
                ("Breaking a deposit early",
                 "You can close a fixed deposit before it matures. "
                 "We then pay interest at the rate for the time the money actually stayed with us, minus a penalty of 1 percentage point."),
                ("Interest and tax",
                 "Interest is paid every quarter or at maturity, as you choose. "
                 "Tax may be deducted from the interest; the app shows how much."),
                ("Renewal",
                 "Unless you choose otherwise, a deposit renews for the same term at the rate on its maturity day."),
            ],
        ),
    ],
    "kyc-updates": [
        (
            "Keeping your KYC up to date",
            [
                ("Why we ask",
                 "KYC, short for know your customer, is how a bank confirms who its customers are. "
                 "We ask you to update your details from time to time so our records stay correct."),
                ("How often you update",
                 "Customers in the low-risk group update their KYC every 9 years, the medium-risk group every 6 years and the high-risk group every 3 years. "
                 "The app shows your due date."),
                ("Documents we accept",
                 "Any one official identity document that shows your address, such as a passport, a voter ID card or a driving licence, together with your PAN card."),
                ("Updating without visiting a branch",
                 "If nothing has changed, confirm your details in the app. "
                 "If your address has changed, upload the new proof in the app or complete a video call with our staff."),
            ],
        ),
    ],
    "lockers": [
        (
            "Safe deposit lockers",
            [
                ("Rent",
                 "Locker rent is ₹2,500 a year for a small locker and ₹6,000 a year for a large one, paid in advance."),
                ("Opening your locker",
                 "You can open your locker during branch hours, Monday to Saturday, with your key and a signature."),
                ("Nominees",
                 "Name up to two nominees, so your family can reach the locker's contents without a court order."),
            ],
        ),
    ],
    "complaints": [
        (
            "How to raise a complaint",
            [
                ("Where to complain",
                 "Raise a complaint in the app under Help, at any branch, or by calling the helpline. "
                 "Each complaint gets a reference number."),
                ("How long it takes",
                 "We acknowledge a complaint within 1 working day and aim to resolve it within 15 days."),
                ("If you are not satisfied",
                 "Write to our principal nodal officer at the address in the app. "
                 "If you still have no answer after 30 days, you may take the complaint to the banking ombudsman."),
            ],
        ),
    ],
    "transfer-limits": [
        (
            "Transfer limits",
            [
                ("Daily limits",
                 "You can send up to ₹1,00,000 a day by instant transfer from the app. "
                 "A new payee can receive up to ₹10,000 in the first 24 hours after you add them."),
                ("Raising your limit",
                 "Raise your daily limit in the app under Settings, then Limits. "
                 "A higher limit takes effect after 4 hours."),
                ("Why the limits exist",
                 "Limits cap what a fraudster can take if someone else gets into your account."),
            ],
        ),
    ],
}

# Which version of each document the site serves on each day of the week.
# None: the page is gone (withdrawn).
DAYS = ["2026-11-02", "2026-11-03", "2026-11-04", "2026-11-05", "2026-11-06", "2026-11-07", "2026-11-08"]
SERVED = {
    #                  day1 day2 day3 day4 day5 day6 day7
    "failed-transfers": [1, 1, 1, 1, 1, 2, 2],
    "debit-cards":      [1, 2, 2, 2, 2, 2, 2],
    "fixed-deposits":   [1, 1, 1, 1, 1, 1, 1],
    "kyc-updates":      [1, 1, 1, 1, 1, 1, 1],
    "lockers":          [1, 1, 1, 1, None, None, None],
    "complaints":       [1, 1, 1, 1, 1, 1, 1],
    "transfer-limits":  [None, None, 1, 1, 1, 1, 1],
}
POLICY_NO = {
    "failed-transfers": "TB-POL-03", "debit-cards": "TB-POL-07", "fixed-deposits": "TB-POL-11",
    "kyc-updates": "TB-POL-02", "lockers": "TB-POL-15", "complaints": "TB-POL-01", "transfer-limits": "TB-POL-19",
}


def page_html(doc_id, version, day, reflow=False):
    title, sections = DOCS[doc_id][version - 1]
    stamp = datetime.fromisoformat(day).strftime("%d %b %Y")
    lines = [
        "<!DOCTYPE html>",
        '<html lang="en">',
        f"<head><meta charset=\"utf-8\"><title>{title} | Tamarind Bank</title></head>",
        "<body>",
        "<nav>Home | Accounts | Cards | Deposits | Help</nav>",
        "<main>",
        f"<h1>{title}</h1>",
        f'<p class="policy-no">{POLICY_NO[doc_id]}</p>',
    ]
    for heading, text in sections:
        lines.append(f"<h2>{heading}</h2>")
        if reflow:
            # The same words, wrapped differently: the kind of change a site
            # makes when it updates its templates.
            words = text.split()
            mid = len(words) // 2
            lines.append("<p>\n  " + " ".join(words[:mid]) + "\n  " + " ".join(words[mid:]) + "\n</p>")
        else:
            lines.append(f"<p>{text}</p>")
    lines += [
        "</main>",
        "<footer>Tamarind Bank is a fictional bank, made up for the Data Engineering Workbook. "
        f"Page generated {stamp}, 06:00 IST.</footer>",
        "</body>",
        "</html>",
        "",
    ]
    return "\n".join(lines)


def write_fetches():
    root = HERE / "fetches"
    if root.exists():
        shutil.rmtree(root)
    for d, day in enumerate(DAYS):
        folder = root / day
        folder.mkdir(parents=True)
        for doc_id, versions in SERVED.items():
            v = versions[d]
            if v is None:
                continue
            reflow = doc_id == "complaints" and day >= "2026-11-05"
            (folder / f"{doc_id}.html").write_text(page_html(doc_id, v, day, reflow), encoding="utf-8")


# ---------------------------------------------------------------------------
# 2. Chunks: what session 7.2's pipeline produces, for sessions 7.1, 7.3, 7.5
# ---------------------------------------------------------------------------

def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def chunk_sections(doc_id, version, html):
    doc = extract(html)
    out = []
    for n, (heading, text) in enumerate(doc["sections"], start=1):
        out.append({
            "chunk_id": f"{doc_id}:v{version}:{n}",
            "doc_id": doc_id,
            "version": version,
            "chunk_no": n,
            "title": doc["title"],
            "heading": heading,
            "text": f"{doc['title']}. {heading}. {text}",
        })
    return out


def chunk_windows(doc_id, version, html, size=24, overlap=6):
    """A second chunking: windows of `size` words that ignore headings."""
    doc = extract(html)
    body = " ".join(f"{h}. {t}" for h, t in doc["sections"]).split()
    out = []
    start, n = 0, 0
    while start < len(body):
        n += 1
        piece = " ".join(body[start:start + size])
        out.append({
            "chunk_id": f"{doc_id}:v{version}:w{n}",
            "doc_id": doc_id,
            "version": version,
            "chunk_no": n,
            "title": doc["title"],
            "text": f"{doc['title']}. {piece}",
        })
        if start + size >= len(body):
            break
        start += size - overlap
    return out


def week_chunks():
    """Every chunk the 7.2 pipeline makes over the week, with the day it first appears."""
    seen = {}
    rows = []
    for d, day in enumerate(DAYS):
        for doc_id, versions in SERVED.items():
            v = versions[d]
            if v is None or (doc_id, v) in seen:
                continue
            seen[(doc_id, v)] = day
            html = (HERE / "fetches" / day / f"{doc_id}.html").read_text(encoding="utf-8")
            for c in chunk_sections(doc_id, v, html):
                c["first_day"] = day
                c["text_hash"] = sha(c["text"])
                rows.append(c)
    return rows


def write_json(name, rows):
    (HERE / name).write_text(json.dumps(rows, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


QUESTIONS_71 = [
    ("q1", "My payment failed. When will I get my money back?"),
    ("q2", "I lost my debit card. What should I do?"),
    ("q3", "Can I close my fixed deposit before it matures?"),
    ("q4", "How often do I have to update my KYC?"),
    ("q5", "Who do I write to if my complaint is not sorted out?"),
    ("q6", "What is the interest rate on a home loan?"),
]


def write_chunk_files():
    week = week_chunks()
    write_json("week_chunks.json", week)

    day1 = [c for c in week if c["first_day"] == DAYS[0]]
    kb = []
    for c in day1:
        kb.append({k: c[k] for k in ("chunk_id", "doc_id", "version", "chunk_no", "title", "heading", "text")}
                  | {"model": "toy-embed-1", "embedding": embed(c["text"], "toy-embed-1")})
    write_json("kb_chunks.json", kb)
    write_json("kb_questions.json", [
        {"question_id": q, "question": t, "model": "toy-embed-1", "embedding": embed(t, "toy-embed-1")}
        for q, t in QUESTIONS_71
    ])

    # The current index at the end of the week, chunked two ways, for 7.5.
    last = DAYS[-1]
    by_section, by_window = [], []
    for doc_id, versions in SERVED.items():
        v = versions[-1]
        if v is None:
            continue
        html = (HERE / "fetches" / last / f"{doc_id}.html").read_text(encoding="utf-8")
        for c in chunk_sections(doc_id, v, html):
            by_section.append({k: c[k] for k in ("chunk_id", "doc_id", "version", "text")}
                              | {"model": "toy-embed-1", "embedding": embed(c["text"], "toy-embed-1")})
        for c in chunk_windows(doc_id, v, html):
            by_window.append({k: c[k] for k in ("chunk_id", "doc_id", "version", "text")}
                             | {"model": "toy-embed-1", "embedding": embed(c["text"], "toy-embed-1")})
    write_json("index_sections.json", by_section)
    write_json("index_windows.json", by_window)


# ---------------------------------------------------------------------------
# 3. A month of spans from a fictional AI assistant, for session 7.4
# ---------------------------------------------------------------------------

PROVIDER = "saaral"          # a fictional provider
SERVICE = "tamarind-assistant"
LITE, LITE_SNAP = "saaral-lite", "saaral-lite-2026-10-01"
PRO, PRO_SNAP = "saaral-pro", "saaral-pro-2026-09-15"
EMBED, EMBED_SNAP = "saaral-embed", "saaral-embed-2026-06-01"

PRICES = [
    # model, valid_from, valid_to (exclusive), input, cached input, output (USD per million tokens)
    (LITE_SNAP, "2026-10-01", "", 0.20, 0.02, 0.80),
    (PRO_SNAP, "2026-09-15", "2026-11-16", 1.00, 0.10, 4.00),
    (PRO_SNAP, "2026-11-16", "", 1.25, 0.125, 5.00),
    (EMBED_SNAP, "2026-06-01", "", 0.02, 0.02, 0.00),
]


def write_prices():
    with (HERE / "prices.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["model", "valid_from", "valid_to", "usd_per_m_input", "usd_per_m_cached_input", "usd_per_m_output"])
        for row in PRICES:
            w.writerow(row)


def write_spans():
    rng = random.Random(20261130)
    users = [hashlib.sha256(f"tamarind-user-{i}".encode()).hexdigest()[:16] for i in range(400)]
    lines = []

    def hexid(n):
        return "".join(rng.choice("0123456789abcdef") for _ in range(n))

    def iso(t):
        return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.") + f"{t.microsecond // 1000:03d}Z"

    def span(trace, parent, name, kind, start, ms, attrs, status="UNSET"):
        sid = hexid(16)
        end = start + timedelta(milliseconds=ms)
        lines.append({
            "trace_id": trace, "span_id": sid, "parent_span_id": parent, "name": name, "kind": kind,
            "start_time": iso(start), "end_time": iso(end), "status": status,
            "attributes": attrs,
        })
        return sid, end

    def provider_attr(day):
        # The first week's spans came from an older instrumentation that still
        # wrote the deprecated gen_ai.system instead of gen_ai.provider.name.
        return {"gen_ai.system": PROVIDER} if day < "2026-11-06" else {"gen_ai.provider.name": PROVIDER}

    def model_latency(model, day):
        if model == LITE:
            base = rng.lognormvariate(6.6, 0.35)          # about 0.75 s
            if day == "2026-11-17":
                base *= 3.2                                 # the bad Tuesday
            return int(base)
        if model == PRO:
            return int(rng.lognormvariate(7.6, 0.35))       # about 2 s
        return int(rng.lognormvariate(4.0, 0.3))            # embeddings, about 55 ms

    planted = {"n": 0}

    def error_for(model, day):
        # Two planted bad days, then a small random error rate everywhere.
        if (model, day) in (("saaral-lite", "2026-11-17"), ("saaral-pro", "2026-11-26")):
            planted["n"] += 1
            if planted["n"] % (4 if model == LITE else 2) == 0:
                return rng.choice(["timeout", "429", "500"])
            return None
        if rng.random() < 0.004:
            return rng.choice(["timeout", "429", "500"])
        return None

    start_day = datetime(2026, 11, 1, tzinfo=IST)
    per_day = {"help_answers": 8, "complaint_triage": 4, "statement_summary": 6}
    for d in range(30):
        day0 = start_day + timedelta(days=d)
        day = day0.strftime("%Y-%m-%d")
        weekend = day0.weekday() >= 5
        for feature, n in per_day.items():
            count = n - (n // 3 if weekend else 0)
            for _ in range(count):
                trace = hexid(32)
                t0 = day0 + timedelta(seconds=rng.randint(8 * 3600, 22 * 3600), milliseconds=rng.randint(0, 999))
                user = rng.choice(users[: 300 if feature == "help_answers" else 150])
                root_id = hexid(16)
                t = t0 + timedelta(milliseconds=rng.randint(2, 8))
                spans_before = len(lines)
                model = PRO if feature == "statement_summary" else LITE
                snap = PRO_SNAP if model == PRO else LITE_SNAP
                if feature == "help_answers":
                    ms = model_latency(EMBED, day)
                    q_tokens = rng.randint(9, 40)
                    _, t = span(trace, root_id, f"embeddings {EMBED}", "CLIENT", t, ms, {
                        "gen_ai.operation.name": "embeddings", **provider_attr(day),
                        "gen_ai.request.model": EMBED, "gen_ai.response.model": EMBED_SNAP,
                        "gen_ai.usage.input_tokens": q_tokens,
                    })
                    _, t = span(trace, root_id, "retrieval tamarind-policies", "INTERNAL", t, rng.randint(4, 30), {
                        "gen_ai.operation.name": "retrieval", "app.chunks_returned": 5,
                    })
                attempts = 0
                while True:
                    attempts += 1
                    err = error_for(model, day) if attempts < 3 else None
                    ms = model_latency(model, day)
                    attrs = {"gen_ai.operation.name": "chat", **provider_attr(day), "gen_ai.request.model": model}
                    if err:
                        ms = {"timeout": 10000, "429": rng.randint(40, 120), "500": rng.randint(200, 900)}[err]
                        attrs["error.type"] = err
                        _, t = span(trace, root_id, f"chat {model}", "CLIENT", t, ms, attrs, status="ERROR")
                        t += timedelta(milliseconds=rng.randint(200, 1200))
                        continue
                    if feature == "help_answers":
                        cached = 1200
                        inp = cached + rng.randint(600, 1400)
                        out = rng.randint(90, 320)
                    elif feature == "complaint_triage":
                        cached = 0
                        inp = rng.randint(250, 700)
                        out = rng.randint(5, 30)
                    else:
                        cached = 0
                        inp = rng.randint(2200, 4200)
                        out = rng.randint(200, 500)
                    attrs.update({
                        "gen_ai.response.model": snap,
                        "gen_ai.usage.input_tokens": inp,
                        "gen_ai.usage.output_tokens": out,
                        "gen_ai.response.finish_reasons": ["stop"],
                    })
                    if cached:
                        attrs["gen_ai.usage.cache_read.input_tokens"] = cached
                    _, t = span(trace, root_id, f"chat {model}", "CLIENT", t, ms, attrs)
                    break
                end = t + timedelta(milliseconds=rng.randint(2, 15))
                lines.insert(spans_before, {
                    "trace_id": trace, "span_id": root_id, "parent_span_id": None,
                    "name": f"POST /assist/{feature}", "kind": "SERVER",
                    "start_time": iso(t0), "end_time": iso(end), "status": "UNSET",
                    "attributes": {"service.name": SERVICE, "app.feature": feature, "app.user_hash": user},
                })
    with (HERE / "spans.jsonl").open("w", encoding="utf-8") as f:
        for s in lines:
            f.write(json.dumps(s, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    write_fetches()
    write_chunk_files()
    write_prices()
    write_spans()
    for p in sorted(HERE.rglob("*")):
        if p.is_file() and "__pycache__" not in p.parts:
            print(f"{p.relative_to(HERE)}  {p.stat().st_size:,} bytes")
