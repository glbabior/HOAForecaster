"""Excel export and re-import (spec sections 7.6 and 9)."""

from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
import zipfile
from dataclasses import fields, replace
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from io import BytesIO
from pathlib import Path
from typing import Any

import extract_expected
import openpyxl
import pytest
import recalc
from openpyxl.comments import Comment
from openpyxl.formula.translate import Translator
from openpyxl.utils import get_column_letter as col_letter

from hoa_engine import (
    Adoption,
    Assessment,
    DuesMode,
    DuesPath,
    ExpenseLine,
    Facts,
    Frequency,
    Increase,
    Project,
    Rounding,
    Scenario,
    project_from_dict,
    project_to_dict,
    run,
    with_expenses,
)
from hoa_engine.validate import MAX_LIFE, MAX_LINE_DISTANCE, MAX_UNITS, validate_facts
from hoa_workbook import read as reader
from hoa_workbook.charts import shared_grid
from hoa_workbook.export import build_workbook, export_workbook
from hoa_workbook.layout import (
    ASSESS_FIRST_ROW,
    EXPENSE_COL,
    EXPENSE_YEAR_COL,
    EXPENSES,
    EXPENSES_HEADING,
    FACTS_HEADING,
    MET_WITH_NOTHING_TO_FUND,
    PLAN_FIRST_COL,
    PLAN_OPERATING_LABEL,
    PLAN_RESERVE_LABEL,
    PLAN_ROWS,
    PROJECT,
    PROJECT_EXPENSES_HEADING,
    PROJECT_FACTS_HEADING,
    PROJECT_FFB_HEADING,
    PROJECT_ROW,
    ROW,
    SOURCE_COL,
    VALUE_COL,
    quote,
    sheet_names,
)
from hoa_workbook.read import WorkbookFormatError, read_workbook
from tests.compare import mismatches

ROOT = Path(__file__).resolve().parents[2]
D = Decimal


def _load(path: Path) -> Project:
    return project_from_dict(json.loads(path.read_text(encoding="utf-8")))


DEMO = _load(ROOT / "demo" / "fixtures" / "project.json")
FACTS = DEMO.facts  # the demo's facts and expenses


def _short_project() -> Project:
    """Five years, no governance limits, no expenses, typed dues with cents, odd names."""
    f = replace(
        FACTS,
        end_year=FACTS.start_year + 4,
        expense_lines=(),
        max_dues_increase=None,
        max_assessment_share=None,
        ffb={y: v for y, v in FACTS.ffb.items() if y <= FACTS.start_year + 5},
    )
    years = range(f.start_year, f.end_year + 1)
    typed = Scenario(
        "Typed: dues / cents?",
        None,
        DuesPath(DuesMode.EXPLICIT, explicit={y: D("601.25") + i for i, y in enumerate(years)}),
        assessments=(Assessment(f.start_year + 1, D(1000), "=not a formula"),),
        description="+1 is text, not a formula",
    )
    grown = Scenario(
        "It's grown",
        None,
        DuesPath(DuesMode.RATE, first_value=D("700.40"), increases=(Increase(D("0.05")),)),
        rounding=Rounding.NONE,
    )
    return Project("=Short demo", f, (typed, grown), notes="@note stays text")


def _varied_project() -> Project:
    """The demo with facts and expenses changed every way they can be, and adopted plans
    whose frozen facts differ from them every way – one on a horizon of its own, so Compare has
    to line up different years, and one with a worked-out Fully Funded Balance."""
    f = FACTS
    insurance = next(line for line in f.expense_lines if line.id == "insurance")
    lines = tuple(
        replace(insurance, inflation=D("0.08"), amount=D(44000)) if line.id == "insurance" else line
        for line in f.expense_lines
        if line.id != "study-2029"
    )
    lines += (
        # already in 2030's dollars, so 2036's resurfacing is grown from 2030, not the base year
        ExpenseLine(
            2030,
            D(9000),
            "Pool resurfacing",
            nominal=True,
            frequency=Frequency.EVERY,
            interval=6,
            id="pool",
        ),
        ExpenseLine(
            2030, D(900), "Security patrol", frequency=Frequency.MONTHLY, end_year=2036, id="patrol"
        ),
    )
    grown = DuesPath(DuesMode.RATE, first_value=D(690), increases=(Increase(D("0.04")),))
    own = Scenario(
        "Own assumptions",
        replace(
            f,
            interest_rate=D("0.03"),
            cushion=D(90000),
            max_dues_increase=None,
            expense_lines=lines,
            ffb={**f.ffb, 2030: D(700000)},
            sources={**f.sources, "cushion": "Board policy, fictional", "ffb": "Fictional update"},
        ),
        grown,
    )
    later = Scenario(
        "Later and longer",
        replace(
            f,
            start_year=2028,
            end_year=2045,
            starting_balance=D(210000),
            ffb={**f.ffb, 2044: D(1190000), 2045: D(1240000), 2046: D(1290000)},
        ),
        grown,
        assessments=(Assessment(2045, D(800), "Late"),),
    )
    short = Scenario(
        "Short run",
        replace(
            f,
            end_year=f.start_year + 5,
            units=26,
            current_dues=D("580.50"),
            operating_inflation=D("0.035"),
            expense_inflation=D("0.04"),
            expense_base_year=2027,
            target=D("0.65"),
            max_assessment_share=D("0.1"),
        ),
        grown,
    )
    adopted = replace(
        own,
        name="Adopted plan",
        facts=replace(own.facts, starting_balance=D(160000), interest_rate=D("0.012")),
        adoption=Adoption(date(2026, 11, 3), "Fictional board vote", 2),
    )
    first = replace(later, name="Earlier plan", adoption=Adoption(date(2025, 6, 1), "", 1))
    # worked out from useful lives, with no typed figures at all – a line coming into service
    # within the horizon, nominal ones already ageing (one repeating from a year before the
    # start, in that year's dollars), and one retired after its last year
    worked = Scenario(
        "Worked out from lives",
        replace(
            f,
            ffb={},
            ffb_from_lines=True,
            expense_lines=(
                ExpenseLine(2036, D(30000), "Lift", useful_life=5, id="lift"),
                ExpenseLine(2033, D(8000), "Doors", nominal=True, useful_life=12, id="doors"),
                ExpenseLine(
                    2028,
                    D(2500),
                    "Sealing",
                    frequency=Frequency.EVERY,
                    interval=4,
                    end_year=2036,
                    id="sealing",
                ),
                ExpenseLine(
                    2024,
                    D(12000),
                    "Paving",
                    nominal=True,
                    frequency=Frequency.EVERY,
                    interval=5,
                    id="paving",
                ),
                ExpenseLine(None, D(50000), "Running costs", frequency=Frequency.YEARLY, id="run"),
            ),
        ),
        grown,
    )
    assert own.facts is not None
    plans = (
        *DEMO.scenarios[:2],
        replace(own, facts=None),  # on the project's facts, which are these
        replace(later, adoption=Adoption(date(2025, 9, 1), "", 3)),
        replace(short, adoption=Adoption(date(2026, 1, 5), "", 4)),
        adopted,
        first,
        replace(worked, adoption=Adoption(date(2026, 12, 1), "Worked out", 5)),
    )
    return replace(DEMO, facts=own.facts, scenarios=plans, expenses_edited=True)


def _as_read(project: Project) -> Project:
    """A project as its workbook reads back – no saved expense sets (spec 7.6)."""
    plain = tuple(
        s if s.adoption is None else replace(s, adoption=replace(s.adoption, expenses_from=None))
        for s in project.scenarios
    )
    return replace(
        project, scenarios=plain, expense_sets=(), expenses_from=None, expenses_edited=False
    )


def _projects() -> list[Any]:
    out = [
        pytest.param(DEMO, id="demo"),
        pytest.param(_short_project(), id="short"),
        pytest.param(_varied_project(), id="varied"),
        # the project's own Fully Funded Balance worked out, on the Expenses sheet
        pytest.param(
            replace(
                DEMO,
                facts=with_expenses(
                    FACTS,
                    next(e for e in DEMO.expense_sets if e.name == "Worked out from useful lives"),
                ),
            ),
            id="worked",
        ),
        pytest.param(_odd_targets(), id="half-tenth target"),
        pytest.param(_zero_ffb(), id="zero FFB"),
        pytest.param(_no_ffb(), id="no FFB"),
        pytest.param(_retired_at_start(), id="FFB at start only"),
    ]
    data_dir = os.environ.get("HOA_PRIVATE_DIR")
    if data_dir:
        private = _load(Path(data_dir) / "fixtures" / "project.json")
        out.append(pytest.param(private, id="private", marks=pytest.mark.private_data))
    else:
        skip = pytest.mark.skip(reason="HOA_PRIVATE_DIR not set")
        out.append(pytest.param(None, id="private", marks=[pytest.mark.private_data, skip]))
    return out


def _odd_targets() -> Project:
    """The demo with a target on a half-tenth of a percent – the legends' rounding."""
    return replace(DEMO, facts=replace(FACTS, target=D("0.6255")), scenarios=DEMO.scenarios[:3])


def _zero_ffb() -> Project:
    """The demo with no Fully Funded Balance in 2028, 2030 and 2043 – 2027, 2029 and 2042 have
    no percent funded, a dash, and meet a target of nothing with any balance not below zero, but
    none of them is the first year the target is met."""
    ffb = dict(FACTS.ffb) | {2028: D(0), 2030: D(0), 2043: D(0)}
    # and the adopted plan, whose sheet reads its own frozen Fully Funded Balance – 2030 at 0
    adopted = next(s for s in DEMO.scenarios if s.adoption is not None)
    assert adopted.facts is not None
    frozen = replace(adopted.facts, ffb=dict(adopted.facts.ffb) | {2030: D(0)})
    plans = (*DEMO.scenarios[:3], replace(adopted, facts=frozen))
    return replace(DEMO, facts=replace(FACTS, ffb=ffb), scenarios=plans)


