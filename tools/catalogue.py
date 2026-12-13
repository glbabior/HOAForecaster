"""The test catalogue – every test, by area, with what it checks.

Collects every Python test through pytest's own collection and every screens test through
`vitest list`, merges the hand-written descriptions in tests/catalogue/*.json, and writes one
self-contained page, build/test-catalogue/index.html.

    uv run --offline --no-sync python tools/catalogue.py            # write the page
    uv run --offline --no-sync python tools/catalogue.py --check    # list what is missing

`--check` exits non-zero for a test with no entry, an entry with no test, and an entry whose
fields are invalid (an unknown kind or oracle, no description or expected result, a spec section
that is not a heading of HOAForecaster_REQUIREMENTS.md). Collection never runs a test, never
starts LibreOffice and never reads the private data set (HOA_PRIVATE_DIR is unset meanwhile).
"""

from __future__ import annotations

import argparse
import contextlib
import html
import inspect
import io
import json
import os
import re
import shutil
import subprocess
import sys
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    import pytest

from report_page import page

ROOT = Path(__file__).resolve().parents[1]
CATALOGUE = ROOT / "tests" / "catalogue"
SPEC = ROOT / "HOAForecaster_REQUIREMENTS.md"
OUT = ROOT / "build" / "test-catalogue" / "index.html"
SCRIPT = Path(__file__).with_suffix(".js")

KINDS = ("happy", "sad", "edge", "security")
ORACLES = ("hand", "spreadsheet", "engine", "rule")
FIELDS = {"description", "expected", "kind", "spec", "oracle", "notes"}
PRIVATE_MARK = "private_data"
# Windows looks for a program in the current folder first unless this is set
NO_CURRENT_DIRECTORY = "NoDefaultCurrentDirectoryInExePath"

# (id, title, where its tests live – the first that matches wins) in the order the page lists them
AREAS: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("engine", "Engine", ("tests/engine",)),
    ("workbook", "Workbook", ("tests/workbook",)),
    ("store", "Store", ("tests/store",)),
    ("server", "Server", ("tests/app",)),
    ("tools", "Tools", ("tests/tools", "web/run-log.test.ts")),
    ("screens", "Screens", ("web",)),
)

# parts of a section the spec names with a letter but gives no heading of their own
LETTERED = {
    "7.1a": "Import – CSV of the expense and Fully Funded Balance tables",
    "7.1b": "Import – a workbook in the reference layout",
}

SEARCH = (
    "A browsable catalogue of every automated test in HOAForecaster, a reserve-funding planner "
    "for homeowners associations. Each test is listed by area with what it checks, its expected "
    "result, its kind and the requirement sections it covers. A coverage grid shows which "
    "sections have happy-path, sad-path, edge-case and security tests, and where the gaps are."
)


@dataclass
class CollectedTest:
    key: str
    area: str
    file: str
    line: int
    name: str
    doc: str = ""
    cases: int = 1
    needs: dict[str, int] = field(default_factory=dict)


@dataclass
class Section:
    id: str
    title: str
    level: int


def _under(path: str, prefix: str) -> bool:
    prefix = prefix.rstrip("/")
    return path == prefix or path.startswith(prefix + "/")


def area_of(path: str) -> str:
    for area, _, prefixes in AREAS:
        if any(_under(path, p) for p in prefixes):
            return area
    return "other"


def file_of(key: str) -> str:
    """The file a catalogue key names – before `::` (pytest) or ` > ` (vitest)."""
    return key.split("::")[0].split(" > ")[0]


# ---------------------------------------------------------------- the spec

HEADING = re.compile(r"^(#{2,3})\s+(\d+(?:\.\d+)?)\.?\s+(.+?)\s*$")


def spec_sections(text: str) -> list[Section]:
    """The spec's numbered headings, in order – `## 6. Calculation engine` is section 6."""
    out = []
    for line in text.splitlines():
        m = HEADING.match(line)
        if m:
            title = re.sub(r"[*`]", "", m.group(3))
            out.append(Section(m.group(2), title, len(m.group(1))))
    return out


def valid_section(s: str, headings: set[str]) -> bool:
    """A heading's number, or a lettered part of one (7.1a)."""
    m = re.fullmatch(r"(\d+\.\d+)[a-z]", s)
    return s in headings or (m is not None and m.group(1) in headings)


