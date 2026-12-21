"""A practice web API for the Python workbook (session P.7 and Python Lab 2).

Cells in the workbook can't reach the internet, so this module stands in for
two real APIs. Nothing here touches a network: every "request" is answered by
the Python code below, and it answers the same way every time, so a lesson's
checks can tell whether your code did the right thing.

MandiSession
    Answers like data.gov.in's resource endpoint for daily mandi prices
    (offset and limit, a `total` field, an `api-key` parameter). It serves the
    281 real rows of the mandi snapshot's Andhra Pradesh file for
    15 Dec 2026, every value as text, exactly as the file holds them.

IssuesSession
    Answers like GitHub's REST API for a repository's issues (page and
    per_page, a `link` header that points to the next page, x-ratelimit-*
    headers). It serves the synthetic issues in practice-issues.json.

Both copy the small part of the `requests` library the lessons use, so the
code you write here runs on your laptop with `requests.Session()` in place of
the practice session and `time.sleep` in place of `session.sleep`:

    session.get(url, params={...})  ->  Response
    Response.status_code, .headers, .url, .ok, .links, .json(), .text,
    .raise_for_status()

Each session fails on purpose in fixed places (see FAILURES below). The page
can't make you sit through real waits on every Run, so `session.sleep(s)`
records the wait in `session.waits` and returns at once.
"""

import csv
import json
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit

HERE = Path(__file__).resolve().parent
MANDI_FILE = HERE.parent / "mandi" / "raw" / "2026-12-15_andhra-pradesh.csv"
ISSUES_FILE = HERE / "practice-issues.json"

MANDI_URL = "https://api.data.gov.in/resource/35985678-0d79-46b4-9ed6-6f13308a1d24"
ISSUES_URL = "https://api.github.com/repos/workbook-practice/mandi-tracker/issues"

# A loop that never ends would freeze the page, so a session stops answering
# after this many requests and raises instead.
MAX_REQUESTS = 300

REASONS = {
    200: "OK",
    400: "Bad Request",
    403: "Forbidden",
    404: "Not Found",
    429: "Too Many Requests",
    500: "Internal Server Error",
    502: "Bad Gateway",
    503: "Service Unavailable",
}


class HTTPError(Exception):
    """Raised by Response.raise_for_status(), as requests.HTTPError is."""


class Headers(dict):
    """A dict whose keys ignore case, as HTTP header names do."""

    def __init__(self, items=None):
        super().__init__()
        for k, v in (items or {}).items():
            self[k] = v

    def __setitem__(self, key, value):
        super().__setitem__(key.lower(), str(value))

    def __getitem__(self, key):
        return super().__getitem__(key.lower())

    def __contains__(self, key):
        return super().__contains__(str(key).lower())

    def get(self, key, default=None):
        return super().get(str(key).lower(), default)


class Response:
    """The parts of requests.Response the workbook uses."""

    def __init__(self, status_code, body, url, headers=None):
        self.status_code = status_code
        self.reason = REASONS.get(status_code, "")
        self.url = url
        self.headers = Headers({"content-type": "application/json"})
        for k, v in (headers or {}).items():
            self.headers[k] = v
        self.text = json.dumps(body, ensure_ascii=False)

    def __repr__(self):
        return f"<Response [{self.status_code}]>"

    @property
    def ok(self):
        return self.status_code < 400

    def json(self):
        return json.loads(self.text)

    @property
    def links(self):
        """The `link` header parsed into {rel: {"url": ..., "rel": ...}}, as requests does."""
        out = {}
        for part in self.headers.get("link", "").split(","):
            part = part.strip()
            if not part.startswith("<"):
                continue
            url, _, rest = part[1:].partition(">")
            rel = None
            for p in rest.split(";"):
                k, _, v = p.strip().partition("=")
                if k == "rel":
                    rel = v.strip('"')
            if rel:
                out[rel] = {"url": url, "rel": rel}
        return out

    def raise_for_status(self):
        if 400 <= self.status_code < 500:
            raise HTTPError(f"{self.status_code} Client Error: {self.reason} for url: {self.url}")
        if self.status_code >= 500:
            raise HTTPError(f"{self.status_code} Server Error: {self.reason} for url: {self.url}")