def _no_ffb() -> Project:
    """The demo with no Fully Funded Balance in any year – nothing to fund at all, so every year
    whose balance is not negative meets its target with nothing to fund."""
    ffb = {y: D(0) for y in FACTS.ffb}
    return replace(DEMO, facts=replace(FACTS, ffb=ffb), scenarios=DEMO.scenarios[:3])


def _retired_at_start() -> Project:
    """The demo with a Fully Funded Balance at the start of its first year only – what was in
    service retires during it, so every year not below zero meets a target of nothing with
    nothing left to fund (Gregory, December 17, 2026)."""
    ffb = {y: D(0) for y in FACTS.ffb} | {FACTS.start_year: FACTS.ffb[FACTS.start_year]}
    # and the adopted plan with no Fully Funded Balance of its own in any year – its sheet must
    # read its own start year's cell, not the project's, so its years have nothing to fund
    adopted = next(s for s in DEMO.scenarios if s.adoption is not None)
    assert adopted.facts is not None
    frozen = replace(adopted.facts, ffb={y: D(0) for y in adopted.facts.ffb})
    plans = (*DEMO.scenarios[:3], replace(adopted, facts=frozen))
    return replace(DEMO, facts=replace(FACTS, ffb=ffb), scenarios=plans)


def _libreoffice() -> bool:
    try:
        recalc.find_soffice()
    except SystemExit:
        return False
    return True


# ---------------------------------------------------------------- section 9


@pytest.mark.skipif(not _libreoffice(), reason="LibreOffice not installed")
def test_a_year_with_no_fully_funded_balance_shows_a_dash_and_meets_its_target(
    tmp_path: Path,
) -> None:
    project = _zero_ffb()
    workbook = tmp_path / "export.xlsx"
    export_workbook(project, workbook)
    recalc.recalc(workbook)
    wb = openpyxl.load_workbook(workbook, data_only=True)
    ws = wb["Dues only"]
    pf, met = ROW["pf"], ROW["met"]
    col = PLAN_FIRST_COL + 2  # 2029, whose next Fully Funded Balance is 0
    assert ws.cell(4, col).value == 2029
    # Gregory, December 17, 2026 – the "yes" says why, since the first year met comes later
    assert (ws.cell(pf, col).value, ws.cell(met, col).value) == ("–", "yes – nothing to fund yet")
    # 2030 has something to fund, and Dues only falls short of it – a plain no
    assert (ws.cell(pf, col + 1).value != "–", ws.cell(met, col + 1).value) == (True, "no")
    compare = wb["Compare"]
    end_pf = next(r for r in compare.iter_rows() if r[0].value == "Percent funded end of 2042")
    assert [c.value for c in end_pf[1:4]] == ["–", "–", "–"]  # the adopted plan's 2043 is not 0
    assert ws.cell(met, PLAN_FIRST_COL).value == "yes – nothing to fund yet"  # 2027
    last = PLAN_FIRST_COL + 15  # 2042, whose next Fully Funded Balance, 2043's, is 0
    assert (ws.cell(4, last).value, ws.cell(met, last).value) == (
        2042,
        "yes – nothing left to fund",
    )
    first = next(
        r for r in compare.iter_rows() if r[0].value == "First year percent-funded target is met"
    )
    # as Excel and LibreOffice work it out – 2027 met a target of nothing, so never counts
    assert [c.value for c in first[1:5]] == ["not by 2042", 2030, "not by 2042", 2030]


def test_every_yes_of_the_target_row_is_shaded_green() -> None:
    # a year met with nothing to fund is green like any other, as on the screens (Gregory,
    # December 17, 2026); the other flags still match their word exactly
    ws = openpyxl.load_workbook(BytesIO(export_workbook(_zero_ffb())))["Dues only"]
    first, last = col_letter(PLAN_FIRST_COL), col_letter(PLAN_FIRST_COL + 15)
    rules = {str(cf.sqref): [r.formula for r in cf.rules] for cf in ws.conditional_formatting}
    assert rules[f"{first}{ROW['met']}:{last}{ROW['met']}"] == [
        [f'LEFT({first}{ROW["met"]},3)="yes"']
    ]
    assert rules[f"{first}{ROW['vote']}:{last}{ROW['vote']}"] == [['"yes"']]
    # wider than a year column, the reasons wrap onto a second line Excel would not make
    assert ws.row_dimensions[ROW["met"]].height == 30
    assert ws.cell(ROW["met"], PLAN_FIRST_COL).alignment.wrap_text


def test_the_flag_colours_are_ones_excel_draws() -> None:
    # Excel draws a conditional format's solid fill from its background colour only, where
    # LibreOffice also takes the foreground one – each must carry the colour in both
    ws = openpyxl.load_workbook(BytesIO(export_workbook(DEMO)))["Dues only"]
    first = col_letter(PLAN_FIRST_COL)
    last = col_letter(PLAN_FIRST_COL + FACTS.end_year - FACTS.start_year)
    fills = {
        str(cf.sqref): [(r.dxf.fill.fgColor.rgb, r.dxf.fill.bgColor.rgb) for r in cf.rules]
        for cf in ws.conditional_formatting
    }
    for key, colour in (
        ("low", "F4CCCC"),
        ("met", "D9EAD3"),
        ("vote", "FCE5CD"),
        ("short", "F4CCCC"),
    ):
        row = ROW[key]
        assert fills[f"{first}{row}:{last}{row}"] == [(f"00{colour}", f"00{colour}")], key


@pytest.mark.skipif(not _libreoffice(), reason="LibreOffice not installed")
@pytest.mark.parametrize("target", ["0.07", "0.55"])
def test_a_balance_exactly_at_the_target_balance_meets_it_in_the_sheet(
    target: str, tmp_path: Path
) -> None:
    # in binary doubles 0.07 × 100,000 is 7,000.000000000001 – the sheet must still say yes,
    # as the engine does (math audit, December 12, 2026)
    years = range(FACTS.start_year, FACTS.start_year + 5)
    facts = replace(
        _short_project().facts,
        target=D(target),
        starting_balance=D(target) * 100000,
        interest_rate=D(0),
        ffb={y: D(100000) for y in range(FACTS.start_year, FACTS.start_year + 6)},
    )
    flat = Scenario("Flat", None, DuesPath(DuesMode.EXPLICIT, explicit={y: D(0) for y in years}))
    project = Project("Exact", facts, (flat,))
    assert all(y.target_met for y in run(project.runnable(flat)).years)
    workbook = tmp_path / "export.xlsx"
    export_workbook(project, workbook)
    recalc.recalc(workbook)
    ws = openpyxl.load_workbook(workbook, data_only=True)["Flat"]
    met = [ws.cell(ROW["met"], PLAN_FIRST_COL + i).value for i in range(5)]
    assert met == ["yes"] * 5


@pytest.mark.skipif(not _libreoffice(), reason="LibreOffice not installed")
@pytest.mark.parametrize("project", _projects())
def test_exported_workbook_recalculates_to_the_engines_figures(
    project: Project, tmp_path: Path
) -> None:
    workbook = tmp_path / "export.xlsx"
    export_workbook(project, workbook)
    recalc.recalc(workbook)
    assert recalc.formula_errors(workbook) == []
    expected = extract_expected.extract(workbook, project_to_dict(project))
    problems = []
    for s in project.runnable_scenarios():
        problems += [f"{s.name} {p}" for p in mismatches(run(s), expected["scenarios"][s.name])]
    assert not problems, "\n".join(problems)
    # the target balance's legend, worked out by the sheet from its own target
    legends = openpyxl.load_workbook(workbook, data_only=True)
    for s in project.runnable_scenarios():
        assert s.facts is not None
        ws = next(w for w in legends.worksheets if w["A1"].value == s.name)
        # rounded half up, as Excel and LibreOffice round
        share = str((s.facts.target * 100).quantize(D("0.1"), ROUND_HALF_UP)).removesuffix(".0")
        assert ws.cell(ROW["target_balance"], 2).value == (
            f"Target balance ({share}% of fully funded)"
        ), s.name
        # B31 holds no legend – no chart draws the target as a percentage
        assert ws.cell(ROW["target"], 2).value is None, s.name
    # a worked-out Fully Funded Balance, every year the screen shows – the start year too – on
    # the Expenses sheet, or below an adopted plan's charts
    wb = openpyxl.load_workbook(workbook, data_only=True)
    for s in project.runnable_scenarios():
        assert s.facts is not None
        if not s.facts.ffb_from_lines:
            continue
        ws = (
            wb[EXPENSES]
            if s.adoption is None
            else next(w for w in wb.worksheets if w["A1"].value == s.name)
        )
        row, header = _rows(ws)["Fully Funded Balance at start of year"], {}
        for c in range(VALUE_COL, ws.max_column + 1):
            if isinstance(ws.cell(row - 1, c).value, int):
                header[ws.cell(row - 1, c).value] = c
        worked = run(s).ffb
        assert sorted(worked) == sorted(header), s.name
        for y, v in worked.items():
            assert abs(Decimal(str(ws.cell(row, header[y]).value)) - v) < D("0.005"), (s.name, y)