def with_lettered(sections: list[Section], used: set[str]) -> list[Section]:
    """The headings, each lettered part an entry cites placed after its heading."""
    out = []
    for s in sections:
        out.append(s)
        for part in sorted(u for u in used if re.fullmatch(re.escape(s.id) + "[a-z]", u)):
            title = LETTERED.get(part, f"{s.title}, part {part[-1]}")
            out.append(Section(part, title, s.level + 1))
    return out


# ---------------------------------------------------------------- the entries


def _no_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    seen: dict[str, Any] = {}
    for k, v in pairs:
        if k in seen:
            raise ValueError(f"the key {k!r} appears twice")
        seen[k] = v
    return seen


def load_entries(folder: Path) -> tuple[dict[str, dict[str, Any]], list[str]]:
    """Every entry of every catalogue file, and the problems reading them."""
    entries: dict[str, dict[str, Any]] = {}
    where: dict[str, str] = {}
    problems = []
    for path in sorted(folder.glob("*.json")) if folder.is_dir() else []:
        try:
            data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_no_duplicates)
        except (OSError, ValueError) as e:
            problems.append(f"{path.name} cannot be read: {e}")
            continue
        if not isinstance(data, dict):
            problems.append(f"{path.name} is not a JSON object of entries")
            continue
        for key, entry in data.items():
            if key in entries:
                problems.append(f"{key} – described in both {where[key]} and {path.name}")
                continue
            entries[key] = entry if isinstance(entry, dict) else {"_not_an_object": entry}
            where[key] = path.name
    return entries, problems


def entry_problems(entry: dict[str, Any], headings: set[str]) -> list[str]:
    if "_not_an_object" in entry:
        return ["the entry is not a JSON object"]
    problems = [f"unknown field {k!r}" for k in sorted(set(entry) - FIELDS)]
    for name in ("description", "expected"):
        value = entry.get(name)
        if not isinstance(value, str) or not value.strip():
            problems.append(f"no {name}")
    if entry.get("kind") not in KINDS:
        problems.append(f"kind {entry.get('kind')!r} is not one of {', '.join(KINDS)}")
    if entry.get("oracle") not in ORACLES:
        problems.append(f"oracle {entry.get('oracle')!r} is not one of {', '.join(ORACLES)}")
    spec = entry.get("spec")
    if not isinstance(spec, list):
        problems.append("spec is not a list of section numbers (use [] for none)")
    else:
        for s in spec:
            if not isinstance(s, str) or not valid_section(s, headings):
                problems.append(f"spec section {s!r} is not a heading of the requirements")
    if "notes" in entry and not isinstance(entry["notes"], str):
        problems.append("notes is not text")
    return problems


def check(
    tests: dict[str, CollectedTest],
    entries: dict[str, dict[str, Any]],
    headings: set[str],
    *,
    unlisted: Iterable[str] = (),
) -> dict[str, list[str]]:
    """What --check reports, by heading – empty when the catalogue is complete and valid.
    `unlisted` – paths whose tests could not be listed (left out, or failed to collect): their
    entries are not reported as having no test, since the failure is reported instead."""
    gone = tuple(unlisted)
    missing = [k for k in tests if k not in entries]
    orphans = [
        k for k in entries if k not in tests and not any(_under(file_of(k), p) for p in gone)
    ]
    invalid = []
    for key, entry in entries.items():
        invalid += [f"{key} – {p}" for p in entry_problems(entry, headings)]
    return {
        "Tests with no entry": missing,
        "Entries with no test": orphans,
        "Invalid entries": invalid,
    }


# ---------------------------------------------------------------- collecting


def _base(item: pytest.Item) -> str:
    """A pytest node id without its parametrize suffix."""
    name = item.name
    original = str(getattr(item, "originalname", name))
    return item.nodeid[: len(item.nodeid) - len(name)] + original


def _needs(item: pytest.Item) -> set[str]:
    needs = set()
    for mark in item.iter_markers():
        if mark.name == PRIVATE_MARK:
            needs.add("private")
        elif mark.name in ("skip", "skipif"):
            reason = str(mark.kwargs.get("reason", ""))
            if "LibreOffice" in reason:
                needs.add("libreoffice")
            if "Excel" in reason:
                needs.add("excel")
    return needs


