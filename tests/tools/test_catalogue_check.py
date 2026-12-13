"""The test catalogue's --check logic and page data (tools/catalogue.py), on tiny fakes."""

from __future__ import annotations

import json
import os
import re
from datetime import datetime
from pathlib import Path

import catalogue as tc
import pytest
import report_page

SPEC = """# Title

## 1. Purpose
### 4.1 Expense frequencies
### 7.1 Project
## 9. Acceptance tests (must pass)
#### 9.9 Too deep to count
"""
HEADINGS = {s.id for s in tc.spec_sections(SPEC)}
BACKSLASHED = "c:\\repo\\web\\src\\x.test.ts"
GOOD = {
    "description": "Adds up",
    "expected": "Two",
    "kind": "happy",
    "spec": ["4.1"],
    "oracle": "hand",
}


def _test(key: str) -> tc.CollectedTest:
    path = key.split("::")[0].split(" > ")[0]
    return tc.CollectedTest(key, tc.area_of(path), path, 1, key)


def test_the_spec_headings_are_the_sections() -> None:
    sections = tc.spec_sections(SPEC)
    assert [(s.id, s.title, s.level) for s in sections] == [
        ("1", "Purpose", 2),
        ("4.1", "Expense frequencies", 3),
        ("7.1", "Project", 3),
        ("9", "Acceptance tests (must pass)", 2),
    ]


def test_a_lettered_part_of_a_heading_is_a_section_but_other_numbers_are_not() -> None:
    assert tc.valid_section("7.1a", HEADINGS)
    assert tc.valid_section("9", HEADINGS)
    assert not tc.valid_section("7.2", HEADINGS)
    assert not tc.valid_section("7.1ab", HEADINGS)
    assert not tc.valid_section("9.9", HEADINGS)
    placed = tc.with_lettered(tc.spec_sections(SPEC), {"7.1a"})
    assert [s.id for s in placed] == ["1", "4.1", "7.1", "7.1a", "9"]


def test_areas_come_from_the_path() -> None:
    assert tc.area_of("tests/engine/test_units.py") == "engine"
    assert tc.area_of("tests/app/test_api.py") == "server"
    assert tc.area_of("tests/store/test_store.py") == "store"
    assert tc.area_of("web/src/logic.test.ts") == "screens"
    assert tc.area_of("web/run-log.test.ts") == "tools"
    assert tc.area_of("tests/tools/test_run_log.py") == "tools"
    assert tc.area_of("tests/engineering/test_x.py") == "other"


def test_check_names_missing_orphaned_and_invalid_entries() -> None:
    tests = {k: _test(k) for k in ("tests/engine/test_a.py::test_one", "web/src/x.test.ts > b")}
    entries = {
        "tests/engine/test_a.py::test_one": GOOD,
        "tests/engine/test_a.py::test_gone": GOOD,
        "web/src/y.test.ts > c": GOOD | {"kind": "sunny", "spec": ["7.2"], "colour": "red"},
    }
    report = tc.check(tests, entries, HEADINGS)
    assert report["Tests with no entry"] == ["web/src/x.test.ts > b"]
    assert report["Entries with no test"] == [
        "tests/engine/test_a.py::test_gone",
        "web/src/y.test.ts > c",
    ]
    assert report["Invalid entries"] == [
        "web/src/y.test.ts > c – unknown field 'colour'",
        "web/src/y.test.ts > c – kind 'sunny' is not one of happy, sad, edge, security",
        "web/src/y.test.ts > c – spec section '7.2' is not a heading of the requirements",
    ]
    # tests that could not be listed – the screens left out, a module that failed to import –
    # do not also count as entries with no test (the failure is reported instead)
    quiet = tc.check(tests, entries, HEADINGS, unlisted=["web"])
    assert quiet["Entries with no test"] == ["tests/engine/test_a.py::test_gone"]
    broken = tc.check(tests, entries, HEADINGS, unlisted=["tests/engine/test_a.py"])
    assert broken["Entries with no test"] == ["web/src/y.test.ts > c"]


