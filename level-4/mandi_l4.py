"""mandi_l4: the mandi pipeline as Levels 1 to 3 left it, for the Level 4 sessions.

Sessions 4.2 to 4.5 of the Data Engineering Workbook start from tables you
built in Level 1: bronze (files as they arrived), silver (typed, one row per
key) with its quarantine, and a gold table of each district's best-paying
markets. This module rebuilds them from the mandi snapshot in data/mandi/raw/
so a step can start from them, and it holds the finished versions of the
Level 4 pieces (checks with severities, metadata tables, a daily run that
records itself) that the later sessions carry over.

Read it if you're curious; every session shows the parts it teaches in the
page. Written for the workbook. Runs in the browser (Pyodide, DuckDB 1.5.1)
and on a laptop (Python 3.14, duckdb 2.0.1), from content/workbook/ or any
folder with the same data/ layout.

Times in the metadata tables are simulated (India time, IST), so every run
of a session prints the same thing.
"""

import os
from datetime import date, datetime, timedelta
from pathlib import Path

import duckdb

RAW = "data/mandi/raw"
PLANTED = "data/level-4/mandi-planted"
CONTRACT = "data/level-4/contracts/mandi_prices.yaml"
CACHE = Path(".wb-cache")
STATES = ["andhra-pradesh", "karnataka", "telangana"]
FIRST_DAY, LAST_DAY = date(2026, 11, 19), date(2026, 12, 18)
RAW_COLUMNS = ["Arrival_Date", "Commodity", "Commodity_Code", "District", "Grade", "Market",
               "Max_Price", "Min_Price", "Modal_Price", "State", "Variety"]
KEY = ["price_date", "state", "district", "market", "commodity", "variety", "grade"]
OWNER = "mandi-pipeline (you, on call this week)"


def connect():
    """An empty DuckDB database in memory, with the progress bar off."""
    con = duckdb.connect()
    con.execute("SET enable_progress_bar = false")
    return con


def _d(x):
    return x if isinstance(x, date) else date.fromisoformat(str(x))


def raw_file(run_date, state):
    return f"{RAW}/{_d(run_date).isoformat()}_{state}.csv"


# ---------------------------------------------------------------- bronze ----

BRONZE_DDL = """
CREATE TABLE IF NOT EXISTS bronze_mandi_prices (
    Arrival_Date VARCHAR, Commodity VARCHAR, Commodity_Code VARCHAR, District VARCHAR,
    Grade VARCHAR, Market VARCHAR, Max_Price VARCHAR, Min_Price VARCHAR,
    Modal_Price VARCHAR, State VARCHAR, Variety VARCHAR,
    source_file VARCHAR, run_date DATE, state_slug VARCHAR, ingested_at TIMESTAMP
)
"""

LANDED_DDL = """
CREATE TABLE IF NOT EXISTS landed_files (
    source_file VARCHAR, run_date DATE, state_slug VARCHAR, n_rows BIGINT,
    missing_columns VARCHAR[], new_columns VARCHAR[], ingested_at TIMESTAMP
)
"""


def _snapshot_parquet():
    """All 90 snapshot files as one Parquet file, built once per page and kept."""
    CACHE.mkdir(exist_ok=True)
    p = CACHE / "bronze.parquet"
    if not p.exists():
        con = connect()
        con.execute(f"""
            COPY (
                SELECT * EXCLUDE (filename),
                       regexp_extract(filename, '[^/]+$') AS source_file,
                       CAST(regexp_extract(filename, '(\\d{{4}}-\\d{{2}}-\\d{{2}})', 1) AS DATE) AS run_date,
                       regexp_extract(filename, '_([a-z-]+)\\.csv$', 1) AS state_slug
                FROM read_csv('{RAW}/*.csv', header = true, all_varchar = true, filename = true)
            ) TO '{p}' (FORMAT parquet)
        """)
        con.close()
    return str(p)


def bronze(con, through=LAST_DAY):
    """bronze_mandi_prices and landed_files, with every snapshot file up to `through`.

    ingested_at is simulated: each day's files land at 03:00 IST the next morning."""
    con.execute(BRONZE_DDL)
    con.execute(LANDED_DDL)
    p = _snapshot_parquet()
    con.execute(f"""
        INSERT INTO bronze_mandi_prices
        SELECT {', '.join(RAW_COLUMNS)}, source_file, run_date, state_slug,
               (run_date + INTERVAL 1 DAY + INTERVAL 3 HOUR)::TIMESTAMP
        FROM '{p}' WHERE run_date <= ?
    """, [_d(through)])
    con.execute("""
        INSERT INTO landed_files
        SELECT source_file, run_date, state_slug, count(*), []::VARCHAR[], []::VARCHAR[], min(ingested_at)
        FROM bronze_mandi_prices GROUP BY source_file, run_date, state_slug
    """)