class _Collector:
    def __init__(self) -> None:
        self.tests: dict[str, CollectedTest] = {}
        self.errors: list[str] = []
        self.failed_paths: list[str] = []

    def pytest_collectreport(self, report: pytest.CollectReport) -> None:
        if report.failed:
            first = str(report.longrepr).strip().splitlines()
            self.errors.append(f"{report.nodeid}: {first[-1] if first else 'cannot be collected'}")
            self.failed_paths.append(report.nodeid.split("::")[0] or "tests")

    def pytest_collection_finish(self, session: pytest.Session) -> None:
        for item in session.items:
            key = _base(item)
            path = key.split("::")[0]
            test = self.tests.get(key)
            if test is None:
                doc = inspect.getdoc(getattr(item, "function", None)) or ""
                test = CollectedTest(
                    key,
                    area_of(path),
                    path,
                    (item.location[1] or 0) + 1,
                    key.split("::", 1)[1],
                    doc,
                )
                test.cases = 0
                self.tests[key] = test
            test.cases += 1
            for need in _needs(item):
                test.needs[need] = test.needs.get(need, 0) + 1


@contextlib.contextmanager
def _without_private_data() -> Iterator[None]:
    saved = os.environ.pop("HOA_PRIVATE_DIR", None)
    try:
        yield
    finally:
        if saved is not None:
            os.environ["HOA_PRIVATE_DIR"] = saved


@dataclass
class Collected:
    tests: dict[str, CollectedTest]
    errors: list[str] = field(default_factory=list)
    unlisted: list[str] = field(default_factory=list)  # paths whose tests could not be listed


def collect_python(root: Path) -> Collected:
    """Every pytest test, through pytest's own collection (no test runs, no private data)."""
    import pytest

    collector = _Collector()
    args = ["--collect-only", "-q", "-p", "no:cacheprovider", "--rootdir", str(root)]
    args += ["-c", str(root / "pyproject.toml"), str(root / "tests")]
    sink = io.StringIO()
    with _without_private_data(), contextlib.redirect_stdout(sink):
        code = pytest.main(args, plugins=[collector])
    unlisted = collector.failed_paths
    if code not in (0, 5) and not collector.errors:  # 5 – no tests collected
        collector.errors.append(f"pytest's collection stopped (exit code {int(code)})")
        unlisted = ["tests"]
    return Collected(collector.tests, collector.errors, unlisted)


def _drive_upper(path: Path) -> str:
    """vitest needs its working directory spelled with an upper-case drive letter on Windows."""
    text = str(path)
    return text[0].upper() + text[1:] if len(text) > 1 and text[1] == ":" else text


def _relative(path: str, root: Path) -> str:
    p, r = os.path.normcase(os.path.normpath(path)), os.path.normcase(str(root))
    if p.startswith(r + os.sep):
        return os.path.normpath(path)[len(r) + 1 :].replace(os.sep, "/")
    return path.replace("\\", "/")


def parse_vitest_list(text: str, root: Path) -> dict[str, CollectedTest]:
    """`vitest list --json` – each test's full name, file and line. The JSON is the array
    starting on the first line that starts with `[`; anything after it is ignored."""
    start = next((m.start() for m in re.finditer(r"^\[", text, re.MULTILINE)), -1)
    if start < 0:
        raise ValueError("vitest list gave no JSON")
    listed, _ = json.JSONDecoder().raw_decode(text, start)
    if not isinstance(listed, list):
        raise ValueError("vitest list gave no list of tests")
    tests: dict[str, CollectedTest] = {}
    for t in listed:
        path = _relative(str(t["file"]), root)
        key = f"{path} > {t['name']}"
        line = int((t.get("location") or {}).get("line") or 1)
        if key in tests:
            tests[key].cases += 1
        else:
            tests[key] = CollectedTest(key, area_of(path), path, line, str(t["name"]))
    return tests


def _search_env() -> dict[str, str]:
    """The environment for finding and running npx – on Windows never from the current folder."""
    env = dict(os.environ)
    if os.name == "nt":
        env[NO_CURRENT_DIRECTORY] = "1"
    return env


def collect_web(root: Path) -> Collected:
    """Every screens test, through `vitest list --json` on standard output (never a file
    argument – vitest takes a path after a bare --json as the file to write)."""
    env = _search_env()
    if os.name == "nt":  # shutil.which reads it from os.environ
        os.environ[NO_CURRENT_DIRECTORY] = "1"
    npx = shutil.which("npx", path=env.get("PATH"))
    failed = Collected({}, unlisted=["web"])
    if npx is None or not (root / "web" / "node_modules").is_dir():
        failed.errors.append(
            "the screens' tests cannot be listed – npx or web/node_modules is missing"
        )
        return failed
    try:
        out = subprocess.run(
            [npx, "--no-install", "vitest", "list", "--json"],
            cwd=_drive_upper(root / "web"),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=600,
            env=env,
        )
        if out.returncode != 0:
            raise ValueError(f"vitest list ended with code {out.returncode}: {out.stderr[-500:]}")
        return Collected(parse_vitest_list(out.stdout, _real_root(root)))
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as e:
        failed.errors.append(f"the screens' tests cannot be listed – {e}")
        return failed


