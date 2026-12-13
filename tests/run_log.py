"""The test-run log – one JSON file per pytest run in `.test-runs/`, read by `tools/run_report.py`.

Each run writes a new file of its own (several runs can happen at once), named
`<UTC timestamp>-py-<pid>-<random>.json`; the newest 1,000 are kept. A case marked
`private_data` reads the private data set, so its failure message may hold a real association's
figures and its parameter id a real scenario's name: only its key – the parameter replaced by
`private` or `private-<n>` – and its outcome are kept. With HOA_PRIVATE_DIR set the command line
is not kept either, and if the private marking cannot be worked out no message is kept at all.
Logging never fails a test run – its own errors are ignored.
"""

from __future__ import annotations

import json
import os
import secrets
import subprocess
import time
from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
RUNS = ".test-runs"
KEEP = 1000
FORMAT = 1
PRIVATE_MARK = "private_data"
MESSAGE_LIMIT = 300
COUNTS = ("passed", "failed", "skipped", "errors", "xfail", "xpassed")


def stamp(t: float) -> str:
    """A file-name timestamp, UTC, sortable – `20261213T101530123Z`."""
    d = datetime.fromtimestamp(t, UTC)
    return d.strftime("%Y%m%dT%H%M%S") + f"{d.microsecond // 1000:03d}Z"


