"""The test-run log's page – every run in .test-runs/, newest first, for spotting patterns.

Reads the files tests/run_log.py (pytest) and web/run-log.ts (vitest) write, one per run, and
writes build/test-runs/index.html – local only, never published, since a run's arguments and
failure messages are not reviewed for it.

    uv run --offline --no-sync python tools/run_report.py

The page lists the runs (date, suite, commit, clean or not, the private set, counts, duration),
each opening to its failures; each test's failure rate over the runs; flaky tests – passed and
failed on the same commit with a clean working tree; the slowest tests; and each suite's total
duration over time.
"""

from __future__ import annotations

import argparse
import html
import io
import json
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from statistics import mean
from typing import Any

from report_page import page

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / ".test-runs"
OUT = ROOT / "build" / "test-runs" / "index.html"
SCRIPT = Path(__file__).with_suffix(".js")
FAILED = ("failed", "error")
LISTED_RUNS = 300
SLOWEST = 25

SEARCH = (
    "The local log of HOAForecaster's test runs – each run of the Python and screens suites "
    "with its commit, counts and failures, each test's failure rate, flaky tests, the slowest "
    "tests and the suites' duration over time."
)


def _no_constant(name: str) -> Any:
    raise ValueError(f"{name} is not a number a run file holds")


def _seconds(value: Any) -> bool:
    """A duration – a number, never a boolean."""
    return isinstance(value, int | float) and not isinstance(value, bool)


def load_runs(folder: Path) -> tuple[list[dict[str, Any]], list[str]]:
    """Every readable run, newest first, and the files that could not be read."""
    runs, skipped = [], []
    for path in sorted(folder.glob("*.json")) if folder.is_dir() else []:
        if path.name.startswith("."):
            continue
        try:
            run = json.loads(path.read_text(encoding="utf-8"), parse_constant=_no_constant)
        except (OSError, ValueError):
            skipped.append(path.name)
            continue
        if (
            not isinstance(run, dict)
            or not isinstance(run.get("tests"), list)
            or not isinstance(run.get("started"), str)
        ):
            skipped.append(path.name)
            continue
        run["file"] = path.name
        run["tests"] = [t for t in run["tests"] if isinstance(t, dict) and "key" in t]
        runs.append(run)
    runs.sort(key=lambda r: str(r["started"]), reverse=True)
    return runs, skipped