@pytest.mark.parametrize("project", _projects())
def test_export_then_import_gives_the_same_results(project: Project) -> None:
    again = read_workbook(export_workbook(project))
    assert [s.name for s in again.scenarios] == [s.name for s in project.scenarios]
    for before, after in zip(project.scenarios, again.scenarios, strict=True):
        a, b = run(project.runnable(before)), run(again.runnable(after))
        # Excel stores numbers as doubles, so allow a millionth of a cent of drift
        pairs = [(a.summary, b.summary), *zip(a.years, b.years, strict=True)]
        for x, y in pairs:
            for field in fields(x):
                vx, vy = getattr(x, field.name), getattr(y, field.name)
                if isinstance(vx, Decimal):
                    assert abs(vx - vy) < D("1e-8"), (before.name, field.name)
                elif field.name not in ("expense_lines", "operating_lines"):
                    assert vx == vy, (before.name, field.name)


def test_demo_round_trip_is_identical() -> None:
    assert read_workbook(export_workbook(DEMO)) == _as_read(DEMO)


def test_adopted_plans_with_their_own_facts_round_trip_identically() -> None:
    project = _varied_project()
    assert read_workbook(export_workbook(project)) == _as_read(project)


def test_the_shared_sheets_carry_the_projects_facts_and_expenses() -> None:
    wb = build_workbook(DEMO)
    assert wb.sheetnames[:5] == ["Method", "Project", "Expenses", "Compare", "Charts"]
    expenses = wb[EXPENSES]
    assert expenses["C3"].value == DEMO.expenses_from  # the set they came from
    edited = build_workbook(replace(DEMO, expenses_edited=True))[EXPENSES]["C3"].value
    assert edited == f"{DEMO.expenses_from} – edited since it was loaded"
    plain = build_workbook(replace(DEMO, expense_sets=(), expenses_from=None))[EXPENSES]
    assert plain["C3"].value == "none – not loaded from a saved set"
    # a scenario on the project's facts has none below its charts, and its formulas read them
    plan = wb["Dues only"]
    assert FACTS_HEADING not in _rows(plan) and EXPENSES_HEADING not in _rows(plan)
    assert plan.cell(ROW["interest"], 3).value.endswith("*'Project'!$C$18")
    assert plan.cell(ROW["operating"], 3).value.startswith("='Expenses'!")


def test_fully_funded_balance_years_beyond_the_horizon_are_kept() -> None:
    wider = replace(DEMO, facts=replace(FACTS, ffb={**FACTS.ffb, 2050: D(5)}))
    assert read_workbook(export_workbook(wider)) == _as_read(wider)


def test_a_project_at_every_limit_round_trips_and_far_ffb_years_are_left_out() -> None:
    """The largest interval, useful life and number of units, and a Fully Funded Balance for
    every year within 50 years of the horizon (spec 4.1, 4.2) – all fit a workbook and read back
    as they were; a figure further out, never used, is left out rather than refused."""
    low, high = FACTS.start_year - MAX_LINE_DISTANCE, FACTS.end_year + MAX_LINE_DISTANCE
    lines = tuple(
        replace(line, interval=MAX_LIFE)
        if line.frequency is Frequency.EVERY
        else replace(line, useful_life=MAX_LIFE)
        if line.frequency is Frequency.ONCE
        else line
        for line in FACTS.expense_lines
    )
    window = {y: FACTS.ffb.get(y, D(y)) for y in range(low, high + 1)}
    facts = replace(FACTS, expense_lines=lines, units=MAX_UNITS, ffb=window)
    widest = replace(DEMO, facts=facts)
    assert validate_facts(facts) == []
    assert read_workbook(export_workbook(widest)) == _as_read(widest)
    far = {low - 1: D(1), high + 1: D(1), 10**16: D(1)}
    beyond = replace(DEMO, facts=replace(facts, ffb=window | far))
    assert validate_facts(beyond.facts) == []
    assert read_workbook(export_workbook(beyond)) == _as_read(widest)


def _rows(ws: Any) -> dict[str, int]:
    """Each label's last row in column A."""
    return {c.value: c.row for (c,) in ws.iter_rows(max_col=1) if c.value}


def _plan_cell(sheet: str, label: str, col: int = VALUE_COL) -> Any:
    """A cell in a Plan sheet's own inputs, by its row label."""

    def at(wb: openpyxl.Workbook) -> Any:
        ws = wb[sheet]
        return ws.cell(_rows(ws)[label], col)

    return at


def _set(at: Any, value: Any) -> Any:
    def edit(wb: openpyxl.Workbook) -> None:
        at(wb).value = value

    return edit


def _first_expense_row(ws: Any) -> int:
    rows = _rows(ws)
    return int(rows.get(PROJECT_EXPENSES_HEADING, rows.get(EXPENSES_HEADING))) + 2


def _facts_after(edit: Any, sheet: str = "Dues only", project: Project = DEMO) -> Facts:
    """The facts `sheet`'s scenario runs on after `edit` – the project's, unless it keeps
    its own."""
    again = read_workbook(_broken(edit, project))
    facts = again.runnable(next(s for s in again.scenarios if s.name == sheet)).facts
    assert facts is not None
    return facts


def test_a_figure_typed_on_the_project_sheet_is_every_scenarios() -> None:
    edit = _set(_plan_cell(PROJECT, "Interest earned on reserves per year"), 0.04)
    assert _facts_after(edit).interest_rate == D("0.04")
    blank = _set(_plan_cell(PROJECT, "Largest dues increase without an owner vote"), None)
    assert _facts_after(blank).max_dues_increase is None
    note = _set(_plan_cell(PROJECT, "Minimum working cushion", SOURCE_COL), "Our policy")
    assert _facts_after(note).sources["cushion"] == "Our policy"
    # every scenario uses it but the adopted plan, which keeps the facts it was adopted with
    again = read_workbook(_broken(edit))
    for s in again.runnable_scenarios():
        assert s.facts is not None
        assert (s.facts.interest_rate == D("0.04")) == (s.adoption is None), s.name


def test_a_formula_in_a_fact_is_refused() -> None:
    edit = _set(_plan_cell(PROJECT, "Minimum working cushion"), "=C80*2")
    with pytest.raises(WorkbookFormatError, match="'Minimum working cushion' holds a formula"):
        read_workbook(_broken(edit))


def test_a_spare_expense_row_filled_in_excel_adds_a_line() -> None:
    def edit(wb: openpyxl.Workbook) -> None:
        ws = wb[EXPENSES]
        r = _first_expense_row(ws) + len(FACTS.expense_lines)  # the first spare row
        for key, value in (
            ("description", "Sign"),
            ("frequency", "once"),
            ("amount", 500),
            ("year", 2030),
        ):
            ws.cell(r, EXPENSE_COL[key], value)

    lines = _facts_after(edit).expense_lines
    assert lines[-1] == ExpenseLine(2030, D(500), "Sign", id="line-1")
    assert lines[:-1] == FACTS.expense_lines


def test_an_expense_row_cleared_in_excel_is_left_out() -> None:
    def edit(wb: openpyxl.Workbook) -> None:
        ws = wb[EXPENSES]
        r = _first_expense_row(ws)
        for key in ("description", "frequency", "amount", "year", "end_year", "inflation", "id"):
            ws.cell(r, EXPENSE_COL[key]).value = None

    assert _facts_after(edit).expense_lines == FACTS.expense_lines[1:]


def test_an_expense_row_below_the_list_is_refused() -> None:
    def edit(wb: openpyxl.Workbook) -> None:
        ws = wb[EXPENSES]
        r = _rows(ws)[PLAN_OPERATING_LABEL] - 1  # the gap between the list and its total
        ws.cell(r, EXPENSE_COL["frequency"], "once")
        ws.cell(r, EXPENSE_COL["amount"], 1)

    with pytest.raises(WorkbookFormatError, match="outside the rows the totals add up"):
        read_workbook(_broken(edit))


def test_a_spare_row_without_its_year_formulas_is_refused() -> None:
    def edit(wb: openpyxl.Workbook) -> None:
        ws = wb[EXPENSES]
        r = _first_expense_row(ws) + len(FACTS.expense_lines)
        ws.cell(r, EXPENSE_COL["frequency"], "once")
        ws.cell(r, EXPENSE_COL["amount"], 1)
        ws.cell(r, EXPENSE_YEAR_COL).value = None

    with pytest.raises(WorkbookFormatError, match="has no year formulas"):
        read_workbook(_broken(edit))


@pytest.mark.parametrize(
    ("sheet", "label"),
    [
        (PROJECT, "Interest earned on reserves per year"),
        (EXPENSES, PROJECT_FFB_HEADING),
        (EXPENSES, PROJECT_EXPENSES_HEADING),
        (EXPENSES, PLAN_OPERATING_LABEL),
        (EXPENSES, PLAN_RESERVE_LABEL),
        ("Adopted plan", EXPENSES_HEADING),
        ("Adopted plan", PLAN_RESERVE_LABEL),
    ],
)
def test_a_workbook_without_the_facts_or_expenses_is_refused(sheet: str, label: str) -> None:
    edit = _relabel(sheet, label, "Something else")
    with pytest.raises(
        WorkbookFormatError, match=re.escape(f"{sheet} is missing the row '{label[:20]}")
    ):
        read_workbook(_broken(edit, _varied_project()))


def test_a_project_sheet_without_its_facts_reads_as_the_older_layout_and_is_refused() -> None:
    # with no facts heading on the Project sheet, every scenario must carry its own – as before
    # v2.0 – and an ordinary scenario's sheet has none
    edit = _relabel(PROJECT, PROJECT_FACTS_HEADING, "Something else")
    with pytest.raises(WorkbookFormatError, match="Dues only is missing the row 'This scenario"):
        read_workbook(_broken(edit))