def file_columns(con, path):
    """The column names in a CSV file's header, in order."""
    return [r[0] for r in con.execute(
        "DESCRIBE SELECT * FROM read_csv(?, header = true, all_varchar = true)", [str(path)]).fetchall()]


def land(con, path, run_date, state, ingested_at=None):
    """Load one state's file for one run date into bronze. It replaces that
    (run_date, state) slice whole, so landing a day again, or a corrected file
    for it, never doubles the rows.

    Columns the file lacks arrive as NULL; columns bronze doesn't know are left out
    (and recorded in landed_files)."""
    con.execute(BRONZE_DDL)
    con.execute(LANDED_DDL)
    name = os.path.basename(str(path))
    cols = file_columns(con, path)
    have = set(cols)
    select = ", ".join(c if c in have else f"NULL AS {c}" for c in RAW_COLUMNS)
    at = ingested_at or datetime.combine(_d(run_date) + timedelta(days=1), datetime.min.time()) + timedelta(hours=3)
    con.execute("BEGIN")
    try:
        con.execute("DELETE FROM bronze_mandi_prices WHERE run_date = ? AND state_slug = ?", [_d(run_date), state])
        con.execute("DELETE FROM landed_files WHERE run_date = ? AND state_slug = ?", [_d(run_date), state])
        con.execute(f"""
            INSERT INTO bronze_mandi_prices
            SELECT {select}, ?, ?, ?, ? FROM read_csv(?, header = true, all_varchar = true)
        """, [name, _d(run_date), state, at, str(path)])
        n = con.execute("SELECT count(*) FROM bronze_mandi_prices WHERE source_file = ?", [name]).fetchall()[0][0]
        con.execute("INSERT INTO landed_files VALUES (?, ?, ?, ?, ?, ?, ?)",
                    [name, _d(run_date), state, n, [c for c in RAW_COLUMNS if c not in have],
                     [c for c in cols if c not in RAW_COLUMNS], at])
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise
    return n


# ------------------------------------------------------- silver and gold ----

SILVER_SELECT = """
SELECT
    try_strptime(Arrival_Date, '%d/%m/%Y')::DATE AS price_date,
    trim(State)     AS state,
    trim(District)  AS district,
    trim(Market)    AS market,
    trim(Commodity) AS commodity,
    trim(Variety)   AS variety,
    trim(Grade)     AS grade,
    TRY_CAST(Min_Price   AS DOUBLE) AS min_price,
    TRY_CAST(Max_Price   AS DOUBLE) AS max_price,
    TRY_CAST(Modal_Price AS DOUBLE) AS modal_price,
    source_file,
    run_date,
    state_slug
FROM bronze_mandi_prices
"""


