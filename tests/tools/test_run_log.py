"""The test-run log (tests/run_log.py) and its page's figures (tools/run_report.py), on fakes."""

from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pytest
import run_report

from tests import run_log


def _report(
    when: str,
    outcome: str,
    *,
    xfail: bool = False,
    message: str = "",
    nodeid: str = "",
    private: bool = False,
) -> Any:
    r = SimpleNamespace(
        nodeid=nodeid,
        when=when,
        passed=outcome == "passed",
        failed=outcome == "failed",
        skipped=outcome == "skipped",
        duration=0.25,
        keywords={run_log.PRIVATE_MARK: 1} if private else {},
        longrepr=SimpleNamespace(reprcrash=SimpleNamespace(message=message)) if message else None,
    )
    if xfail:
        r.wasxfail = "known"
    return r


def _phases(*outcomes: str, xfail: bool = False) -> dict[str, pytest.TestReport]:
    names = ("setup", "call", "teardown")
    return {
        w: cast(pytest.TestReport, _report(w, o, xfail=xfail))
        for w, o in zip(names[: len(outcomes)], outcomes, strict=True)
    }


@pytest.mark.parametrize(
    ("phases", "expected", "counts"),
    [
        (_phases("passed", "passed", "passed"), "passed", ["passed"]),
        (_phases("passed", "failed", "passed"), "failed", ["failed"]),
        (_phases("failed"), "error", ["errors"]),
        (_phases("skipped"), "skipped", ["skipped"]),
        (_phases("passed", "passed", "failed"), "error", ["passed", "errors"]),
        (_phases("passed", "failed", "failed"), "failed", ["failed", "errors"]),
        (_phases("passed", "skipped", "passed", xfail=True), "xfailed", ["xfail"]),
        (_phases("passed", "passed", "passed", xfail=True), "xpassed", ["xpassed"]),
    ],
)
def test_a_tests_outcome_is_counted_as_pytest_counts_it(
    phases: dict[str, pytest.TestReport], expected: str, counts: list[str]
) -> None:
    assert run_log.outcome(phases) == expected
    assert run_log.counted(phases) == counts


class _Item:
    def __init__(self, nodeid: str, original: str, param: str | None, private: bool) -> None:
        self.name = original + (f"[{param}]" if param else "")
        self.nodeid, self.originalname = nodeid + self.name, original
        self.callspec = SimpleNamespace(id=param) if param else None
        self.private = private

    def get_closest_marker(self, name: str) -> object | None:
        return object() if self.private and name == run_log.PRIVATE_MARK else None


ITEMS = [
    _Item("f.py::", "test_a", "demo-Dues only", False),
    _Item("f.py::", "test_a", "private-Real scenario", True),
    _Item("f.py::", "test_a", "private-Another", True),
    _Item("g.py::", "test_b", "private", True),
]


def test_a_private_cases_parameter_never_reaches_the_log() -> None:
    keys = run_log.private_keys(cast(list[pytest.Item], ITEMS))
    assert keys == {
        "f.py::test_a[private-Real scenario]": "f.py::test_a[private-1]",
        "f.py::test_a[private-Another]": "f.py::test_a[private-2]",
        "g.py::test_b[private]": "g.py::test_b[private]",
    }


def test_private_cases_are_numbered_before_any_is_deselected() -> None:
    # numbered over the whole collection, before -k or -m deselect, so <n> is the same case
    options = getattr(run_log.RunLog.pytest_collection_modifyitems, "pytest_impl", {})
    assert options.get("tryfirst") is True


def _session(args: tuple[str, ...] = ("tests/engine",), collect_only: bool = False) -> Any:
    return SimpleNamespace(
        config=SimpleNamespace(
            invocation_params=SimpleNamespace(args=args),
            option=SimpleNamespace(collectonly=collect_only),
        )
    )


MESSAGE = "AssertionError: assert 1 == 2\nmore"
PRIVATE_ID = "p.py::test_real[private-Real scenario]"


def _feed(log: run_log.RunLog, nodeid: str, outcome: str, private: bool = False) -> None:
    for when in ("setup", "call", "teardown"):
        o = outcome if when == "call" else "passed"
        report = _report(
            when, o, message=MESSAGE if o == "failed" else "", nodeid=nodeid, private=private
        )
        log.pytest_runtest_logreport(cast(pytest.TestReport, report))


def _fill(log: run_log.RunLog) -> None:
    _feed(log, "a.py::test_ok", "passed")
    _feed(log, "a.py::test_bad", "failed")
    _feed(log, PRIVATE_ID, "failed", private=True)


def _quiet_git(monkeypatch: pytest.MonkeyPatch) -> None:
    state = {"commit": "abc", "branch": "main", "dirty": False}
    monkeypatch.setattr(run_log, "git_state", lambda root: state)