def analyse(runs: list[dict[str, Any]]) -> dict[str, Any]:
    """Failure rates, flaky tests, the slowest tests and duration over time."""
    seen: dict[str, dict[str, Any]] = {}
    by_commit: dict[tuple[str, str], dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for run in sorted(runs, key=lambda r: str(r["started"])):  # oldest first
        clean = run.get("dirty") is False and bool(run.get("commit"))
        for t in run["tests"]:
            key, outcome = str(t["key"]), str(t.get("outcome", ""))
            s = seen.setdefault(
                key, {"key": key, "suite": run.get("suite"), "runs": 0, "failed": 0, "times": []}
            )
            if outcome == "skipped":
                continue
            s["runs"] += 1
            if outcome in FAILED:
                s["failed"] += 1
                s["last_failed"] = run["started"]
                s["last_message"] = t.get("message")
            if _seconds(t.get("duration")) and outcome in ("passed", "failed"):
                s["times"].append(float(t["duration"]))
            if clean:
                by_commit[(key, str(run["commit"]))][outcome] += 1
    failing = [
        {
            "key": s["key"],
            "suite": s["suite"],
            "failed": s["failed"],
            "runs": s["runs"],
            "rate": round(s["failed"] / s["runs"], 4),
            "last_failed": s.get("last_failed"),
            "last_message": s.get("last_message"),
        }
        for s in seen.values()
        if s["failed"]
    ]
    failing.sort(key=lambda f: (-f["rate"], -f["failed"], f["key"]))
    flaky = [
        {
            "key": key,
            "commit": commit,
            "passed": outcomes.get("passed", 0),
            "failed": sum(outcomes.get(o, 0) for o in FAILED),
        }
        for (key, commit), outcomes in by_commit.items()
        if outcomes.get("passed") and any(outcomes.get(o) for o in FAILED)
    ]
    flaky.sort(key=lambda f: (f["key"], f["commit"]))
    slowest = [
        {
            "key": s["key"],
            "suite": s["suite"],
            "mean": round(mean(s["times"]), 4),
            "max": round(max(s["times"]), 4),
            "runs": len(s["times"]),
        }
        for s in seen.values()
        if s["times"]
    ]
    slowest.sort(key=lambda s: -s["mean"])
    timeline = [
        {
            "started": r["started"],
            "suite": r.get("suite"),
            "duration": r.get("duration"),
            "commit": r.get("commit"),
        }
        for r in sorted(runs, key=lambda r: str(r["started"]))
        if _seconds(r.get("duration"))
    ]
    return {
        "failing": failing,
        "flaky": flaky,
        "slowest": slowest[:SLOWEST],
        "timeline": timeline,
    }


def summary(run: dict[str, Any]) -> dict[str, Any]:
    """A run as the page lists it – its failures, not every test."""
    return {
        "file": run["file"],
        "started": run["started"],
        "suite": run.get("suite"),
        "commit": run.get("commit"),
        "branch": run.get("branch"),
        "dirty": run.get("dirty"),
        "private_set": run.get("private_set"),
        "duration": run.get("duration"),
        "args": run.get("args"),
        "counts": run.get("counts") or {},
        "failures": [
            {"key": t["key"], "outcome": t.get("outcome"), "message": t.get("message")}
            for t in run["tests"]
            if t.get("outcome") in FAILED
        ],
    }


def headline(runs: list[dict[str, Any]], analysis: dict[str, Any]) -> str:
    if not runs:
        return "No test runs logged yet"
    n, failing = len(runs), len(analysis["failing"])
    flaky = len({f["key"] for f in analysis["flaky"]})
    return (
        f"{n:,} run{'s' if n != 1 else ''}, {failing} test{'s' if failing != 1 else ''} "
        f"failed at least once, {flaky} flaky"
    )


def render(runs: list[dict[str, Any]], generated: datetime) -> str:
    analysis = analyse(runs)
    title = headline(runs, analysis)
    oldest = min((str(r["started"]) for r in runs), default="")
    since = f" The log starts {html.escape(oldest[:10])}." if oldest else ""
    shown = min(len(runs), LISTED_RUNS)
    body = (
        '<div class="wrap">\n<header>\n'
        f"<h1>{html.escape(title)}</h1>\n"
        f'<p class="lede">Made {generated.day} {generated.strftime("%B %Y, %H:%M")} from '
        f"the files in .test-runs – local only.{since}</p>\n</header>\n"
        '<main id="view"></main>\n</div>'
    )
    data = {
        "runs": [summary(r) for r in runs[:LISTED_RUNS]],
        "total_runs": len(runs),
        "shown_runs": shown,
        **analysis,
    }
    return page(
        title="HOAForecaster test runs",
        search=SEARCH,
        head="",
        body=body,
        data=data,
        script=SCRIPT.read_text(encoding="utf-8"),
        css=CSS,
        fonts=False,  # local only – no request leaves the computer
    )


CSS = """
.charts { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 24px; }
.chart svg { width: 100%; height: auto; display: block; }
.chart .axis { fill: var(--muted); font-size: 12px; font-family: var(--sans); }
.chart .grid-line { stroke: var(--rule); stroke-width: 1; }
.chart .mark { fill: var(--accent); }
.chart .hit { fill: transparent; }
.chart .hit:hover + .mark, .chart g:hover .mark { fill: var(--ink); }
.failures { margin: 0; padding-left: 20px; }
.failures li { margin: 6px 0; }
"""


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Write the test-run log's page.")
    parser.add_argument("--runs", type=Path, default=RUNS, help="the folder of run files")
    parser.add_argument("--out", type=Path, default=OUT, help="where to write the page")
    args = parser.parse_args(argv)
    runs, skipped = load_runs(args.runs)
    for name in skipped:
        print(f"skipped {name} – not a run file", file=sys.stderr)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    text = render(runs, datetime.now().astimezone())
    args.out.write_text(text, encoding="utf-8", newline="\n")
    print(f"{headline(runs, analyse(runs))}. Written to {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