def silver(con, run_date=None):
    """silver_mandi_prices and quarantine_mandi_prices from bronze (Level 1's rules).

    A row goes to quarantine, with the first rule it fails, when its date or a
    price doesn't parse, a price isn't positive, the minimum is above the modal
    or the modal above the maximum, or its key appears more than once in a day
    with different prices (both copies: a person decides which is right).
    Copies with the same key and the same prices, such as a market name sent
    with and without a trailing space, count as one row.
    With run_date, only that day is rebuilt."""
    con.execute(f"CREATE TABLE IF NOT EXISTS silver_mandi_prices AS {SILVER_SELECT} LIMIT 0")
    con.execute(f"CREATE TABLE IF NOT EXISTS quarantine_mandi_prices AS SELECT *, ''::VARCHAR AS failed_rule FROM ({SILVER_SELECT}) LIMIT 0")
    where = "" if run_date is None else f"WHERE run_date = DATE '{_d(run_date).isoformat()}'"
    con.execute("BEGIN")
    try:
        if run_date is None:
            con.execute("DELETE FROM silver_mandi_prices")
            con.execute("DELETE FROM quarantine_mandi_prices")
        else:
            con.execute("DELETE FROM silver_mandi_prices WHERE run_date = ?", [_d(run_date)])
            con.execute("DELETE FROM quarantine_mandi_prices WHERE run_date = ?", [_d(run_date)])
        # three small steps, each its own table: type, collapse identical copies, judge
        con.execute(f"CREATE OR REPLACE TEMP TABLE _typed AS SELECT * FROM ({SILVER_SELECT}) {where}")
        con.execute("""
            CREATE OR REPLACE TEMP TABLE _dedup AS
            SELECT * FROM _typed
            QUALIFY row_number() OVER (
                PARTITION BY price_date, state, district, market, commodity, variety, grade,
                             min_price, max_price, modal_price ORDER BY source_file) = 1
        """)
        con.execute("""
            CREATE OR REPLACE TEMP TABLE _judged AS
            SELECT *,
                CASE
                    WHEN price_date IS NULL OR min_price IS NULL OR max_price IS NULL OR modal_price IS NULL
                        THEN 'unparseable'
                    WHEN min_price <= 0 OR max_price <= 0 OR modal_price <= 0 THEN 'price_not_positive'
                    WHEN min_price > modal_price OR modal_price > max_price THEN 'modal_outside_min_max'
                    WHEN count(*) OVER (PARTITION BY price_date, state, district, market, commodity, variety, grade) > 1
                        THEN 'duplicate_key'
                END AS failed_rule
            FROM _dedup
        """)
        con.execute("INSERT INTO silver_mandi_prices SELECT * EXCLUDE (failed_rule) FROM _judged WHERE failed_rule IS NULL")
        con.execute("INSERT INTO quarantine_mandi_prices SELECT * FROM _judged WHERE failed_rule IS NOT NULL")
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise


GOLD_SELECT = """
SELECT price_date, state, district, commodity,
       rank() OVER (PARTITION BY price_date, state, district, commodity ORDER BY modal_price DESC) AS price_rank,
       market, variety, grade, modal_price
FROM silver_mandi_prices
QUALIFY price_rank <= 5
"""


def gold(con, run_date=None):
    """gold_top_markets: each district's five best-paying markets per commodity and day
    (ties kept), from silver. With run_date, only that day is republished."""
    con.execute(f"CREATE TABLE IF NOT EXISTS gold_top_markets AS {GOLD_SELECT} LIMIT 0")
    if run_date is None:
        con.execute("DELETE FROM gold_top_markets")
        con.execute(f"INSERT INTO gold_top_markets {GOLD_SELECT}")
    else:
        con.execute("DELETE FROM gold_top_markets WHERE price_date = ?", [_d(run_date)])
        con.execute(f"INSERT INTO gold_top_markets SELECT * FROM ({GOLD_SELECT}) WHERE price_date = ?", [_d(run_date)])


def build(con, through=LAST_DAY):
    """Bronze, silver and gold for the snapshot, as Level 1 left them."""
    bronze(con, through)
    silver(con)
    gold(con)
    return con


# ---------------------------------------------------------------- checks ----
# Each check is a query with one row per (run_date, state): how many rows it
# looked at and how many failed. Status comes from the failing share:
# block above block_above, warn above warn_above, else pass (dbt's error_if
# and warn_if work the same way). None means "never at this level".

def _helpers(con, first=FIRST_DAY, last=LAST_DAY):
    """Small tables the checks read, so each check is a quick filter.
    price_history: each silver row from first to last with its own market's
    prices over the 30 days before it."""
    con.execute("""
        CREATE OR REPLACE TABLE daily_volume AS
        SELECT run_date, state_slug, count(*) AS n_rows FROM bronze_mandi_prices GROUP BY ALL
    """)
    con.execute("""
        CREATE OR REPLACE TABLE price_history AS
        SELECT a.run_date, a.state_slug, a.price_date, a.state, a.district, a.market,
               a.commodity, a.variety, a.grade, a.modal_price,
               median(h.modal_price) AS usual_price,
               count(h.modal_price) AS days_seen
        FROM silver_mandi_prices a
        LEFT JOIN silver_mandi_prices h
          ON  h.state = a.state AND h.district = a.district AND h.market = a.market
          AND h.commodity = a.commodity AND h.variety = a.variety AND h.grade = a.grade
          AND h.price_date < a.price_date AND h.price_date >= a.price_date - 30
        WHERE a.run_date BETWEEN ? AND ?
        GROUP BY ALL
    """, [_d(first), _d(last)])


check_tables = _helpers  # the public name the sessions use