def test_an_adopted_plan_whose_facts_were_taken_away_is_refused() -> None:
    edit = _relabel("Adopted plan", FACTS_HEADING, "Something else")
    with pytest.raises(
        WorkbookFormatError, match="Adopted plan is missing the row 'This scenario's facts"
    ):
        read_workbook(_broken(edit, _varied_project()))


def test_a_project_on_an_impossible_horizon_is_not_exported() -> None:
    wide = replace(DEMO, facts=replace(FACTS, end_year=2100))
    with pytest.raises(ValueError, match="the project's facts and expenses – the horizon must be"):
        export_workbook(wide)


def test_the_projects_facts_with_problems_stop_every_export() -> None:
    """Even of an adopted plan alone, whose own frozen facts are sound – the Project and
    Expenses sheets carry the project's whichever scenarios are chosen."""
    first, *rest = FACTS.expense_lines
    lines = (replace(first, amount=D(-1)), *rest)
    broken = replace(DEMO, facts=replace(FACTS, expense_lines=lines))
    adopted = next(s for s in DEMO.scenarios if s.adoption is not None)
    assert adopted.facts is not None and not validate_facts(adopted.facts)
    refused = r"^the project's facts and expenses – .*cannot be negative"
    with pytest.raises(ValueError, match=refused):
        export_workbook(broken, scenario_names=[adopted.name])


def test_a_scenario_with_problems_is_not_exported() -> None:
    s = DEMO.scenarios[2]  # typed dues
    gap = replace(s, dues=replace(s.dues, explicit={}))
    with pytest.raises(ValueError, match="Hold then catch up – dues are missing for 2027"):
        export_workbook(replace(DEMO, scenarios=(gap,)))


def test_the_export_writes_exactly_what_openpyxls_own_save_writes() -> None:
    """The export writes each sheet in memory with a copy of openpyxl's own sheet writer – an
    openpyxl upgrade that changes how a workbook is written fails here, not in Excel."""
    own = BytesIO()
    build_workbook(DEMO).save(own)  # a fresh workbook each time – saving changes it
    ours = BytesIO(export_workbook(DEMO))
    with zipfile.ZipFile(own) as a, zipfile.ZipFile(ours) as b:
        assert a.namelist() == b.namelist()
        for name in a.namelist():
            if name != "docProps/core.xml":  # the time it was saved
                assert a.read(name) == b.read(name), name


def test_an_export_that_fails_part_way_leaves_no_sheet_in_the_temp_folder(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """openpyxl's own save writes each sheet to a temporary file before zipping it – a sheet
    of the association's figures must never be left there, so the export writes in memory."""
    from openpyxl.worksheet import _writer

    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    before = list(_writer.ALL_TEMP_FILES)
    assert read_workbook(export_workbook(DEMO)) == _as_read(DEMO)

    def fails(_: object) -> None:
        raise OSError("the disk is full")

    monkeypatch.setattr(_writer.WorksheetWriter, "write_tail", fails)
    with pytest.raises(OSError, match="the disk is full"):
        export_workbook(DEMO)
    assert list(tmp_path.iterdir()) == []
    assert before == _writer.ALL_TEMP_FILES


def test_measures_a_short_scenario_cannot_have_are_dashes() -> None:
    wb = build_workbook(_varied_project())
    ws = wb["Compare"]
    labels = {ws.cell(r, 1).value: r for r in range(1, ws.max_row + 1)}
    columns = {ws.cell(4, c).value: c for c in range(2, ws.max_column + 1)}
    assert ws.cell(labels["Dues per unit per month – year 9"], columns["Short run"]).value == "–"
    assert ws.cell(labels["Dues per unit per month – year 9"], columns["Dues only"]).value


def test_text_worded_like_a_label_never_stands_in_for_it() -> None:
    """An expense or a note may read "Operating expenses" – the reader looks for each label
    only in its own part of the sheet."""
    project = _varied_project()
    own, *rest = project.scenarios[2:]
    renamed = tuple(
        replace(line, description="Interest earned")
        if line.id == "boiler"
        else replace(line, description="Operating expenses")
        if line.id == "pool"
        else replace(line, description=PLAN_OPERATING_LABEL)
        if line.id == "gutters"
        else line
        for line in project.facts.expense_lines
    )
    worded = replace(
        own,
        name="Interest earned",  # a sheet's name and description sit above its rows
        description="Operating expenses",
        assessments=(Assessment(2030, D(10), "Start year"),),
    )
    project = replace(
        project,
        facts=replace(project.facts, expense_lines=renamed),
        scenarios=(*project.scenarios[:2], worded, *rest),
    )
    assert read_workbook(export_workbook(project)) == _as_read(project)
    named = replace(project, scenarios=(replace(worded, name="How dues are set"),))
    assert read_workbook(export_workbook(named)) == _as_read(named)


def test_a_huge_horizon_of_a_scenario_is_refused_before_it_is_walked() -> None:
    edit = _set(_plan_cell(PROJECT, "End year"), 10**12)
    with pytest.raises(WorkbookFormatError, match="Project – the horizon must be 5–30"):
        read_workbook(_broken(edit))


def test_an_adopted_plan_is_protected_and_read_back_whole() -> None:
    project = _varied_project()
    wb = build_workbook(project)
    ws = wb["Adopted plan"]
    assert ws.protection.sheet  # a reminder that it is read-only
    assert str(ws["A3"].value).startswith("Adopted plan – adopted November 3, 2026")
    assert _plan_cell("Adopted plan", "Interest earned on reserves per year")(wb).value == 0.012
    assert not wb["Own assumptions"].protection.sheet
    again = read_workbook(export_workbook(project))
    plans = [s for s in again.scenarios if s.adoption is not None]
    assert [(s.name, s.adoption) for s in plans] == [
        ("Later and longer", Adoption(date(2025, 9, 1), "", 3)),
        ("Short run", Adoption(date(2026, 1, 5), "", 4)),
        ("Adopted plan", Adoption(date(2026, 11, 3), "Fictional board vote", 2)),
        ("Earlier plan", Adoption(date(2025, 6, 1), "", 1)),
        ("Worked out from lives", Adoption(date(2026, 12, 1), "Worked out", 5)),
    ]
    assert all(s.facts is not None for s in plans)  # each with the facts it was adopted with


def test_an_adoption_date_excel_turned_into_a_date_is_read() -> None:
    edit = _set(_plan_cell("Adopted plan", "Adopted on"), datetime(2026, 11, 4))
    project = read_workbook(_broken(edit, _varied_project()))
    plan = next(s for s in project.scenarios if s.name == "Adopted plan")
    assert plan.adoption is not None and plan.adoption.adopted_on == date(2026, 11, 4)


@pytest.mark.parametrize(
    ("edit", "message"),
    [
        (_set(_plan_cell("Adopted plan", "Adopted on"), 5), "adoption date should be written"),
        (
            lambda wb: _relabel("Adopted plan", "Adoption note", "Note")(wb),
            "missing the row 'Adoption note'",
        ),
        (
            _set(_plan_cell("Adopted plan", "Minimum working cushion"), "=C80"),
            "'Minimum working cushion' holds a formula",
        ),
    ],
)
def test_a_damaged_adopted_plan_sheet_is_refused(edit: Any, message: str) -> None:
    with pytest.raises(WorkbookFormatError, match=re.escape(message)):
        read_workbook(_broken(edit, _varied_project()))


def test_a_scenarios_start_year_cannot_be_moved_in_excel() -> None:
    edit = _set(_plan_cell("Later and longer", "Start year"), 2029)
    with pytest.raises(WorkbookFormatError, match="horizon can only be changed in the app"):
        read_workbook(_broken(edit, _varied_project()))


def test_the_scenarios_fully_funded_balance_is_read_year_by_year() -> None:
    def edit(wb: openpyxl.Workbook) -> None:
        ws = wb[EXPENSES]
        ws.cell(_rows(ws)["Fully Funded Balance at start of year"], VALUE_COL + 1, 650000)

    assert _facts_after(edit).ffb == {**FACTS.ffb, 2028: D(650000)}


def _excel_installed() -> bool:
    if os.name != "nt":
        return False
    import winreg

    try:  # Excel registers its COM class here whatever the install path or bitness
        winreg.CloseKey(winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, r"Excel.Application\CLSID"))
    except OSError:
        return False
    return True


@pytest.mark.skipif(not _excel_installed(), reason="Microsoft Excel not installed")
@pytest.mark.parametrize(
    "project", [DEMO, _short_project(), _varied_project()], ids=["demo", "short", "varied"]
)
def test_excel_opens_the_export_without_repair(project: Project, tmp_path: Path) -> None:
    workbook = tmp_path / "export.xlsx"
    export_workbook(project, workbook, dollar_axis=(D(-45222), D(806568)))
    out = subprocess.run(
        [
            "powershell.exe",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(ROOT / "tools" / "excel_check.ps1"),
            "-Path",
            str(workbook),
        ],
        capture_output=True,
        text=True,
        timeout=300,
        check=True,
    ).stdout
    assert "opened" in out and "no repair log" in out, out


