"""dagsim: a small DAG runner for session 4.1 of the Data Engineering Workbook.

It is a teaching model of what an orchestrator such as Airflow or Dagster does:
it orders tasks by their dependencies, runs the ones that don't depend on each
other side by side, retries a failed task after a delay, gives every run a
logical date, and runs a range of past dates (a backfill).

Nothing here sleeps and nothing reads the clock. Time is simulated: every try
of a task takes one minute, and a retry waits the delay you set. So the same
code prints the same log on every computer, which is what lets the workbook
check your work.

Written for the workbook (synthetic machinery; the data it runs on is the
mandi snapshot in data/mandi/raw/). Runs in the browser (Pyodide) and on a
laptop with Python 3.11 or later and duckdb.
"""

from datetime import date, datetime, timedelta
from graphlib import CycleError, TopologicalSorter

__all__ = ["DAG", "Context", "Run", "CycleError", "flaky", "schedule", "warehouse"]


class Context:
    """What a task receives: the run's logical date and the warehouse.

    ds                  the logical date as text, "YYYY-MM-DD" (Airflow's name for it)
    logical_date        the same, as a datetime.date
    data_interval_start the start of the data interval this run covers
    data_interval_end   its end (the next day, for a daily run)
    con                 the DuckDB connection the tasks share (the warehouse)
    try_number          1 on the first try, 2 on the first retry, and so on
    """

    def __init__(self, logical_date, con, try_number=1):
        self.logical_date = logical_date
        self.ds = logical_date.isoformat()
        self.data_interval_start = datetime.combine(logical_date, datetime.min.time())
        self.data_interval_end = self.data_interval_start + timedelta(days=1)
        self.con = con
        self.try_number = try_number


class Run:
    """The record of one DAG run: its status, each task's tries, and the log."""

    def __init__(self, dag_id, ds):
        self.dag_id = dag_id
        self.ds = ds
        self.status = "running"
        self.states = {}
        self.tries = {}
        self.log = []

    def __repr__(self):
        return f"Run({self.dag_id!r}, {self.ds!r}, status={self.status!r})"


class _Task:
    def __init__(self, task_id, fn, upstream, retries, retry_delay, kwargs):
        self.task_id = task_id
        self.fn = fn
        self.upstream = list(upstream)
        self.retries = retries
        self.retry_delay = retry_delay
        self.kwargs = kwargs


def _as_date(d):
    if isinstance(d, datetime):
        return d.date()
    if isinstance(d, date):
        return d
    return date.fromisoformat(str(d))


def _hm(minutes):
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