def _only_run(folder: Path) -> dict[str, Any]:
    (file,) = folder.glob("*.json")
    run: dict[str, Any] = json.loads(file.read_text(encoding="utf-8"))
    return run


def test_a_run_is_written_to_a_new_file_of_its_own_with_private_failures_kept_quiet(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _quiet_git(monkeypatch)
    monkeypatch.setenv("HOA_PRIVATE_DIR", "somewhere")
    log = run_log.RunLog(tmp_path)
    log.pytest_sessionstart(cast(pytest.Session, _session()))
    log.pytest_collection_modifyitems(cast(list[pytest.Item], []))
    log.private = {PRIVATE_ID: "p.py::test_real[private-1]"}
    _fill(log)
    log.pytest_sessionfinish(cast(pytest.Session, _session()))
    run = _only_run(tmp_path / run_log.RUNS)
    assert (run["suite"], run["commit"], run["dirty"], run["private_set"]) == (
        "python",
        "abc",
        False,
        True,
    )
    assert "args" not in run  # a node id or -k on the command line may name a real scenario
    assert run["counts"] == {
        "passed": 1,
        "failed": 2,
        "skipped": 0,
        "errors": 0,
        "xfail": 0,
        "xpassed": 0,
    }
    assert run["tests"] == [
        {"key": "a.py::test_ok", "outcome": "passed", "duration": 0.75},
        {
            "key": "a.py::test_bad",
            "outcome": "failed",
            "duration": 0.75,
            "message": "AssertionError: assert 1 == 2",
        },
        {"key": "p.py::test_real[private-1]", "outcome": "failed"},
    ]


def test_without_the_private_set_the_command_line_is_kept(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _quiet_git(monkeypatch)
    monkeypatch.delenv("HOA_PRIVATE_DIR", raising=False)
    log = run_log.RunLog(tmp_path)
    _feed(log, "a.py::test_ok", "passed")
    log.pytest_sessionfinish(cast(pytest.Session, _session(("-k", "dues"))))
    run = _only_run(tmp_path / run_log.RUNS)
    assert (run["args"], run["private_set"]) == (["-k", "dues"], False)


def test_a_private_case_stays_quiet_when_the_marking_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _quiet_git(monkeypatch)
    monkeypatch.setenv("HOA_PRIVATE_DIR", "somewhere")

    class Broken:
        nodeid = PRIVATE_ID

        def get_closest_marker(self, name: str) -> object:
            raise RuntimeError("no markers today")

    log = run_log.RunLog(tmp_path)
    log.pytest_collection_modifyitems(cast(list[pytest.Item], [Broken()]))
    assert log.marking_failed
    _feed(log, "a.py::test_bad", "failed")
    _feed(log, PRIVATE_ID, "failed")  # its marker lost too
    log.pytest_sessionfinish(cast(pytest.Session, _session()))
    run = _only_run(tmp_path / run_log.RUNS)
    # fails closed – no message for any test, and the private parameter cut from the key
    assert run["tests"] == [
        {"key": "a.py::test_bad", "outcome": "failed"},
        {"key": "p.py::test_real", "outcome": "failed"},
    ]
    assert "Real scenario" not in json.dumps(run)


def test_a_case_marked_private_is_quiet_even_without_its_number(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _quiet_git(monkeypatch)
    monkeypatch.delenv("HOA_PRIVATE_DIR", raising=False)
    log = run_log.RunLog(tmp_path)
    _feed(log, PRIVATE_ID, "failed", private=True)  # its report carries the marker
    log.pytest_sessionfinish(cast(pytest.Session, _session()))
    assert _only_run(tmp_path / run_log.RUNS)["tests"] == [
        {"key": "p.py::test_real", "outcome": "failed"}
    ]


def test_runs_ending_in_the_same_millisecond_never_share_a_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(run_log, "stamp", lambda t: "20261213T000000000Z")
    for i in range(300):
        run_log.write_run(tmp_path, "py", {"n": i}, 0.0)
    files = list(tmp_path.glob("*.json"))
    assert len(files) == 300
    assert sorted(json.loads(f.read_text(encoding="utf-8"))["n"] for f in files) == list(range(300))
    assert not list(tmp_path.glob(".*.tmp"))


def test_only_the_newest_runs_are_kept(tmp_path: Path) -> None:
    for i in range(12):
        (tmp_path / f"2026120{i:02d}T000000000Z-py-1-aa.json").write_text("{}", encoding="utf-8")
    run_log.prune(tmp_path, keep=5)
    assert sorted(p.name for p in tmp_path.iterdir()) == [
        f"2026120{i:02d}T000000000Z-py-1-aa.json" for i in range(7, 12)
    ]


def test_a_link_where_the_log_folder_should_be_is_never_written_through(tmp_path: Path) -> None:
    target = tmp_path / "elsewhere"
    target.mkdir()
    link = tmp_path / "runs"
    try:
        if os.name == "nt":
            import _winapi

            _winapi.CreateJunction(str(target), str(link))
        else:
            link.symlink_to(target, target_is_directory=True)
    except OSError:
        pytest.skip("this machine cannot make a link here")
    assert run_log.write_run(link, "py", {}, 0.0) is None
    assert list(target.iterdir()) == []


def test_a_collect_only_run_writes_nothing_and_a_broken_log_is_ignored(tmp_path: Path) -> None:
    log = run_log.RunLog(tmp_path)
    log.pytest_sessionfinish(cast(pytest.Session, _session(collect_only=True)))
    assert not (tmp_path / run_log.RUNS).exists()
    blocked = tmp_path / "file"
    blocked.write_text("", encoding="utf-8")
    run_log.RunLog(blocked).pytest_sessionfinish(cast(pytest.Session, _session()))  # no raise


def _run(
    started: str, commit: str, dirty: bool, outcomes: dict[str, str], suite: str = "python"
) -> dict[str, Any]:
    return {
        "started": started,
        "suite": suite,
        "commit": commit,
        "dirty": dirty,
        "duration": 10.0,
        "file": f"{started}.json",
        "tests": [
            {"key": k, "outcome": o, "duration": 1.0 if k == "slow" else 0.1}
            for k, o in outcomes.items()
        ],
    }


def test_the_runs_page_finds_failure_rates_flaky_and_slow_tests() -> None:
    runs = [
        _run(
            "2026-12-01T00:00:00Z", "c1", False, {"a": "passed", "slow": "passed", "b": "skipped"}
        ),
        _run("2026-12-02T00:00:00Z", "c1", False, {"a": "failed", "slow": "passed", "b": "failed"}),
        _run("2026-12-03T00:00:00Z", "c2", True, {"a": "passed", "slow": "error", "b": "failed"}),
    ]
    found = run_report.analyse(runs)
    assert [(f["key"], f["failed"], f["runs"]) for f in found["failing"]] == [
        ("b", 2, 2),
        ("a", 1, 3),
        ("slow", 1, 3),
    ]
    # only a: passed and failed on the clean commit c1 (slow's error came with a dirty tree)
    assert found["flaky"] == [{"key": "a", "commit": "c1", "passed": 1, "failed": 1}]
    assert found["slowest"][0]["key"] == "slow"
    assert [p["started"] for p in found["timeline"]] == [r["started"] for r in runs]
    assert run_report.headline(runs, found) == "3 runs, 3 tests failed at least once, 1 flaky"


def test_the_runs_page_takes_no_boolean_or_endless_number_for_a_duration(
    tmp_path: Path,
) -> None:
    run = _run("2026-12-01T00:00:00Z", "c1", False, {"a": "passed", "b": "passed"})
    run["tests"][0]["duration"] = True
    run["duration"] = False
    found = run_report.analyse([run])
    assert [s["key"] for s in found["slowest"]] == ["b"]
    assert found["timeline"] == []
    (tmp_path / "20261201T000000000Z-py-1.json").write_text(
        '{"started": "2026-12-01", "duration": NaN, "tests": []}', encoding="utf-8"
    )
    (tmp_path / "20261202T000000000Z-py-1.json").write_text(
        '{"started": "2026-12-02", "duration": Infinity, "tests": []}', encoding="utf-8"
    )
    runs, skipped = run_report.load_runs(tmp_path)
    assert (runs, len(skipped)) == ([], 2)


def test_the_runs_page_reads_only_whole_run_files(tmp_path: Path) -> None:
    good = _run("2026-12-01T00:00:00Z", "c1", False, {"a": "passed"})
    (tmp_path / "20261201T000000000Z-py-1.json").write_text(json.dumps(good), encoding="utf-8")
    (tmp_path / ".20261202T000000000Z-py-2.json.tmp").write_text("{", encoding="utf-8")
    (tmp_path / "broken.json").write_text("{", encoding="utf-8")
    (tmp_path / "other.json").write_text("[]", encoding="utf-8")
    runs, skipped = run_report.load_runs(tmp_path)
    assert [r["file"] for r in runs] == ["20261201T000000000Z-py-1.json"]
    assert skipped == ["broken.json", "other.json"]
    text = run_report.render(runs, datetime(2026, 12, 13))
    assert text.startswith("<!DOCTYPE html>") and "1 run, 0 tests failed at least once" in text
    assert "fonts.googleapis.com" not in text  # local only – nothing fetched