def iso(t: float) -> str:
    return datetime.fromtimestamp(t, UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _git(root: Path, *args: str) -> str | None:
    try:
        out = subprocess.run(
            ["git", "--no-optional-locks", *args],  # never takes index.lock
            cwd=root,
            capture_output=True,
            text=True,
            timeout=10,
            check=True,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return out.stdout.strip()


def git_state(root: Path) -> dict[str, Any]:
    """The commit, branch and whether the working tree had uncommitted changes (None unknown)."""
    status = _git(root, "status", "--porcelain")
    return {
        "commit": _git(root, "rev-parse", "HEAD"),
        "branch": _git(root, "rev-parse", "--abbrev-ref", "HEAD"),
        "dirty": None if status is None else status != "",
    }


def first_line(text: str) -> str:
    for line in text.splitlines():
        if line.strip():
            return line.strip()[:MESSAGE_LIMIT]
    return ""


def _unsafe(directory: Path) -> bool:
    """A link or junction where the log folder should be is never written through."""
    return directory.is_symlink() or os.path.isjunction(directory)


def prune(directory: Path, keep: int = KEEP) -> None:
    """Keep the newest `keep` run files (their names start with the time)."""
    runs = sorted(p for p in directory.glob("*.json") if p.is_file() and not p.is_symlink())
    for old in runs[: max(0, len(runs) - keep)]:
        old.unlink(missing_ok=True)


def write_run(directory: Path, suite: str, record: dict[str, Any], now: float) -> Path | None:
    """Write one run as a new file – whole, under a temporary name made exclusively, then
    renamed to a name no other run has. Nothing is written through a link or a junction."""
    if _unsafe(directory):
        return None
    directory.mkdir(exist_ok=True)
    if _unsafe(directory) or not directory.is_dir():
        return None
    name = f"{stamp(now)}-{suite}-{os.getpid()}-{secrets.token_hex(4)}.json"
    tmp = directory / f".{name}.tmp"
    with open(tmp, "x", encoding="utf-8") as f:
        f.write(json.dumps(record, indent=1, ensure_ascii=False))
    os.replace(tmp, directory / name)
    prune(directory)
    return directory / name


def base_of(nodeid: str) -> str:
    """A node id without its parameters."""
    return nodeid.split("[", 1)[0]


def private_keys(items: Iterable[pytest.Item]) -> dict[str, str]:
    """Each private case's node id and the key logged for it – its parameter id, which may name
    a real scenario, becomes `private` or `private-<n>`, numbered over the whole collection."""
    keys: dict[str, str] = {}
    counts: dict[str, int] = {}
    for item in items:
        if item.get_closest_marker(PRIVATE_MARK) is None:
            continue
        base = base_of(item.nodeid)
        callspec = getattr(item, "callspec", None)
        if callspec is not None and callspec.id == "private":
            keys[item.nodeid] = f"{base}[private]"
        else:
            counts[base] = counts.get(base, 0) + 1
            keys[item.nodeid] = f"{base}[private-{counts[base]}]"
    return keys


def _message(report: pytest.TestReport | pytest.CollectReport) -> str:
    crash = getattr(report.longrepr, "reprcrash", None)
    message = getattr(crash, "message", None)
    return first_line(message if isinstance(message, str) else str(report.longrepr))


def outcome(reports: dict[str, pytest.TestReport]) -> str:
    """One test's outcome from its setup, call and teardown reports – failed if its call failed,
    an error if its setup or teardown failed, otherwise its call's (or a skipped setup's)."""
    setup, call, teardown = reports.get("setup"), reports.get("call"), reports.get("teardown")
    if call is not None and call.failed:
        return "failed"
    if (setup is not None and setup.failed) or (teardown is not None and teardown.failed):
        return "error"
    if setup is not None and setup.skipped:
        return "xfailed" if hasattr(setup, "wasxfail") else "skipped"
    if call is None:
        return "error"
    if call.passed:
        return "xpassed" if hasattr(call, "wasxfail") else "passed"
    return "xfailed" if hasattr(call, "wasxfail") else "skipped"


def counted(reports: dict[str, pytest.TestReport]) -> list[str]:
    """The counts one test adds to, as pytest's summary counts its reports – a call that fails
    and a teardown that fails are 1 failed and 1 error."""
    out = []
    for when in ("setup", "call", "teardown"):
        r = reports.get(when)
        if r is None:
            continue
        if r.failed:
            out.append("failed" if when == "call" else "errors")
        elif r.skipped:
            out.append("xfail" if hasattr(r, "wasxfail") else "skipped")
        elif when == "call":
            out.append("xpassed" if hasattr(r, "wasxfail") else "passed")
    return out


class RunLog:
    """The pytest plugin that writes the run log (registered by tests/conftest.py)."""

    def __init__(self, root: Path = ROOT) -> None:
        self.root = root
        self.started = time.time()
        self.reports: dict[str, dict[str, pytest.TestReport]] = {}
        self.order: list[str] = []
        self.marked: set[str] = set()
        self.private: dict[str, str] = {}
        self.marking_failed = False
        self.collect_errors: list[pytest.CollectReport] = []

    def pytest_sessionstart(self, session: pytest.Session) -> None:
        self.started = time.time()

    @pytest.hookimpl(tryfirst=True)  # before -k or -m deselect, so <n> means the same case
    def pytest_collection_modifyitems(self, items: list[pytest.Item]) -> None:
        try:
            self.private = private_keys(items)
        except Exception:
            self.marking_failed = True

    def pytest_collectreport(self, report: pytest.CollectReport) -> None:
        if report.failed:
            self.collect_errors.append(report)

    def pytest_runtest_logreport(self, report: pytest.TestReport) -> None:
        if report.nodeid not in self.reports:
            self.reports[report.nodeid] = {}
            self.order.append(report.nodeid)
        self.reports[report.nodeid][report.when] = report
        try:
            if PRIVATE_MARK in report.keywords:
                self.marked.add(report.nodeid)
        except Exception:
            self.marking_failed = True

    def pytest_sessionfinish(self, session: pytest.Session) -> None:
        if session.config.option.collectonly:
            return
        try:
            now = time.time()
            write_run(self.root / RUNS, "py", self.record(session, now), now)
        except Exception:
            pass

    def _entry(self, nodeid: str, private_set: bool) -> dict[str, Any]:
        reports = self.reports[nodeid]
        result = outcome(reports)
        # fails closed: a case marked private, or any case once the marking is in doubt
        quiet = nodeid in self.marked or (private_set and self.marking_failed)
        if nodeid in self.marked:
            key = self.private.get(nodeid) or base_of(nodeid)
        elif private_set and "[private" in nodeid:
            key, quiet = base_of(nodeid), True
        else:
            key = nodeid
        if quiet:
            return {"key": key, "outcome": result}
        entry: dict[str, Any] = {
            "key": key,
            "outcome": result,
            "duration": round(sum(r.duration for r in reports.values()), 4),
        }
        failed = next((r for r in reports.values() if r.failed), None)
        if failed is not None:
            entry["message"] = _message(failed)
        return entry

    def record(self, session: pytest.Session, now: float) -> dict[str, Any]:
        private_set = bool(os.environ.get("HOA_PRIVATE_DIR"))
        counts = dict.fromkeys(COUNTS, 0)
        tests: list[dict[str, Any]] = []
        for report in self.collect_errors:
            counts["errors"] += 1
            entry: dict[str, Any] = {"key": report.nodeid, "outcome": "error", "duration": 0}
            if not private_set:  # a failed collection may have read the private set
                entry["message"] = _message(report)
            tests.append(entry)
        for nodeid in self.order:
            for count in counted(self.reports[nodeid]):
                counts[count] += 1
            tests.append(self._entry(nodeid, private_set))
        record: dict[str, Any] = {
            "format": FORMAT,
            "suite": "python",
            "started": iso(self.started),
            "finished": iso(now),
            "duration": round(now - self.started, 3),
        }
        if not private_set:  # a node id or -k on the command line may name a real scenario
            record["args"] = [str(a) for a in session.config.invocation_params.args]
        return record | {
            **git_state(self.root),
            "private_set": private_set,
            "counts": counts,
            "tests": tests,
        }