CHECKS = [
    {"name": "contract_columns", "table": "bronze_mandi_prices", "block_above": 0, "warn_above": None,
     "sql": """SELECT run_date, state_slug, 1 AS checked, CASE WHEN len(missing_columns) > 0 THEN 1 ELSE 0 END AS failing
               FROM landed_files"""},
    {"name": "key_not_null", "table": "silver_mandi_prices", "block_above": 0, "warn_above": None,
     "sql": """SELECT run_date, state_slug, count(*) AS checked,
                      count(*) FILTER (WHERE price_date IS NULL OR state IS NULL OR district IS NULL OR market IS NULL
                                       OR commodity IS NULL OR variety IS NULL OR grade IS NULL) AS failing
               FROM silver_mandi_prices GROUP BY ALL"""},
    {"name": "key_unique", "table": "silver_mandi_prices", "block_above": 0, "warn_above": None,
     "sql": """SELECT run_date, state_slug, count(*) AS checked, count(*) FILTER (WHERE copies > 1) AS failing
               FROM (SELECT run_date, state_slug, count(*) OVER (PARTITION BY price_date, state, district, market,
                            commodity, variety, grade) AS copies FROM silver_mandi_prices)
               GROUP BY ALL"""},
    {"name": "quarantine_share", "table": "quarantine_mandi_prices", "block_above": 0.20, "warn_above": 0.05, "escalate": True,
     "sql": """SELECT b.run_date, b.state_slug, b.n AS checked, coalesce(q.n, 0) AS failing
               FROM (SELECT run_date, state_slug, count(*) AS n FROM bronze_mandi_prices GROUP BY ALL) b
               LEFT JOIN (SELECT run_date, state_slug, count(*) AS n FROM quarantine_mandi_prices GROUP BY ALL) q
                 USING (run_date, state_slug)"""},
    {"name": "volume_same_weekday", "table": "bronze_mandi_prices", "block_above": None, "warn_above": 0, "escalate": True,
     "sql": """SELECT a.run_date, a.state_slug, 1 AS checked,
                      CASE WHEN count(b.n_rows) >= 1 AND a.n_rows < 0.6 * median(b.n_rows) THEN 1 ELSE 0 END AS failing
               FROM daily_volume a
               LEFT JOIN daily_volume b
                 ON b.state_slug = a.state_slug AND b.run_date < a.run_date AND b.run_date >= a.run_date - 28
                AND dayofweek(b.run_date) = dayofweek(a.run_date)
               GROUP BY a.run_date, a.state_slug, a.n_rows"""},
    {"name": "price_spike", "table": "silver_mandi_prices", "block_above": None, "warn_above": 0,
     "sql": """SELECT run_date, state_slug, count(*) AS checked,
                      count(*) FILTER (WHERE days_seen >= 3 AND modal_price > 3 * usual_price) AS failing
               FROM price_history GROUP BY ALL"""},
    {"name": "distribution", "table": "silver_mandi_prices", "block_above": None, "warn_above": 0.20, "escalate": True,
     "sql": """SELECT run_date, state_slug, count(*) FILTER (WHERE days_seen >= 5) AS checked,
                      count(*) FILTER (WHERE days_seen >= 5
                                       AND (modal_price < 0.5 * usual_price OR modal_price > 2 * usual_price)) AS failing
               FROM price_history GROUP BY ALL"""},
]


def status(share, check):
    """block, warn or pass, from the failing share and the check's thresholds."""
    if check["block_above"] is not None and share > check["block_above"]:
        return "block"
    if check["warn_above"] is not None and share > check["warn_above"]:
        return "warn"
    return "pass"


def check_rows(con, checks=CHECKS, first=FIRST_DAY, last=LAST_DAY, state=None):
    """Every check's result for every (run_date, state) in a range, as
    (run_date, state_slug, check, severity_levels, failing, checked, share, status)."""
    _helpers(con, first, last)
    out = []
    for c in checks:
        rows = con.execute(f"""
            SELECT run_date, state_slug, failing, checked FROM ({c['sql']})
            WHERE run_date BETWEEN ? AND ? AND (? IS NULL OR state_slug = ?)
            ORDER BY run_date, state_slug
        """, [_d(first), _d(last), state, state]).fetchall()
        for d, s, failing, checked in rows:
            share = failing / checked if checked else 0.0
            out.append((d, s, c["name"], failing, checked, round(share, 4), status(share, c)))
    out.sort(key=lambda r: (r[0], r[1], [c["name"] for c in checks].index(r[2])))
    return out


# -------------------------------------------------- metadata and the run ----