def test_every_field_is_checked() -> None:
    assert tc.entry_problems(GOOD, HEADINGS) == []
    assert tc.entry_problems(GOOD | {"spec": [], "notes": "fine"}, HEADINGS) == []
    bad = {"description": " ", "kind": "sad", "oracle": "guess", "spec": "4.1", "notes": 3}
    assert tc.entry_problems(bad, HEADINGS) == [
        "no description",
        "no expected",
        "oracle 'guess' is not one of hand, spreadsheet, engine, rule",
        "spec is not a list of section numbers (use [] for none)",
        "notes is not text",
    ]


def test_catalogue_files_are_read_with_duplicates_refused(tmp_path: Path) -> None:
    (tmp_path / "a.json").write_text(json.dumps({"k1": GOOD, "k2": GOOD}), encoding="utf-8")
    (tmp_path / "b.json").write_text(json.dumps({"k2": GOOD, "k3": "text"}), encoding="utf-8")
    (tmp_path / "c.json").write_text('{"k4": {}, "k4": {}}', encoding="utf-8")
    (tmp_path / "d.json").write_text("[1]", encoding="utf-8")
    entries, problems = tc.load_entries(tmp_path)
    assert sorted(entries) == ["k1", "k2", "k3"]
    assert problems == [
        "k2 – described in both a.json and b.json",
        "c.json cannot be read: the key 'k4' appears twice",
        "d.json is not a JSON object of entries",
    ]
    assert tc.entry_problems(entries["k3"], HEADINGS) == ["the entry is not a JSON object"]


def test_vitest_list_gives_keys_relative_to_the_repository() -> None:
    root = Path("C:/repo")
    listing = (
        "a warning [1 of 2]\n"
        + json.dumps(
            [
                {"name": "a > b", "file": "C:/repo/web/src/x.test.ts", "location": {"line": 7}},
                # vitest's drive letter need not match the repository's spelling of it
                {
                    "name": "a > b",
                    "file": BACKSLASHED if os.name == "nt" else "C:/repo/web/src/x.test.ts",
                },
                {"name": "c", "file": "C:/repo/web/src/y.test.tsx"},
            ],
            indent=1,
        )
        + "\n[and noise after it]\n"
    )
    tests = tc.parse_vitest_list(listing, root)
    assert list(tests) == ["web/src/x.test.ts > a > b", "web/src/y.test.tsx > c"]
    first = tests["web/src/x.test.ts > a > b"]
    assert (first.area, first.file, first.line, first.cases) == ("screens", first.file, 7, 2)


def test_the_github_address_comes_from_the_remote() -> None:
    assert tc.github_url("https://github.com/o/r.git") == "https://github.com/o/r"
    assert tc.github_url("git@github.com:o/r.git") == "https://github.com/o/r"
    assert tc.github_url("https://example.com/o/r.git") == ""


def test_the_headline_counts_covered_sections_without_a_sad_path_test() -> None:
    tests = {k: _test(k) for k in ("t::a", "t::b", "t::c")}
    entries = {
        "t::a": GOOD,
        "t::b": GOOD | {"kind": "sad", "spec": ["4.1", "9"]},
        "t::c": GOOD | {"kind": "edge", "spec": ["1"]},
    }
    sections = tc.spec_sections(SPEC)
    grid = tc.coverage(tests, entries, sections)
    assert grid["4.1"] == {"happy": 1, "sad": 1, "edge": 0, "security": 0}
    assert tc.headline(tests, grid) == "3 tests, 3 spec sections covered, 1 without a sad-path test"


HOSTILE = "</script><script>alert(1)</script><!-- "