def _real_root(root: Path) -> Path:
    return Path(os.path.normpath(str(root.resolve())))


# ---------------------------------------------------------------- git


def _git(root: Path, *args: str) -> str:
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
        return ""
    return out.stdout.strip()


GITHUB = re.compile(
    r"^(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)"
    r"([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?/?$"
)


def github_url(remote: str) -> str:
    m = GITHUB.match(remote.strip())
    return f"https://github.com/{m.group(1)}/{m.group(2)}" if m else ""


def git_info(root: Path) -> dict[str, Any]:
    return {
        "commit": _git(root, "rev-parse", "HEAD"),
        "branch": _git(root, "rev-parse", "--abbrev-ref", "HEAD"),
        "dirty": _git(root, "status", "--porcelain") != "",
        "repo": github_url(_git(root, "remote", "get-url", "origin")),
    }


# ---------------------------------------------------------------- the page


def coverage(
    tests: dict[str, CollectedTest], entries: dict[str, dict[str, Any]], sections: list[Section]
) -> dict[str, dict[str, int]]:
    """Described tests of each kind citing each section."""
    grid = {s.id: dict.fromkeys(KINDS, 0) for s in sections}
    for key in tests:
        entry = entries.get(key)
        if not entry or entry.get("kind") not in KINDS or not isinstance(entry.get("spec"), list):
            continue
        for s in set(entry["spec"]):
            if isinstance(s, str) and s in grid:
                grid[s][entry["kind"]] += 1
    return grid


def headline(tests: dict[str, CollectedTest], grid: dict[str, dict[str, int]]) -> str:
    covered = [s for s, kinds in grid.items() if sum(kinds.values())]
    no_sad = [s for s in covered if not grid[s]["sad"]]
    n = len(tests)
    return (
        f"{n:,} test{'s' if n != 1 else ''}, {len(covered)} spec section"
        f"{'s' if len(covered) != 1 else ''} covered, {len(no_sad)} without a sad-path test"
    )


def page_data(
    tests: dict[str, CollectedTest],
    entries: dict[str, dict[str, Any]],
    sections: list[Section],
    git: dict[str, Any],
    generated: datetime,
) -> dict[str, Any]:
    order = {a: i for i, (a, _, _) in enumerate(AREAS)}
    rows = sorted(tests.values(), key=lambda t: (order.get(t.area, 99), t.file, t.line, t.key))
    return {
        "generated": generated.isoformat(timespec="minutes"),
        "commit": git["commit"],
        "branch": git["branch"],
        "dirty": git["dirty"],
        "repo": git["repo"],
        "areas": [{"id": a, "title": t, "path": " and ".join(p)} for a, t, p in AREAS],
        "sections": [{"id": s.id, "title": s.title, "level": s.level} for s in sections],
        "tests": [
            {
                "key": t.key,
                "area": t.area,
                "file": t.file,
                "line": t.line,
                "name": t.name,
                "doc": t.doc,
                "cases": t.cases,
                "needs": t.needs,
                "entry": entries.get(t.key),
            }
            for t in rows
        ],
    }


def _when(d: datetime) -> str:
    return f"{d.day} {d.strftime('%B %Y')}"


def render(data: dict[str, Any], title: str, generated: datetime) -> str:
    commit = str(data["commit"] or "")
    short = html.escape(commit[:7] or "unknown")
    if data["repo"] and commit:
        where = f'<a href="{html.escape(data["repo"])}/commit/{html.escape(commit)}">{short}</a>'
    else:
        where = short
    branch = f" on {html.escape(data['branch'])}" if data["branch"] else ""
    dirty = (
        " The working tree had uncommitted changes, so a source link may point a few lines off."
        if data["dirty"]
        else ""
    )
    described = sum(1 for t in data["tests"] if t["entry"])
    body = (
        '<div class="wrap">\n<header>\n'
        f"<h1>{html.escape(title)}</h1>\n"
        f'<p class="lede">Generated {_when(generated)} from commit {where}{branch}. '
        f"{described:,} of {len(data['tests']):,} tests described.{dirty}</p>\n"
        "</header>\n"
        '<div class="layout">\n<nav class="side" id="nav" aria-label="Areas"></nav>\n'
        '<main id="main"><div class="filters" id="filters"></div><div id="view"></div></main>\n'
        "</div>\n</div>"
    )
    return page(
        title="HOAForecaster test catalogue",
        search=SEARCH,
        head="",
        body=body,
        data=data,
        script=SCRIPT.read_text(encoding="utf-8"),
        css=CSS,
    )