META_DDL = [
    """CREATE TABLE IF NOT EXISTS job_runs (
        run_id VARCHAR, run_date DATE, state_slug VARCHAR, started_at TIMESTAMP, finished_at TIMESTAMP,
        status VARCHAR, rows_in BIGINT, rows_published BIGINT, note VARCHAR)""",
    """CREATE TABLE IF NOT EXISTS check_results (
        run_id VARCHAR, run_date DATE, state_slug VARCHAR, check_name VARCHAR, failing BIGINT,
        checked BIGINT, share DOUBLE, status VARCHAR, checked_at TIMESTAMP)""",
    """CREATE TABLE IF NOT EXISTS table_stats (
        run_id VARCHAR, table_name VARCHAR, run_date DATE, state_slug VARCHAR, n_rows BIGINT, measured_at TIMESTAMP)""",
    """CREATE TABLE IF NOT EXISTS alerts (
        sent_at TIMESTAMP, route VARCHAR, check_name VARCHAR, state_slug VARCHAR, run_date DATE, message VARCHAR)""",
]

LINEAGE = [
    ("landed_files", "data.gov.in mandi files"),
    ("bronze_mandi_prices", "data.gov.in mandi files"),
    ("silver_mandi_prices", "bronze_mandi_prices"),
    ("quarantine_mandi_prices", "bronze_mandi_prices"),
    ("map_market", "a person's review"),
    ("fact_daily_price", "silver_mandi_prices"),
    ("fact_daily_price", "map_market"),
    ("gold_top_markets", "silver_mandi_prices"),
    ("gold_price_spikes", "fact_daily_price"),
    ("farmer_group_message", "gold_top_markets"),
    ("weekly_price_report", "fact_daily_price"),
    ("weekly_price_report", "gold_price_spikes"),
]


def metadata(con):
    for ddl in META_DDL:
        con.execute(ddl)
    con.execute("CREATE TABLE IF NOT EXISTS lineage (model VARCHAR, reads_from VARCHAR)")
    if con.execute("SELECT count(*) FROM lineage").fetchall()[0][0] == 0:
        con.executemany("INSERT INTO lineage VALUES (?, ?)", LINEAGE)