class DAG:
    """Tasks and the order between them.

    dag = DAG("mandi_daily", con)
    dag.task("extract", extract)
    dag.task("load", load, upstream=["extract"], retries=2, retry_delay=5)
    run = dag.run("2026-12-15")
    """

    def __init__(self, dag_id, con=None):
        self.dag_id = dag_id
        self.con = con
        self._tasks = {}

    # building the graph ---------------------------------------------------
    def task(self, task_id, fn, upstream=(), retries=0, retry_delay=5, **kwargs):
        """Add a task. upstream lists the task ids that must succeed first.

        retries: how many more tries after a failure. retry_delay: minutes to
        wait before each retry. Any other keyword is passed to fn, after ctx.
        """
        if task_id in self._tasks:
            raise ValueError(f"there is already a task called {task_id!r}")
        if isinstance(upstream, str):
            upstream = [upstream]
        self._tasks[task_id] = _Task(task_id, fn, upstream, retries, retry_delay, kwargs)
        return task_id

    def _graph(self):
        graph = {}
        for t in self._tasks.values():
            for u in t.upstream:
                if u not in self._tasks:
                    raise KeyError(f"task {t.task_id!r} waits for {u!r}, which isn't a task in this DAG")
            graph[t.task_id] = set(t.upstream)
        return graph

    def layers(self):
        """Groups of tasks that can run at the same time, in order."""
        ts = TopologicalSorter(self._graph())
        ts.prepare()  # raises CycleError if the graph has a loop
        out = []
        while ts.is_active():
            ready = sorted(ts.get_ready())
            out.append(ready)
            ts.done(*ready)
        return out

    def order(self):
        """One order that respects every dependency."""
        return [t for layer in self.layers() for t in layer]

    # running ----------------------------------------------------------------
    def run(self, logical_date, quiet=False):
        """Run every task once for one logical date. Returns a Run."""
        d = _as_date(logical_date)
        run = Run(self.dag_id, d.isoformat())
        start = datetime.combine(d + timedelta(days=1), datetime.min.time())
        clock = 0
        failed = set()

        def say(line):
            run.log.append(line)
            if not quiet:
                print(line)

        say(f"{self.dag_id}: logical date {run.ds}, run starts {start:%Y-%m-%d %H:%M} (simulated clock)")
        width = max([len(t) for t in self._tasks] + [4])
        for layer in self.layers():
            finish = clock
            lines = []  # (minute, n, text): tasks in a layer run side by side
            for task_id in layer:
                t = self._tasks[task_id]
                if any(u in failed for u in t.upstream):
                    run.states[task_id] = "upstream_failed"
                    run.tries[task_id] = 0
                    failed.add(task_id)
                    lines.append((clock, len(lines), f"  {_hm(clock)}  {task_id:<{width}}  skipped: an upstream task failed"))
                    continue
                at = clock
                for attempt in range(1, t.retries + 2):
                    ctx = Context(d, self.con, attempt)
                    try:
                        note = t.fn(ctx, **t.kwargs)
                    except Exception as e:  # a task failure, as an orchestrator sees it
                        msg = f"{type(e).__name__}: {e}"
                        if attempt <= t.retries:
                            lines.append((at, len(lines), f"  {_hm(at)}  {task_id:<{width}}  try {attempt}  failed   {msg}; retry in {t.retry_delay} min"))
                            at += 1 + t.retry_delay
                            continue
                        lines.append((at, len(lines), f"  {_hm(at)}  {task_id:<{width}}  try {attempt}  failed   {msg}"))
                        run.states[task_id] = "failed"
                        failed.add(task_id)
                        at += 1
                        break
                    lines.append((at, len(lines), f"  {_hm(at)}  {task_id:<{width}}  try {attempt}  success" + (f"  {note}" if note else "")))
                    run.states[task_id] = "success"
                    at += 1
                    break
                run.tries[task_id] = attempt
                finish = max(finish, at)
            for _, _, line in sorted(lines):
                say(line)
            clock = finish
        run.status = "failed" if failed else "success"
        say(f"run {run.status}")
        return run

    def backfill(self, start, end, quiet=True):
        """Run every logical date from start to end, both included, oldest first."""
        d, last = _as_date(start), _as_date(end)
        runs = []
        while d <= last:
            r = self.run(d, quiet=quiet)
            if quiet:
                print(f"{r.ds}  {r.status}")
            runs.append(r)
            d += timedelta(days=1)
        return runs


def flaky(fn, failures):
    """Wrap a task so that its first `failures` tries for each date raise
    TimeoutError, as a slow source would, and later tries work."""
    seen = {}

    def wrapped(ctx, **kwargs):
        seen[ctx.ds] = seen.get(ctx.ds, 0) + 1
        if seen[ctx.ds] <= failures:
            raise TimeoutError("the source didn't answer within 30 seconds")
        return fn(ctx, **kwargs)

    wrapped.__name__ = getattr(fn, "__name__", "task")
    return wrapped


def schedule(first_tick, last_tick):
    """Print the daily runs two timetables create between two midnights (UTC).

    interval: Airflow's CronDataIntervalTimetable. A run covers the day that has
              just ended; its logical date is the start of that day.
    trigger:  Airflow 3's default for a cron schedule (CronTriggerTimetable).
              A run is a point in time; its logical date is the moment it starts,
              and its data interval has no width.
    """
    a, b = _as_date(first_tick), _as_date(last_tick)
    rows = []
    print(f"{'timetable':<10} {'run starts':<17} {'logical date':<13} data interval")
    for kind in ("interval", "trigger"):
        d = a
        while d <= b:
            tick = datetime.combine(d, datetime.min.time())
            if kind == "interval":
                start, end = tick - timedelta(days=1), tick
            else:
                start = end = tick
            rows.append((kind, tick, start.date(), start, end))
            print(f"{kind:<10} {tick:%Y-%m-%d %H:%M}  {start.date().isoformat():<13} {start:%Y-%m-%d %H:%M} to {end:%Y-%m-%d %H:%M}")
            d += timedelta(days=1)
    return rows


def warehouse():
    """A fresh, empty DuckDB database in memory, with the tables 4.1's tasks use."""
    import duckdb

    con = duckdb.connect()
    con.execute(
        """
        CREATE TABLE bronze_mandi_prices (
            Arrival_Date VARCHAR, Commodity VARCHAR, Commodity_Code VARCHAR,
            District VARCHAR, Grade VARCHAR, Market VARCHAR, Max_Price VARCHAR,
            Min_Price VARCHAR, Modal_Price VARCHAR, State VARCHAR, Variety VARCHAR,
            run_date VARCHAR
        )
        """
    )
    con.execute("CREATE TABLE gold_rows_by_state (run_date VARCHAR, state VARCHAR, n_rows BIGINT)")
    return con