class _Session:
    """What both practice sessions share: the request log and the fake clock."""

    def __init__(self):
        self.history = []  # one (what was asked for, status code) pair per request
        self.waits = []  # every wait passed to sleep(), in seconds
        self.clock = 0.0  # seconds this session has "waited" in total
        self._tries = {}

    def sleep(self, seconds):
        """Record a wait instead of waiting. On your laptop: time.sleep."""
        if not isinstance(seconds, (int, float)) or seconds < 0:
            raise ValueError(f"sleep() needs a number of seconds of 0 or more, not {seconds!r}")
        self.waits.append(seconds)
        self.clock += seconds

    def close(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def _split(self, url, params):
        if len(self.history) >= MAX_REQUESTS:
            raise RuntimeError(
                f"The practice API has answered {MAX_REQUESTS} requests from this session. "
                "Is your loop stuck? Check what changes between one request and the next."
            )
        parts = urlsplit(url)
        base = f"{parts.scheme}://{parts.netloc}{parts.path}"
        query = dict(parse_qsl(parts.query, keep_blank_values=True))
        for k, v in (params or {}).items():
            if v is not None:
                query[k] = str(v)
        full = base + ("?" + urlencode(query) if query else "")
        return base, query, full

    def _attempt(self, key):
        self._tries[key] = self._tries.get(key, 0) + 1
        return self._tries[key]


def _whole(value, name):
    try:
        n = int(value)
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be a whole number, not {value!r}") from None
    if n < 0:
        raise ValueError(f"{name} can't be negative")
    return n


_MANDI_ROWS = None


def _mandi_rows():
    global _MANDI_ROWS
    if _MANDI_ROWS is None:
        with MANDI_FILE.open(encoding="utf-8", newline="") as f:
            _MANDI_ROWS = list(csv.DictReader(f))
    return [dict(r) for r in _MANDI_ROWS]


class MandiSession(_Session):
    """Answers like data.gov.in's endpoint for the history of mandi prices.

    MandiSession()              a busy day: some requests fail the first time
    MandiSession(calm=True)     every request succeeds
    MandiSession(outage=True)   the request for offset 100 fails every time
    """

    URL = MANDI_URL
    MAX_LIMIT = 100

    # offset -> what the first, second… request for that offset gets back
    FAILURES = {
        100: [(429, {}), (429, {})],
        200: [(503, {"Retry-After": "3"})],
    }

    def __init__(self, calm=False, outage=False):
        super().__init__()
        self.records = _mandi_rows()
        if calm:
            self.failures = {}
        else:
            self.failures = {k: list(v) for k, v in self.FAILURES.items()}
        if outage:
            self.failures[100] = [(503, {})] * MAX_REQUESTS

    def get(self, url, params=None, headers=None, timeout=None):
        base, q, full = self._split(url, params)
        if base != self.URL:
            return self._log(None, Response(404, {"error": "Resource not found"}, full))
        if not q.get("api-key"):
            return self._log(None, Response(400, {"error": "Authorization field missing"}, full))
        if q.get("format", "json") != "json":
            return self._log(None, Response(400, {"error": "This practice API only answers in JSON: use format=json"}, full))
        try:
            offset = _whole(q.get("offset", 0), "offset")
            limit = _whole(q.get("limit", 10), "limit")
        except ValueError as e:
            return self._log(None, Response(400, {"error": str(e)}, full))

        rows = self.records
        for k, v in q.items():
            if k.startswith("filters[") and k.endswith("]"):
                field = k[len("filters[") : -1]
                if rows and field not in rows[0]:
                    return self._log(offset, Response(400, {"error": f"Unknown field in filters: {field}"}, full))
                rows = [r for r in rows if r[field] == v]

        plan = self.failures.get(offset, [])
        n = self._attempt(offset)
        if n <= len(plan):
            status, extra = plan[n - 1]
            message = "Too many requests: slow down and try again" if status == 429 else "Service unavailable: try again later"
            return self._log(offset, Response(status, {"error": message}, full, extra))

        limit = min(limit, self.MAX_LIMIT)
        page = rows[offset : offset + limit]
        body = {
            "title": "Variety-wise Daily Market Prices Data of Commodity (practice copy: Andhra Pradesh, 15 Dec 2026)",
            "total": len(rows),
            "count": len(page),
            "limit": limit,
            "offset": offset,
            "records": page,
        }
        return self._log(offset, Response(200, body, full))

    def _log(self, offset, resp):
        self.history.append((offset, resp.status_code))
        return resp


_ISSUES = None


def _issues():
    global _ISSUES
    if _ISSUES is None:
        _ISSUES = json.loads(ISSUES_FILE.read_text(encoding="utf-8"))
    return json.loads(json.dumps(_ISSUES))


class IssuesSession(_Session):
    """Answers like GitHub's REST API endpoint for a repository's issues.

    IssuesSession()             a busy day: pages 2 and 3 fail the first time
    IssuesSession(calm=True)    every request succeeds
    IssuesSession(outage=True)  page 2 fails every time
    """

    URL = ISSUES_URL
    MAX_PER_PAGE = 100
    RATE_LIMIT = 60
    RESET = 1798452000  # when the practice rate-limit window resets, in UTC epoch seconds

    # page -> what the first, second… request for that page gets back
    FAILURES = {
        2: [(429, {"retry-after": "20"})],
        3: [(503, {})],
    }

    def __init__(self, calm=False, outage=False):
        super().__init__()
        self.issues = _issues()
        if calm:
            self.failures = {}
        else:
            self.failures = {k: list(v) for k, v in self.FAILURES.items()}
        if outage:
            self.failures[2] = [(503, {})] * MAX_REQUESTS

    def get(self, url, params=None, headers=None, timeout=None):
        base, q, full = self._split(url, params)
        remaining = max(self.RATE_LIMIT - len(self.history) - 1, 0)
        limits = {
            "x-ratelimit-limit": self.RATE_LIMIT,
            "x-ratelimit-remaining": remaining,
            "x-ratelimit-used": self.RATE_LIMIT - remaining,
            "x-ratelimit-reset": self.RESET,
            "x-ratelimit-resource": "core",
        }
        if len(self.history) >= self.RATE_LIMIT:
            return self._log(None, Response(403, {"message": "API rate limit exceeded"}, full, limits))
        if base != self.URL:
            return self._log(None, Response(404, {"message": "Not Found"}, full, limits))
        try:
            page = _whole(q.get("page", 1), "page") or 1
            per_page = _whole(q.get("per_page", 30), "per_page") or 30
        except ValueError as e:
            return self._log(None, Response(400, {"message": str(e)}, full, limits))
        state = q.get("state", "open")
        if state not in ("open", "closed", "all"):
            return self._log(page, Response(400, {"message": f"state must be open, closed or all, not {state}"}, full, limits))

        plan = self.failures.get(page, [])
        n = self._attempt(page)
        if n <= len(plan):
            status, extra = plan[n - 1]
            message = "You have exceeded a secondary rate limit" if status == 429 else "Service unavailable"
            return self._log(page, Response(status, {"message": message}, full, {**limits, **extra}))

        per_page = min(per_page, self.MAX_PER_PAGE)
        items = [i for i in self.issues if state == "all" or i.get("state") == state]
        last = max(1, -(-len(items) // per_page))
        body = items[(page - 1) * per_page : page * per_page]

        def link(p):
            return base + "?" + urlencode({**{k: v for k, v in q.items() if k != "page"}, "page": p})

        rels = []
        if page < last:
            rels.append(f'<{link(page + 1)}>; rel="next"')
            rels.append(f'<{link(last)}>; rel="last"')
        if page > 1:
            rels.append(f'<{link(1)}>; rel="first"')
            rels.append(f'<{link(page - 1)}>; rel="prev"')
        extra = dict(limits)
        if rels:
            extra["link"] = ", ".join(rels)
        return self._log(page, Response(200, body, full, extra))

    def _log(self, page, resp):
        self.history.append((page, resp.status_code))
        return resp