class Pipeline:
    """The daily mandi run, as it stands at the end of Level 4.

    For one run date it lands each state's file, rebuilds that day's silver,
    runs the checks, publishes gold unless a check blocks (or publishing is
    paused), and records everything in job_runs, check_results, table_stats
    and alerts. Routing: a block pages the person on call at once; a warning
    goes to the 09:00 email; a warning about a whole file (a check marked
    escalate) that fires on three runs in a row pages as well."""

    START_HOUR = 3  # the run for a day starts at 03:00 IST the next morning

    def __init__(self, con, checks=CHECKS, files=None):
        self.con = con
        self.checks = checks
        self.files = dict(files or {})  # (run_date, state) -> path, to override the snapshot
        self.paused = set()
        metadata(con)

    def pause(self, step):
        self.paused.add(step)

    def unpause(self, step):
        self.paused.discard(step)

    def _path(self, d, state):
        return self.files.get((d.isoformat(), state), raw_file(d, state))

    def run_day(self, run_date, attempt=1, at=None):
        """Run one day. `at` is when the run starts (simulated); by default
        03:00 IST the morning after the run date."""
        con, d = self.con, _d(run_date)
        clock = at or datetime.combine(d + timedelta(days=1), datetime.min.time()) + timedelta(hours=self.START_HOUR)
        results = []
        for i, state in enumerate(STATES):
            run_id = f"{d.isoformat()}_{state}_{attempt}"
            start = clock + timedelta(minutes=i)
            path = self._path(d, state)
            if not Path(path).exists():
                con.execute("INSERT INTO job_runs VALUES (?, ?, ?, ?, ?, 'success', 0, 0, 'no file from the source yet')",
                            [run_id, d, state, start, start + timedelta(seconds=20)])
                results.append((state, "success", "no file"))
                continue
            n_in = land(con, path, d, state, start + timedelta(seconds=10))
            silver(con, d)
            rows = check_rows(con, self.checks, d, d, state)
            at = start + timedelta(seconds=40)
            blocked = []
            for (rd, s, name, failing, checked, share, st) in rows:
                con.execute("INSERT INTO check_results VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                            [run_id, rd, s, name, failing, checked, share, st, at])
                if st == "block":
                    blocked.append(name)
                    self._alert(at, "page", name, s, rd, f"{name} blocked {s} {rd}: {failing} of {checked} failing")
                elif st == "warn":
                    check = next(c for c in self.checks if c["name"] == name)
                    streak = self._streak(name, s, rd)
                    if check.get("escalate") and streak >= 3:
                        self._alert(at, "page", name, s, rd, f"{name} warned on {streak} runs in a row for {s}, latest {rd}")
                    else:
                        nine = datetime.combine(d + timedelta(days=1), datetime.min.time()) + timedelta(hours=9)
                        self._alert(nine, "email", name, s, rd, f"{name} warned for {s} {rd}: {failing} of {checked}")
            for t in ("bronze_mandi_prices", "silver_mandi_prices", "quarantine_mandi_prices"):
                n = con.execute(f"SELECT count(*) FROM {t} WHERE run_date = ? AND state_slug = ?", [d, state]).fetchall()[0][0]
                con.execute("INSERT INTO table_stats VALUES (?, ?, ?, ?, ?, ?)", [run_id, t, d, state, n, at])
            if blocked:
                status, published, note = "failed", 0, "blocked by " + ", ".join(blocked)
            elif "publish" in self.paused:
                status, published, note = "success", 0, "publish paused"
            else:
                gold(con, d)
                published = con.execute("SELECT count(*) FROM gold_top_markets WHERE price_date = ? AND state = (SELECT any_value(State) FROM bronze_mandi_prices WHERE source_file = ?)",
                                        [d, os.path.basename(path)]).fetchall()[0][0]
                status, note = "success", ""
            con.execute("INSERT INTO job_runs VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        [run_id, d, state, start, start + timedelta(seconds=55), status, n_in, published, note])
            results.append((state, status, note))
        return results

    def _streak(self, name, state, d):
        rows = self.con.execute("""
            SELECT run_date, max(CASE WHEN status <> 'pass' THEN 1 ELSE 0 END) FROM check_results
            WHERE check_name = ? AND state_slug = ? AND run_date <= ? GROUP BY run_date ORDER BY run_date DESC
        """, [name, state, d]).fetchall()
        n = 0
        for _, bad in rows:
            if not bad:
                break
            n += 1
        return n

    def _alert(self, at, route, name, state, d, message):
        self.con.execute("INSERT INTO alerts VALUES (?, ?, ?, ?, ?, ?)", [at, route, name, state, d, message])

    def backfill(self, first, last, attempt=1, at=None):
        """Run every date from first to last, oldest first. With `at`, the runs
        start then, five minutes apart (a backfill runs now, for past dates)."""
        d, out, n = _d(first), [], 0
        while d <= _d(last):
            start = None if at is None else at + timedelta(minutes=5 * n)
            out.append((d.isoformat(), self.run_day(d, attempt, start)))
            d += timedelta(days=1)
            n += 1
        return out


def history(con, first=FIRST_DAY, last=LAST_DAY, files=None, checks=CHECKS):
    """Bronze, silver, gold and the metadata tables as if the Pipeline had run
    every day from first to last. Quick: it loads the snapshot in one go and
    records the checks for every day at once, rather than day by day."""
    bronze(con, last)
    for (d, state), path in (files or {}).items():
        land(con, path, d, state)
    silver(con)
    gold(con)
    metadata(con)
    rows = check_rows(con, checks, first, last)
    for (d, s, name, failing, checked, share, st) in rows:
        at = datetime.combine(d + timedelta(days=1), datetime.min.time()) + timedelta(hours=3, minutes=STATES.index(s), seconds=40)
        con.execute("INSERT INTO check_results VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    [f"{d.isoformat()}_{s}_1", d, s, name, failing, checked, share, st, at])
    con.execute("""
        INSERT INTO job_runs
        SELECT run_date::VARCHAR || '_' || state_slug || '_1', run_date, state_slug,
               run_date + INTERVAL 1 DAY + INTERVAL 3 HOUR + to_minutes(list_position(['andhra-pradesh','karnataka','telangana'], state_slug) - 1),
               run_date + INTERVAL 1 DAY + INTERVAL 3 HOUR + to_minutes(list_position(['andhra-pradesh','karnataka','telangana'], state_slug) - 1) + INTERVAL 55 SECOND,
               'success', count(*), NULL, ''
        FROM bronze_mandi_prices WHERE run_date BETWEEN ? AND ? GROUP BY ALL
    """, [_d(first), _d(last)])
    return con