@pytest.mark.skipif(not _excel_installed(), reason="Microsoft Excel not installed")
@pytest.mark.parametrize(
    "project",
    [_zero_ffb(), _no_ffb(), _retired_at_start()],
    ids=["zero FFB", "no FFB", "FFB at start only"],
)
def test_excel_shows_each_years_target_as_the_engine_has_it(
    project: Project, tmp_path: Path
) -> None:
    # Excel, not LibreOffice, is what a board opens – and the two can differ (Excel ranks
    # FALSE above every number, so a comparison's result compared with 0 reads TRUE there);
    # each year's "Meets percent-funded target?" text and colour must be the engine's
    workbook = tmp_path / "export.xlsx"
    export_workbook(project, workbook)
    # every scenario's sheet – the demo's names are legal sheet names as they stand
    years = [y for s in project.scenarios for y in run(project.runnable(s)).years]
    refs = [
        f"{s.name}!{col_letter(PLAN_FIRST_COL + i)}{ROW['met']}"
        for s in project.scenarios
        for i in range(len(run(project.runnable(s)).years))
    ]
    out = subprocess.run(
        [
            "powershell.exe",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(ROOT / "tools" / "excel_check.ps1"),
            "-Path",
            str(workbook),
            "-Cells",
            ";".join(refs),
        ],
        capture_output=True,
        encoding="utf-8",
        timeout=300,
        check=True,
    ).stdout
    shown = [line.split("\t")[2:] for line in out.splitlines() if line.startswith("cell\t")]
    green, white = "13888217", "16777215"  # D9EAD3 and no fill, in Excel's byte order
    expected = [
        [MET_WITH_NOTHING_TO_FUND[y.nothing_to_fund], green]
        if y.nothing_to_fund
        else ["yes", green]
        if y.target_met
        else ["no", white]
        for y in years
    ]
    assert shown == expected


# ---------------------------------------------------------------- layout and safety


def test_user_text_is_never_written_as_a_formula() -> None:
    wb = build_workbook(_short_project())
    plan = wb["Typed  dues   cents"]
    texts = {
        "project name": wb["Project"].cell(PROJECT_ROW["name"], 2),
        "notes": wb["Project"].cell(PROJECT_ROW["notes"], 2),
        "scenario name": plan["A1"],
        "description": plan["A2"],
        "assessment note": plan.cell(ASSESS_FIRST_ROW, 1),
    }
    for what, cell in texts.items():
        assert cell.data_type == "s", what
        # text that looks like a formula also stays text when edited in Excel
        assert cell.quotePrefix == (str(cell.value)[:1] in "=+-@"), what
    assert texts["project name"].value == "=Short demo"
    assert texts["assessment note"].value == "=not a formula"


def test_sheet_names_are_safe_unique_and_short() -> None:
    names = sheet_names(["Compare", "a/b", "a/b", "'quoted'", "", "x" * 40, "X" * 40])
    assert names == [
        "Compare (2)",
        "a b",
        "a b (2)",
        "quoted",
        "Scenario",
        "x" * 31,
        "X" * 27 + " (2)",
    ]
    assert quote("It's grown") == "'It''s grown'"
    # the old Inputs sheet's name is free for scenarios; Expenses is the project's own again
    assert sheet_names(["Inputs", "Expenses", "Project"]) == [
        "Inputs",
        "Expenses (2)",
        "Project (2)",
    ]


def test_choosing_and_ordering_scenarios() -> None:
    wb = build_workbook(DEMO, scenario_names=["Steady increase", "Dues only"])
    assert wb.sheetnames == [
        "Method",
        "Project",
        "Expenses",
        "Compare",
        "Charts",
        "Steady increase",
        "Dues only",
    ]


def test_short_horizon_leaves_out_year_nine_measures() -> None:
    labels = [c.value for c in build_workbook(_short_project())["Compare"]["A"] if c.value]
    assert not any(str(label).endswith(str(FACTS.start_year + 8)) for label in labels)


def test_every_chart_axis_states_whether_it_is_shown() -> None:
    package = zipfile.ZipFile(BytesIO(export_workbook(DEMO)))
    charts = [n for n in package.namelist() if n.startswith("xl/charts/chart")]
    n = len(DEMO.scenarios)
    assert len(charts) == 2 * n + n  # two per scenario sheet, one per scenario on Charts
    for name in charts:
        xml = package.read(name).decode()
        assert xml.count("<c:delete") == xml.count("<c:catAx>") + xml.count("<c:valAx>")


def _series_rows(chart: Any) -> list[tuple[int, bool]]:
    """Each series' Plan row and whether it is dashed."""
    out = []
    for s in chart.series:
        ref = s.val.numRef.f
        out.append(
            (int(re.search(r"\$(\d+)$", ref)[1]), s.graphicalProperties.line.dashStyle == "dash")
        )
    return out


def test_the_balance_chart_draws_the_target_in_dollars_on_the_dollar_axis() -> None:
    wb = build_workbook(DEMO)
    for sheet in ("Dues only", "Charts"):
        balance = wb[sheet]._charts[0]
        dollars, percent = balance._charts
        # the target balance is a dashed dollar line beside the balance; the percent axis holds
        # percent funded alone, so the balance is never read against a percentage
        assert (ROW["target_balance"], True) in _series_rows(dollars), sheet
        # and the Fully Funded Balance the percentages are a share of
        assert (ROW["ffb"], False) in _series_rows(dollars), sheet
        assert _series_rows(percent) == [(ROW["pf"], False)], sheet
        assert percent.series[0].tx.v == "Percent of full funding"
        # the target balance's legend names the sheet's own target, so it follows an edit
        target = next(
            s for s in dollars.series if s.val.numRef.f.endswith(f"${ROW['target_balance']}")
        )
        assert target.tx.strRef.f == f"'Dues only'!$B${ROW['target_balance']}"
    ws = wb["Dues only"]
    assert ws.cell(ROW["target_balance"], 2).value.startswith('="Target balance ("&')
    # the owner-cost chart draws only what an owner pays – no percent axis, no target –
    owner = wb["Dues only"]._charts[1]
    assert len(owner._charts) == 1
    # and their sum, dashed, so it shows over the dues line in a year with no assessment
    assert _series_rows(owner) == [
        (ROW["own_dues"], False),
        (ROW["sa"], False),
        (ROW["own_cost"], True),
    ]
    assert owner.series[2].tx.v == "Dues + special assessment per unit"
    assert owner.title.tx.rich.p[0].r[0].t == "Dues only – owner cost per unit"


def test_an_older_workbook_without_the_target_balance_row_still_imports() -> None:
    def older(wb: openpyxl.Workbook) -> None:
        for ws in wb.worksheets:
            if ws.cell(ROW["target_balance"], 1).value == PLAN_ROWS["target_balance"][1]:
                for c in range(1, ws.max_column + 1):
                    ws.cell(ROW["target_balance"], c).value = None

    again = read_workbook(_broken(older))
    assert [s.name for s in again.scenarios] == [s.name for s in DEMO.scenarios]
    for before, after in zip(DEMO.scenarios, again.scenarios, strict=True):
        assert run(DEMO.runnable(before)).summary == run(again.runnable(after)).summary


def test_a_note_worded_like_the_target_balance_row_is_not_taken_for_it() -> None:
    def older_with_note(wb: openpyxl.Workbook) -> None:
        ws = wb["Two-part assessment"]
        for c in range(1, ws.max_column + 1):
            ws.cell(ROW["target_balance"], c).value = None
        ws.cell(ASSESS_FIRST_ROW, 1).value = PLAN_ROWS["target_balance"][1]

    again = read_workbook(_broken(older_with_note))
    plan = next(s for s in again.scenarios if s.name == "Two-part assessment")
    assert plan.assessments[0].note == PLAN_ROWS["target_balance"][1]


@pytest.mark.parametrize(
    ("low", "high", "expected"),
    [
        (D(0), D(1040000), (D(0), D(1250000), D(250000), D(0))),
        (D(-45222), D(806568), (D(-200000), D(1000000), D(200000), D("-0.2"))),
        (D(-1), D(250000), (D(-50000), D(250000), D(50000), D("-0.2"))),
        (D(0), D(0), (D(0), D(5), D(1), D(0))),  # nothing to show – a minimal $0–$5 scale
    ],
)
def test_shared_dollar_grid_lines_up_with_percent(
    low: Decimal, high: Decimal, expected: tuple[Decimal, ...]
) -> None:
    g = shared_grid(low, high)
    assert (g.dollar_min, g.dollar_max, g.dollar_step, g.percent_min) == expected


# ---------------------------------------------------------------- bad files


def _retarget_operating_total(wb: openpyxl.Workbook) -> None:
    ws = wb[EXPENSES]
    first = _first_expense_row(ws)
    cell = ws.cell(_rows(ws)[PLAN_OPERATING_LABEL], EXPENSE_YEAR_COL)
    cell.value = re.sub(rf"\${first}:", f"${first + 1}:", cell.value)


# past Python's 4,300-digit limit for int() – a crafted file, never an export
HUGE_ROW = "9" * 5000


def _huge_operating_total_row(wb: openpyxl.Workbook) -> None:
    ws = wb[EXPENSES]
    first = _first_expense_row(ws)
    cell = ws.cell(_rows(ws)[PLAN_OPERATING_LABEL], EXPENSE_YEAR_COL)
    cell.value = re.sub(rf"\${first}:", f"${HUGE_ROW}:", cell.value)


def _assessments_from_row_zero(wb: openpyxl.Workbook) -> None:
    cell = wb["Two-part assessment"].cell(ROW["sa"], PLAN_FIRST_COL)
    cell.value = re.sub(r"\$\d+:", "$0:", cell.value, count=1)


def _broken(edit: Any, project: Project = DEMO) -> bytes:
    wb = openpyxl.load_workbook(BytesIO(export_workbook(project)))
    edit(wb)
    out = BytesIO()
    wb.save(out)
    return out.getvalue()


def _fact(label: str, value: Any) -> Any:
    return lambda: _broken(_set(_plan_cell(PROJECT, label), value))


def _expense(key: str, value: Any) -> Any:
    def edit(wb: openpyxl.Workbook) -> None:
        ws = wb[EXPENSES]
        ws.cell(_first_expense_row(ws), EXPENSE_COL[key], value)

    return lambda: _broken(edit)