CSS = """
.grid { margin-top: 12px; }
.grid .gr {
  display: grid; grid-template-columns: minmax(0, 1fr) repeat(5, 76px); gap: 4px;
  align-items: center; border-bottom: 1px solid var(--rule); padding: 3px 0;
}
.grid .gh { font-weight: 600; font-size: 14px; color: var(--muted); text-align: center; }
.grid .gh:first-child { text-align: left; }
.grid .sec a { color: var(--ink); text-decoration: none; display: block; padding: 10px 4px; }
.grid .sec a:hover { color: var(--accent); }
.grid .l2 a { font-weight: 600; }
.grid .l3 a, .grid .l4 a { padding-left: 24px; }
.grid .num { color: var(--muted); font-variant-numeric: tabular-nums; margin-right: 8px; }
.cell {
  display: flex; align-items: center; justify-content: center; min-height: 44px;
  border-radius: 8px; text-decoration: none; font-variant-numeric: tabular-nums;
}
a.cell { background: var(--accent-soft); color: var(--accent); font-weight: 600; }
a.cell:hover { outline: 1px solid var(--accent); }
.cell.gap { border: 1px dashed var(--muted); color: var(--muted); font-size: 13px; }
.cell.zero { color: var(--muted); }
.cell .lbl { display: none; }
.grid .untested .sec a { color: var(--muted); }
@media (max-width: 600px) {
  .grid .gr { grid-template-columns: repeat(5, minmax(0, 1fr)); }
  .grid .gr .sec { grid-column: 1 / -1; }
  .grid .gr.head { display: none; }
  .cell { flex-direction: column; line-height: 1.15; padding: 4px 0; }
  .cell .lbl { display: block; font-size: 11px; font-weight: 400; }
}
.group h3 { margin-top: 28px; }
"""


def _count(n: int, one: str, many: str) -> str:
    return f"{n:,} {one if n == 1 else many}"


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0] if __doc__ else None)
    parser.add_argument("--check", action="store_true", help="report gaps and exit non-zero")
    parser.add_argument("--no-web", action="store_true", help="leave out the screens' tests")
    parser.add_argument("--out", type=Path, default=OUT, help="where to write the page")
    args = parser.parse_args(argv)

    sections = spec_sections(SPEC.read_text(encoding="utf-8"))
    headings = {s.id for s in sections}
    found = collect_python(ROOT)
    tests, errors, unlisted = found.tests, found.errors, found.unlisted
    if args.no_web:
        unlisted.append("web")
    else:
        web = collect_web(ROOT)
        tests |= web.tests
        errors += web.errors
        unlisted += web.unlisted
    entries, read_problems = load_entries(CATALOGUE)
    report = check(tests, entries, headings, unlisted=unlisted)
    report = {"Tests that cannot be collected": errors, "Catalogue files": read_problems} | report

    if args.check:
        total = 0
        for heading, items in report.items():
            if items:
                print(f"{heading} ({len(items)}):")
                for item in items:
                    print(f"  {item}")
                total += len(items)
        print(
            f"{_count(len(tests), 'test', 'tests')}, {_count(len(entries), 'entry', 'entries')} – "
            + (
                f"{total} problem{'s' if total != 1 else ''}"
                if total
                else "the catalogue is complete"
            )
        )
        return 1 if total else 0

    if errors or read_problems:
        for e in errors + read_problems:
            print(e, file=sys.stderr)
        if errors:
            return 1
    used = {
        s
        for e in entries.values()
        if isinstance(e.get("spec"), list)
        for s in e["spec"]
        if isinstance(s, str)
    }
    sections = with_lettered(sections, {s for s in used if valid_section(s, headings)})
    generated = datetime.now().astimezone()
    data = page_data(tests, entries, sections, git_info(ROOT), generated)
    title = headline(tests, coverage(tests, entries, sections))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(render(data, title, generated), encoding="utf-8", newline="\n")
    gaps = sum(len(v) for v in report.values())
    print(
        f"{title}. Written to {args.out}"
        + (f" – {gaps} catalogue problems (--check)" if gaps else "")
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