def test_the_page_inlines_its_data_so_nothing_in_it_can_close_the_script() -> None:
    key = f"web/src/x.test.ts > {HOSTILE}"
    tests = {key: _test(key)}
    tests[key].doc = HOSTILE
    entries = {key: GOOD | {"description": HOSTILE, "notes": HOSTILE}}
    git = {"commit": "abc", "branch": "main", "dirty": False, "repo": "https://github.com/o/r"}
    when = datetime(2026, 12, 13, 10, 0)
    data = tc.page_data(tests, entries, tc.spec_sections(SPEC), git, when)
    text = tc.render(data, "1 test, 0 spec sections covered", when)
    assert text.startswith("<!DOCTYPE html>")
    assert '<title>HOAForecaster test catalogue</title>\n<meta name="claude:search"' in text
    assert "13 December 2026" in text
    # the data holds no "<" at all, so one closing tag ends each script element
    inlined = re.search(r'<script type="application/json" id="data">(.*?)</script>', text, re.S)
    assert inlined is not None and "<" not in inlined.group(1)
    assert json.loads(inlined.group(1))["tests"][0]["doc"] == HOSTILE
    assert text.count("</script>") == text.count("<script") == 2
    assert "<!--" not in text
    assert "<" not in report_page.embed({"x": HOSTILE})


def test_collecting_never_reads_the_private_data_set(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    private = tmp_path / "private"
    private.mkdir()
    (private / "secret.txt").write_text("a real association's figures", encoding="utf-8")
    root = tmp_path / "repo"
    (root / "tests").mkdir(parents=True)
    (root / "pyproject.toml").write_text("[tool.pytest.ini_options]\n", encoding="utf-8")
    # a test module that opens the private file at import if it can see the private set
    (root / "tests" / "test_never_private_probe.py").write_text(
        "import os\nfrom pathlib import Path\n\n"
        "where = os.environ.get('HOA_PRIVATE_DIR')\n"
        "if where:\n"
        "    raise SystemExit('read ' + Path(where, 'secret.txt').read_text())\n\n\n"
        "def test_probe():\n    pass\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("HOA_PRIVATE_DIR", str(private))
    found = tc.collect_python(root)
    assert (found.errors, found.unlisted) == ([], [])
    assert list(found.tests) == ["tests/test_never_private_probe.py::test_probe"]
    assert os.environ["HOA_PRIVATE_DIR"] == str(private)  # put back afterwards


def _main_setup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, errors: list[str], unlisted: list[str]
) -> None:
    (tmp_path / "spec.md").write_text(SPEC, encoding="utf-8")
    folder = tmp_path / "catalogue"
    folder.mkdir()
    entries = {"tests/engine/test_a.py::test_one": GOOD, "tests/engine/test_b.py::test_two": GOOD}
    (folder / "engine.json").write_text(json.dumps(entries), encoding="utf-8")
    python = {"tests/engine/test_a.py::test_one": _test("tests/engine/test_a.py::test_one")}
    monkeypatch.setattr(tc, "SPEC", tmp_path / "spec.md")
    monkeypatch.setattr(tc, "CATALOGUE", folder)
    monkeypatch.setattr(tc, "collect_python", lambda root: tc.Collected(python, errors, unlisted))
    monkeypatch.setattr(tc, "collect_web", lambda root: tc.Collected({}))


def test_check_from_the_command_line_counts_a_collection_error_as_a_problem(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    error = "tests/engine/test_b.py: ImportError: cannot import name 'gone'"
    _main_setup(tmp_path, monkeypatch, [error], ["tests/engine/test_b.py"])
    assert tc.main(["--check"]) == 1
    out = capsys.readouterr().out
    assert f"Tests that cannot be collected (1):\n  {error}" in out
    assert "Entries with no test" not in out  # test_b's entry is not blamed for the failure
    assert out.rstrip().endswith("1 test, 2 entries – 1 problem")


def test_check_from_the_command_line_passes_a_complete_catalogue(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _main_setup(tmp_path, monkeypatch, [], [])
    assert tc.main(["--check"]) == 1  # test_b's entry has no test
    assert (
        "Entries with no test (1):\n  tests/engine/test_b.py::test_two" in capsys.readouterr().out
    )
    entries = {"tests/engine/test_a.py::test_one": GOOD}
    (tmp_path / "catalogue" / "engine.json").write_text(json.dumps(entries), encoding="utf-8")
    assert tc.main(["--check"]) == 0
    assert "1 test, 1 entry – the catalogue is complete" in capsys.readouterr().out