def _old_layout(wb: openpyxl.Workbook) -> None:
    wb.remove(wb["Project"])
    wb.create_sheet("Inputs")  # beside its Expenses sheet


def _delete_fact_row(wb: openpyxl.Workbook) -> None:
    ws = wb[PROJECT]
    ws.delete_rows(_rows(ws)["Number of units"])


@pytest.mark.parametrize(
    ("data", "message"),
    [
        (b"not a zip", "not an Excel workbook"),
        (lambda: _broken(lambda wb: wb.remove(wb["Project"])), "no Project sheet"),
        (lambda: _broken(_old_layout), "exported by an earlier version of HOAForecaster"),
        (
            lambda: _broken(_relabel("Project", "Association", "Name")),
            "Project is missing the row 'Association'",
        ),
        (_fact("Minimum working cushion", "lots"), "should be a number"),
        (_fact("Start year", "soon"), "should be a whole number"),
        (lambda: _broken(_delete_fact_row), "missing the row 'Number of units'"),
        (
            lambda: _broken(lambda wb: wb["Dues only"].cell(ROW["mode"], 3, "guess")),
            "unrecognised dues",
        ),
        (_fact("Number of units", 2.5), "should be a whole number"),
        (_expense("amount", 1e20), "not a usable number"),
        (
            _expense("frequency", "often"),
            "'How often' should be one of monthly, yearly, every few years, once",
        ),
        (_expense("frequency", "yearly "), "'How often' should be one of"),
        (_expense("interval", 2.5), "interval should be a number of years"),
        (
            lambda: _broken(_retarget_operating_total),
            "operating and reserve totals on Expenses add up different rows",
        ),
        (lambda: _broken(_huge_operating_total_row), "formula has been changed"),
        (
            lambda: _broken(_assessments_from_row_zero),
            "Two-part assessment special assessment formula has been changed",
        ),
        (
            lambda: _broken(lambda wb: [wb.remove(wb[s.name]) for s in DEMO.scenarios[:1]]),
            None,
        ),
    ],
)
def test_unreadable_workbooks_are_refused_in_plain_language(data: Any, message: str | None) -> None:
    if message is None:  # one sheet fewer is simply one scenario fewer
        assert len(read_workbook(data()).scenarios) == len(DEMO.scenarios) - 1
        return
    with pytest.raises(WorkbookFormatError, match=message):
        read_workbook(data() if callable(data) else data)


def test_a_workbook_without_scenario_sheets_is_refused() -> None:
    def edit(wb: openpyxl.Workbook) -> None:
        for name in [
            n
            for n in wb.sheetnames
            if n not in ("Method", "Project", "Expenses", "Compare", "Charts")
        ]:
            wb.remove(wb[name])

    with pytest.raises(WorkbookFormatError, match="has no scenario sheets"):
        read_workbook(_broken(edit))


def test_oversized_files_are_refused_before_parsing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(reader, "MAX_FILE_BYTES", 100)
    with pytest.raises(WorkbookFormatError, match="larger than 20 MB"):
        read_workbook(export_workbook(DEMO))


def test_unreasonable_unpacked_size_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(reader, "MAX_UNPACKED_BYTES", 1000)
    with pytest.raises(WorkbookFormatError, match="unreasonable size"):
        read_workbook(export_workbook(DEMO))


def _relabel(sheet: str, old: str, new: str) -> Any:
    def edit(wb: openpyxl.Workbook) -> None:
        for (cell,) in wb[sheet].iter_rows(max_col=1):
            if cell.value == old:
                cell.value = new

    return edit


def _excel_insert(ws: Any, at: int) -> None:
    """Insert a row the way Excel does – shifting rows and rewriting every reference to the
    moved rows, on this sheet and from the others (openpyxl alone never rewrites formulas)."""
    ws.insert_rows(at)
    reference = re.compile(
        r"(?<![A-Za-z0-9_$.'])((?:'[^']+'|[A-Za-z]+)!)?"  # an optional sheet
        r"(\$?[A-Z]{1,3}\$?)(\d+)(?::(\$?[A-Z]{1,3}\$?)(\d+))?"  # a cell, or a range
    )

    def moved(n: str) -> int:
        return int(n) + (1 if int(n) >= at else 0)

    for sheet in ws.parent.worksheets:

        def rewrite(m: re.Match[str], on: Any = sheet) -> str:
            named = m[1][:-1].strip("'") if m[1] else None
            if (named or on.title) != ws.title:
                return m[0]  # a reference to another sheet's rows
            out = f"{m[1] or ''}{m[2]}{moved(m[3])}"
            return out + (f":{m[4]}{moved(m[5])}" if m[4] else "")

        for row in sheet.iter_rows():
            for cell in row:
                if isinstance(cell.value, str) and cell.value.startswith("="):
                    cell.value = reference.sub(rewrite, cell.value)


def _insert_expense(offset: int, copy_formulas: bool, line_id: str | None = None) -> Any:
    """An expense inserted into the project's list `offset` rows below its first line."""

    def edit(wb: openpyxl.Workbook) -> None:
        ws = wb[EXPENSES]
        at = _first_expense_row(ws) + offset
        _excel_insert(ws, at)
        for key, value in (
            ("description", "New gate"),
            ("frequency", "once"),
            ("amount", 9000),
            ("year", 2030),
            ("nominal", "no"),
            ("id", line_id),
        ):
            ws.cell(at, EXPENSE_COL[key], value)
        if copy_formulas:  # what copying a whole row in Excel does
            for c in range(EXPENSE_YEAR_COL, EXPENSE_YEAR_COL + len(FACTS.years)):
                source = ws.cell(at + 1, c)
                ws.cell(at, c).value = Translator(
                    source.value, source.coordinate
                ).translate_formula(ws.cell(at, c).coordinate)

    return edit


def test_an_expense_row_copied_between_rows_in_excel_is_read() -> None:
    lines = _facts_after(_insert_expense(1, copy_formulas=True)).expense_lines
    assert lines[1] == ExpenseLine(2030, D(9000), "New gate", id="line-1")
    assert len({line.id for line in lines}) == len(lines) == len(FACTS.expense_lines) + 1


def test_a_copied_row_that_keeps_its_line_id_gets_a_new_one() -> None:
    lines = _facts_after(_insert_expense(1, True, "insurance")).expense_lines
    # which row is the original cannot be told – the first keeps the id, the other gets a new one
    assert [line.id for line in lines[:4]] == ["management", "insurance", "utilities", "line-1"]


def test_an_expense_typed_into_a_bare_row_is_refused() -> None:
    # the sheet's own totals would leave it out, so reading it would disagree with them
    with pytest.raises(WorkbookFormatError, match="has no year formulas"):
        read_workbook(_broken(_insert_expense(1, copy_formulas=False)))


def test_an_expense_above_the_summed_rows_is_refused() -> None:
    # Excel does not stretch SUMIF(E5:E…) for a row inserted at its first row, so the totals skip it
    with pytest.raises(WorkbookFormatError, match="outside the rows the totals add up"):
        read_workbook(_broken(_insert_expense(0, copy_formulas=True)))


def test_a_row_inserted_on_a_scenario_sheet_keeps_the_scenario() -> None:
    project = read_workbook(_broken(lambda wb: _excel_insert(wb["Two-part assessment"], 39)))
    assert project == _as_read(DEMO)


def _row_of(ws: Any, start: str) -> int:
    return next(c.row for (c,) in ws.iter_rows(max_col=1) if str(c.value).startswith(start))


def test_an_assessment_below_the_list_is_refused() -> None:
    def edit(wb: openpyxl.Workbook) -> None:
        ws = wb["Dues only"]
        # the blank row between the list's spare rows and the yearly increases
        below = _row_of(ws, "Yearly dues increases") - 1
        ws.cell(below, 3, 2030)
        ws.cell(below, 4, 500)

    with pytest.raises(WorkbookFormatError, match="below the assessment list"):
        read_workbook(_broken(edit))


# ---------------------------------------------------------------- yearly dues increases (5.1)

STEPPED = "Stepped increases"  # the demo's scenario with several periods


def test_the_yearly_increases_are_a_list_with_a_rate_formula_for_each_year() -> None:
    wb = openpyxl.load_workbook(BytesIO(export_workbook(DEMO)))
    ws = next(w for w in wb.worksheets if w["A1"].value == STEPPED)
    s = next(x for x in DEMO.scenarios if x.name == STEPPED)
    top = _row_of(ws, "Yearly dues increases")
    for k, inc in enumerate(s.dues.increases):
        r = top + 2 + k
        assert ws.cell(r, 3).value == inc.first_year and ws.cell(r, 4).value == inc.last_year
        assert Decimal(str(ws.cell(r, 5).value)) == inc.rate
    rate_row = _rows(ws)["Yearly dues increase (grown dues only)"]
    assert str(ws.cell(rate_row, PLAN_FIRST_COL + 1).value).startswith("=SUMPRODUCT(")


def test_several_yearly_increases_come_back_as_they_were() -> None:
    again = read_workbook(export_workbook(DEMO))
    before = next(x for x in DEMO.scenarios if x.name == STEPPED)
    after = next(x for x in again.scenarios if x.name == STEPPED)
    assert len(before.dues.increases) > 1
    assert after.dues == before.dues


def _stepped(edit: Any) -> Any:
    def apply(wb: openpyxl.Workbook) -> None:
        ws = next(w for w in wb.worksheets if w["A1"].value == STEPPED)
        edit(ws, _row_of(ws, "Yearly dues increases") + 2)

    return apply


def _huge_increases_row(ws: Any, r: int) -> None:
    cell = ws.cell(_rows(ws)["Yearly dues increase (grown dues only)"], PLAN_FIRST_COL)
    cell.value = re.sub(rf"\${r}:", f"${HUGE_ROW}:", cell.value, count=1)


def _reversed_increases_rows(ws: Any, r: int) -> None:
    cell = ws.cell(_rows(ws)["Yearly dues increase (grown dues only)"], PLAN_FIRST_COL)
    cell.value = re.sub(rf"\${r}:", f"${r + 100}:", cell.value, count=1)


@pytest.mark.parametrize(
    ("edit", "message"),
    [
        (lambda ws, r: setattr(ws.cell(r, 5), "value", "lots"), "increase should be a number"),
        (lambda ws, r: setattr(ws.cell(r, 3), "value", 2030.5), "From should be a year"),
        (
            lambda ws, r: setattr(
                ws.cell(_rows(ws)["Yearly dues increase (grown dues only)"], PLAN_FIRST_COL + 2),
                "value",
                0.1,
            ),
            "was typed over",
        ),
        (
            lambda ws, r: setattr(
                ws.cell(_rows(ws)["Yearly dues increase (grown dues only)"], PLAN_FIRST_COL),
                "value",
                "=0.1",
            ),
            "has been changed",
        ),
        (_huge_increases_row, "has been changed"),
        (_reversed_increases_rows, "has been changed"),
        (lambda ws, r: ws.cell(_row_of(ws, "Charts") - 1, 5, 0.2), "outside the increases list"),
        (lambda ws, r: setattr(ws.cell(r + 1, 3), "value", 2029), "overlap"),
    ],
    ids=[
        "rate",
        "year",
        "typed over",
        "formula changed",
        "huge row",
        "reversed rows",
        "below the list",
        "overlap",
    ],
)
def test_damaged_yearly_increases_are_refused(edit: Any, message: str) -> None:
    with pytest.raises(WorkbookFormatError, match=message):
        read_workbook(_broken(_stepped(edit)))


def test_a_sheet_from_before_periods_reads_its_one_rate() -> None:
    def older(wb: openpyxl.Workbook) -> None:
        ws = wb["Dues only"]
        r = _rows(ws)["Yearly dues increase (grown dues only)"]
        ws.cell(r, 1).value = "Annual dues increase (grown dues only)"
        ws.cell(r, PLAN_FIRST_COL).value = 0.045
        for c in range(PLAN_FIRST_COL + 1, ws.max_column + 1):
            ws.cell(r, c).value = None  # the old sheet had one cell, no formulas

    again = read_workbook(_broken(older))
    dues = next(s for s in again.scenarios if s.name == "Dues only").dues
    assert dues.increases == (Increase(Decimal("0.045")),)


@pytest.mark.parametrize(
    ("sheet", "key", "advice"),
    [
        ("Dues only", "dues", "pin that year's dues"),
        ("Dues only", "end", "change the inputs it is calculated from"),
        ("Dues only", "target_balance", "change the inputs it is calculated from"),
        ("Dues only", "met", "change the inputs it is calculated from"),
        ("Hold then catch up", "sa", "change the inputs"),
    ],
)
def test_a_value_typed_over_a_formula_is_refused(sheet: str, key: str, advice: str) -> None:
    def edit(wb: openpyxl.Workbook) -> None:
        wb[sheet].cell(ROW[key], 5, 123)

    with pytest.raises(WorkbookFormatError, match=f"typed over.*{advice}"):
        read_workbook(_broken(edit))


def test_typed_dues_may_be_edited() -> None:
    project = read_workbook(_broken(lambda wb: wb["Hold then catch up"].cell(ROW["dues"], 5, 700)))
    hold = next(s for s in project.scenarios if s.name == "Hold then catch up")
    assert hold.dues.explicit[FACTS.start_year + 2] == 700


def test_changing_the_horizon_in_excel_is_refused() -> None:
    edit = _set(_plan_cell(PROJECT, "End year"), FACTS.end_year - 1)
    with pytest.raises(WorkbookFormatError, match="horizon can only be changed in the app"):
        read_workbook(_broken(edit))


@pytest.mark.parametrize(
    ("edit", "message"),
    [
        (
            lambda wb: wb["Dues only"].cell(ROW["sa"], 3, "=0"),
            "special assessment formula has been changed",
        ),
        (_relabel("Dues only", "Interest earned", "Interest"), "missing the row 'Interest earned'"),
    ],
)
def test_a_reshaped_scenario_sheet_is_refused(edit: Any, message: str) -> None:
    with pytest.raises(WorkbookFormatError, match=message):
        read_workbook(_broken(edit))


def test_assessments_round_trip_one_row_each() -> None:
    f = FACTS
    two = Scenario(
        "Two in one year",
        None,
        DuesPath(DuesMode.RATE, first_value=D(600), increases=(Increase(D("0.03")),)),
        assessments=(
            Assessment(f.start_year + 1, D(1500), "First half"),
            Assessment(f.start_year + 1, D(1500), "Second half"),
            Assessment(f.start_year + 2, D(0), "Placeholder"),
        ),
    )
    project = Project("Installments", f, (two,))
    assert read_workbook(export_workbook(project)) == project


def test_scenario_names_keep_their_spaces() -> None:
    padded = replace(DEMO.scenarios[0], name="  Padded  ", description=" lead")
    project = Project("Spaces", FACTS, (padded,))
    assert read_workbook(export_workbook(project)).scenarios[0] == padded


def test_a_scenario_named_notes_does_not_become_the_project_notes() -> None:
    project = Project("N", FACTS, (replace(DEMO.scenarios[0], name="Project notes"),))
    assert read_workbook(export_workbook(project)).notes == ""


# ---------------------------------------------------------------- review follow-ups


def test_sheet_names_never_end_in_an_apostrophe_and_fit_excels_utf16_limit() -> None:
    cut, emoji = sheet_names(["a" * 30 + "'b", "😀" * 20])
    assert cut == "a" * 30
    assert len(emoji.encode("utf-16-le")) // 2 <= 31


def test_method_sheet_lists_the_scenarios_and_notes() -> None:
    lines = [c.value for c in build_workbook(DEMO)["Method"]["A"] if c.value]
    assert all(any(str(line).startswith(s.name) for line in lines) for s in DEMO.scenarios)
    assert DEMO.notes in lines


def test_a_facts_source_note_sits_beside_it() -> None:
    wb = build_workbook(DEMO)
    note = _plan_cell(PROJECT, "Current dues per unit per month", SOURCE_COL)(wb)
    assert note.value == FACTS.sources["current_dues"]


@pytest.mark.parametrize(
    ("project", "names", "message"),
    [
        (DEMO, ["Nope"], "no scenario named 'Nope'"),
        (replace(DEMO, scenarios=(DEMO.scenarios[0], DEMO.scenarios[0])), None, "must be unique"),
        (
            replace(
                DEMO, scenarios=(replace(DEMO.scenarios[0], facts=replace(FACTS, end_year=10**9)),)
            ),
            None,
            "horizon",
        ),
        (replace(DEMO, scenarios=()), None, "no scenarios to export"),
    ],
)
def test_export_refuses_what_it_cannot_write(
    project: Project, names: list[str] | None, message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        build_workbook(project, scenario_names=names)


def test_suspiciously_compressed_files_are_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(reader, "MAX_RATIO", 1)
    with pytest.raises(WorkbookFormatError, match="compressed suspiciously well"):
        read_workbook(export_workbook(DEMO))


def test_oversized_sheets_are_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(reader, "MAX_ROWS", 10)
    with pytest.raises(WorkbookFormatError, match="far larger than an HOAForecaster export"):
        read_workbook(export_workbook(DEMO))


def test_a_damaged_package_gets_a_plain_message() -> None:
    out = BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("[Content_Types].xml", "<not a workbook")
    with pytest.raises(WorkbookFormatError, match="may be damaged or not an Excel file"):
        read_workbook(out.getvalue())


def _assessment_in(year: int) -> Any:
    def edit(wb: openpyxl.Workbook) -> None:
        wb["Dues only"].cell(ASSESS_FIRST_ROW, 3, year)
        wb["Dues only"].cell(ASSESS_FIRST_ROW, 4, 100)

    return edit


@pytest.mark.parametrize(
    ("edit", "message"),
    [
        (
            lambda wb: wb[EXPENSES].cell(_first_expense_row(wb[EXPENSES]), 3, -5),
            "the yearly expense 'Management, accounting and administration' cannot be negative",
        ),
        (lambda wb: wb["Dues only"].cell(ROW["pinned"], 3 + 20, 700), None),
        (_assessment_in(1999), "the 1999 assessment is outside"),
    ],
)
def test_imported_values_are_validated(edit: Any, message: str | None) -> None:
    data = _broken(edit)
    if message is None:  # a pin past the horizon's last column is outside the year header
        assert read_workbook(data).scenarios[0].dues.overrides == {}
        return
    with pytest.raises(WorkbookFormatError, match=message):
        read_workbook(data)


def test_stray_cells_are_tolerated() -> None:
    def edit(wb: openpyxl.Workbook) -> None:
        plan = wb[EXPENSES]
        ffb = _rows(plan)["Fully Funded Balance at start of year"]
        plan.cell(ffb, plan.max_column + 2, 5)  # no year above it – ignored
        plan.cell(ffb, 1).comment = Comment("Reserve study, 2026", "x")
        plan.cell(4, plan.max_column + 2, None)
        plan.cell(5, plan.max_column + 2, "stray")

    assert _facts_after(edit).sources["ffb"] == "Reserve study, 2026"


def test_a_new_row_gets_an_id_no_other_line_has() -> None:
    first = replace(FACTS.expense_lines[0], id="line-1")
    project = replace(DEMO, facts=replace(FACTS, expense_lines=(first, *FACTS.expense_lines[1:])))
    lines = _facts_after(_insert_expense(1, copy_formulas=True), project=project).expense_lines
    assert [line.id for line in lines[:2]] == ["line-1", "line-2"]


# ---------------------------------------------------------------- the worked-out FFB (4.2)

WORKED = "Worked out from useful lives"  # the demo's set worked out from lives


def _worked_project() -> Project:
    """The demo with its worked-out expense set loaded – the Expenses sheet works it out."""
    worked = next(e for e in DEMO.expense_sets if e.name == WORKED)
    return replace(DEMO, facts=with_expenses(FACTS, worked), expenses_from=WORKED)


def test_a_worked_out_fully_funded_balance_is_formulas_with_the_typed_figures_kept() -> None:
    project = _worked_project()
    wb = openpyxl.load_workbook(BytesIO(export_workbook(project)))
    ws = wb[EXPENSES]
    ffb = _rows(ws)["Fully Funded Balance at start of year"]
    assert ws.cell(ffb + 1, VALUE_COL).value == "this sheet's expenses' useful lives"
    assert str(ws.cell(ffb, VALUE_COL).value).startswith("=SUMPRODUCT(")
    assert ws.cell(ffb + 2, 1).value == "Reserve study's figures (kept, not used while worked out)"
    assert ws.cell(ffb + 2, VALUE_COL).value == int(project.facts.ffb[project.facts.start_year])
    typed = openpyxl.load_workbook(BytesIO(export_workbook(DEMO)))[EXPENSES]
    assert typed.cell(
        _rows(typed)["Fully Funded Balance at start of year"] + 1, VALUE_COL
    ).value == ("the reserve study's figures")


def _worked_ffb(edit: Any) -> Any:
    def apply(wb: openpyxl.Workbook) -> None:
        ws = wb[EXPENSES]
        edit(ws, _rows(ws)["Fully Funded Balance at start of year"])

    return apply


@pytest.mark.parametrize(
    ("edit", "message"),
    [
        (lambda ws, r: setattr(ws.cell(r + 1, VALUE_COL), "value", "guesswork"), "unrecognised"),
        (lambda ws, r: setattr(ws.cell(r + 1, 1), "value", None), "unrecognised"),
        (lambda ws, r: setattr(ws.cell(r + 2, 1), "value", None), "Reserve study's figures"),
        (lambda ws, r: setattr(ws.cell(r, VALUE_COL), "value", 5), "worked out from the expenses"),
    ],
    ids=["bad mode", "no mode", "no kept row", "typed over"],
)
def test_a_damaged_worked_out_fully_funded_balance_is_refused(edit: Any, message: str) -> None:
    with pytest.raises(WorkbookFormatError, match=message):
        read_workbook(_broken(_worked_ffb(edit), _worked_project()))


def test_a_workbook_from_before_the_mode_row_reads_as_the_studys_figures() -> None:
    def older(wb: openpyxl.Workbook) -> None:
        ws = wb[EXPENSES]
        r = _rows(ws)["Fully Funded Balance at start of year"] + 1
        ws.cell(r, 1).value = ws.cell(r, VALUE_COL).value = None  # v1.6 left this row blank

    facts = read_workbook(_broken(older)).facts
    assert not facts.ffb_from_lines
    assert facts.ffb == FACTS.ffb


def test_the_fully_funded_balance_is_not_called_the_studys_when_worked_out() -> None:
    wb = openpyxl.load_workbook(BytesIO(export_workbook(_worked_project())))
    assert PROJECT_FFB_HEADING in _rows(wb[EXPENSES])
    adopted = openpyxl.load_workbook(BytesIO(export_workbook(_varied_project())))
    assert "This scenario's Fully Funded Balance" in _rows(adopted["Worked out from lives"])
    for book in (wb, adopted):
        for ws in book.worksheets:
            for row in ws.iter_rows():
                for cell in row:
                    said = " ".join(
                        str(t) for t in (cell.value, cell.comment and cell.comment.text) if t
                    )
                    assert "reserve study's Fully Funded Balance" not in said, (ws.title, cell)


def test_a_workbook_with_the_older_fully_funded_balance_heading_still_reads() -> None:
    heading = "This scenario's Fully Funded Balance"
    # an expense in an adopted plan's own list worded like the newer heading – it must not stand
    # in for the older one
    project = _varied_project()
    plan = next(s for s in project.scenarios if s.name == "Adopted plan")
    assert plan.facts is not None
    first, *rest = plan.facts.expense_lines
    worded = replace(
        plan,
        facts=replace(plan.facts, expense_lines=(replace(first, description=heading), *rest)),
    )
    project = replace(
        project, scenarios=tuple(worded if s is plan else s for s in project.scenarios)
    )

    def older(wb: openpyxl.Workbook) -> None:
        ws = wb["Adopted plan"]
        r = min(c.row for c in ws["A"] if c.value == heading)  # the block's own heading
        ws.cell(r, 1).value = "This scenario's Fully Funded Balance (from the reserve study)"

    assert read_workbook(_broken(older, project)) == read_workbook(export_workbook(project))


def test_switching_the_mode_in_excel_is_read() -> None:
    def to_typed(ws: Any, r: int) -> None:
        ws.cell(r + 1, VALUE_COL).value = "the reserve study's figures"
        for c in range(VALUE_COL, ws.max_column + 1):
            ws.cell(r, c).value = ws.cell(r + 2, c).value  # the kept figures, typed back
        ws.cell(r + 2, 1).value = None

    project = _worked_project()
    facts = read_workbook(_broken(_worked_ffb(to_typed), project)).facts
    assert not facts.ffb_from_lines and facts.ffb == project.facts.ffb


def test_a_one_time_costs_useful_life_is_read_and_must_be_whole() -> None:
    def life(value: Any) -> Any:
        def edit(wb: openpyxl.Workbook) -> None:
            ws = wb[EXPENSES]
            first = _first_expense_row(ws)
            row = next(
                r
                for r in range(first, ws.max_row)
                if ws.cell(r, EXPENSE_COL["id"]).value == "boiler"
            )
            ws.cell(row, EXPENSE_COL["useful_life"]).value = value

        return edit

    facts = _facts_after(life(18))
    assert next(x for x in facts.expense_lines if x.id == "boiler").useful_life == 18
    with pytest.raises(WorkbookFormatError, match="useful life should be years"):
        read_workbook(_broken(life(2.5)))


def _before_v2(project: Project) -> Any:
    """The workbook as exported before v2.0 – no shared facts or Expenses sheet, and only the
    scenarios with facts of their own, Later and longer among them as an ordinary scenario (its
    adoption rows removed)."""

    def edit(wb: openpyxl.Workbook) -> None:
        wb.remove(wb[EXPENSES])
        _relabel(PROJECT, PROJECT_FACTS_HEADING, "")(wb)
        for s in project.scenarios:
            if s.facts is None:
                wb.remove(wb[s.name])
        ws = wb["Later and longer"]  # no adoption rows
        r = _rows(ws)["Adopted on"]
        ws.delete_rows(r, 3)

    return edit


def test_a_workbook_from_before_v2_has_each_scenarios_facts_on_its_sheet() -> None:
    """Exported before v2.0, every scenario carried its own facts below its charts – read as a
    schema 3 project and upgraded, the first scenario not adopted giving the project's (spec
    8.2)."""
    project = _varied_project()
    later = next(s for s in project.scenarios if s.name == "Later and longer")
    again = read_workbook(_broken(_before_v2(project), project))
    assert again.facts == later.facts
    first = again.scenarios[0]
    assert (first.name, first.facts, first.adoption) == ("Later and longer", None, None)
    assert all(s.facts is not None for s in again.scenarios[1:])  # adopted plans keep theirs
    # each scenario's own expenses kept as a set, as a project file's upgrade does (spec 8.2)
    assert again.expenses_from == "Expenses from Later and longer"
    # five scenarios, four different sets of expenses – Earlier plan has Later and longer's
    assert len(again.expense_sets) == 4


def test_a_scenario_named_expenses_in_a_workbook_from_before_v2_is_still_a_scenario() -> None:
    """Before v2.0 a scenario named Expenses had a Plan sheet of that name, and a workbook of
    that time has no project Expenses sheet, so the reader takes it as the scenario."""
    project = _varied_project()
    later = next(s for s in project.scenarios if s.name == "Later and longer")

    def renamed(wb: openpyxl.Workbook) -> None:
        _before_v2(project)(wb)
        ws = wb["Later and longer"]
        ws.title = EXPENSES
        ws["A1"] = EXPENSES  # the scenario's full name

    again = read_workbook(_broken(renamed, project))
    assert [s.name for s in again.scenarios] == [
        EXPENSES if s.name == "Later and longer" else s.name
        for s in project.scenarios
        if s.facts is not None
    ]
    first = again.scenarios[0]
    assert (first.facts, first.adoption, first.dues) == (None, None, later.dues)
    assert again.facts == later.facts  # the project's facts are still that scenario's
    assert again.expenses_from == "Expenses from Expenses"


def test_the_expenses_sheet_of_a_v2_workbook_is_never_a_scenario() -> None:
    """Since v2.0 the name is the project's Expenses sheet's, even when an expense on it is
    worded like a Plan sheet's label."""
    first, *rest = FACTS.expense_lines
    lines = (replace(first, description=PLAN_ROWS["mode"][1]), *rest)
    project = replace(DEMO, facts=replace(FACTS, expense_lines=lines))
    again = read_workbook(export_workbook(project))
    assert [s.name for s in again.scenarios] == [s.name for s in project.scenarios]
