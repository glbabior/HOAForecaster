"""Acceptance tests worked by hand (spec section 9, 10.2) – the examples of the 2.1 release math
audit and later ones. Every expected figure here was worked out from the spec before the code was
read, never taken from the engine, so a misreading shared by the engine and the workbook would
fail them."""

from __future__ import annotations

import json
from dataclasses import replace
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any

from hoa_engine import (
    Assessment,
    DuesMode,
    DuesPath,
    ExpenseLine,
    Facts,
    Frequency,
    Increase,
    Rounding,
    Scenario,
    ScenarioResult,
    expenses_of,
    project_from_dict,
    run,
    with_expenses,
)
from hoa_engine.dues import rebase_dues, resolve_dues
from hoa_engine.model import blank_facts
from hoa_engine.upgrade import upgrade_v3_project

D = Decimal
DEMO = Path(__file__).resolve().parents[2] / "demo" / "fixtures" / "project.json"


def cents(x: Decimal) -> Decimal:
    return x.quantize(D("0.01"), rounding=ROUND_HALF_UP)


def rate_path(first: str, *increases: Increase, pinned: dict[int, int] | None = None) -> DuesPath:
    overrides = {y: D(v) for y, v in (pinned or {}).items()}
    return DuesPath(DuesMode.RATE, first_value=D(first), increases=increases, overrides=overrides)


def by_year(result: ScenarioResult, field: str) -> list[Any]:
    return [getattr(y, field) for y in result.years]


# ---------------------------------------------------------------- 1. dues moved to a new start


def _example_b() -> tuple[Scenario, Facts]:
    """2026–2035, 900, +8% for 2027–2029, +3% from 2030, 2028 pinned at 1,000 and 2032 at
    1,200, whole dollars."""
    facts = replace(blank_facts(2026), end_year=2035)
    path = rate_path(
        "900",
        Increase(D("0.08"), 2027, 2029),
        Increase(D("0.03"), 2030, None),
        pinned={2028: 1000, 2032: 1200},
    )
    return Scenario("B", facts, path), facts


def test_dues_moved_to_a_later_start_carry_on_from_what_was_charged() -> None:
    plan, old = _example_b()
    assert list(resolve_dues(plan, range(2026, 2036)).values()) == [
        D(v) for v in (900, 972, 1000, 1080, 1112, 1146, 1200, 1236, 1273, 1311)
    ]
    # moved to 2029 – the 2027–2029 increase and the 2028 pin are over, every figure the same
    to_2029 = rebase_dues(plan, old, 2029)
    assert to_2029.dues.first_value == 1080
    assert to_2029.dues.increases == (Increase(D("0.03"), 2030, None),)
    assert to_2029.dues.overrides == {2032: D(1200)}
    assert list(resolve_dues(to_2029, range(2029, 2036)).values()) == [
        D(v) for v in (1080, 1112, 1146, 1200, 1236, 1273, 1311)
    ]
    # moved to 2030 – it restarts from the rounded 1,112, so 2031 is 1,112 × 1.03 = 1,145.36,
    # charged as 1,145, a dollar under the 1,146 grown from 1,112.40 (spec 5, December 3, 2026)
    to_2030 = rebase_dues(plan, old, 2030)
    assert to_2030.dues.first_value == 1112
    assert to_2030.dues.increases == (Increase(D("0.03")),)
    assert resolve_dues(to_2030, range(2030, 2032))[2031] == 1145
    # a start outside the old horizon leaves the dues as they were
    assert rebase_dues(plan, old, 2036) is plan
    assert rebase_dues(plan, old, 2025) is plan
    # without rounding the cents carry on exactly
    exact = replace(plan, rounding=Rounding.NONE)
    moved = rebase_dues(exact, old, 2030)
    assert moved.dues.first_value == D("1112.40")
    assert resolve_dues(moved, range(2030, 2032))[2031] == D("1145.772")


# ---------------------------------------------------------------- 2. an expense set moved


def _set_facts(start: int, end: int, reserve_rate: str, ffb: dict[int, int]) -> Facts:
    return Facts(
        start_year=start,
        end_year=end,
        starting_balance=D(100000),
        expense_lines=(),
        expense_inflation=D(reserve_rate),
        expense_base_year=start - 1,
        ffb={y: D(v) for y, v in ffb.items()},
        operating_inflation=D("0.03"),
        interest_rate=D("0.02"),
        units=20,
        current_dues=D(500),
        cushion=D(0),
        target=D("0.7"),
    )


def _example_c_set() -> Facts:
    """Saved from 2027–2031 at 4% – utilities $1,000 a month with no first year, a roof of
    $50,000 in 2026 dollars due 2029, a typed Fully Funded Balance of 7,000 … 12,000."""
    saved = _set_facts(2027, 2031, "0.04", {2027 + i: 7000 + 1000 * i for i in range(6)})
    lines = (
        ExpenseLine(None, D(1000), "Utilities", frequency=Frequency.MONTHLY, id="utilities"),
        ExpenseLine(2029, D(50000), "Roof", id="roof"),
    )
    return replace(saved, expense_lines=lines, expense_base_year=2026)


def test_an_expense_set_gives_the_same_operating_costs_after_the_start_year_moves() -> None:
    """Loaded into 2029–2033 at 5% reserve inflation, with typed figures of its own for 2029,
    2033 and 2034 (spec 4.3)."""
    saved = expenses_of(_example_c_set(), "Study")
    project = _set_facts(2029, 2033, "0.05", {2029: 999, 2033: 7, 2034: 8})
    loaded = with_expenses(project, saved)
    # the set's years over the project's, the project's 2033 and 2034 kept
    assert loaded.ffb == {y: D(v) for y, v in {
        2027: 7000, 2028: 8000, 2029: 9000, 2030: 10000, 2031: 11000, 2032: 12000,
        2033: 7, 2034: 8,
    }.items()}  # fmt: skip
    result = run(Scenario("S", loaded, rate_path("500", Increase(D(0)))))
    # utilities priced from 2027, the start year when the set was saved – 12,000 × 1.03² …
    assert by_year(result, "operating") == [
        D("12730.8"), D("13112.724"), D("13506.10572"), D("13911.2888916"),
        D("14328.627558348"),
    ]  # fmt: skip
    # the roof at the project's 5%, not the 4% the set was saved at – 50,000 × 1.05³
    assert result.years[0].expenses == D("57881.25")
    assert by_year(result, "ffb_next") == [D(v) for v in (10000, 11000, 12000, 7, 8)]


def test_an_expense_set_loaded_into_an_earlier_start_leaves_its_years_as_they_were() -> None:
    # spec 4.3 (December 3, 2026) – the figures are not changed; naming such lines on the load
    # screen is planned, not built
    saved = expenses_of(_example_c_set(), "Study")
    project = _set_facts(2025, 2029, "0.05", {y: 9000 for y in range(2025, 2031)})
    result = run(Scenario("S", with_expenses(project, saved), rate_path("500", Increase(D(0)))))
    assert by_year(result, "operating") == [D(0), D(0), D(12000), D(12360), D("12730.8")]


# ---------------------------------------------------------------- 3. the schema 3 upgrade


def test_the_upgrade_carries_an_earlier_scenarios_dues_on_and_keeps_both_sets() -> None:
    """Scenarios A (2027–2036, 936, +4%) and B (2026–2035, 900, +4%) on otherwise the same
    facts, with a monthly line that has no first year (spec 8.2, and 5 for the dues)."""
    utilities = ExpenseLine(None, D(1000), "Utilities", frequency=Frequency.MONTHLY, id="utilities")
    shared = replace(
        blank_facts(2027),
        end_year=2036,
        starting_balance=D(100000),
        expense_lines=(utilities,),
        expense_base_year=2025,
        ffb={y: D(50000) for y in range(2026, 2038)},
        units=24,
        current_dues=D(900),
    )
    a = Scenario("A", shared, rate_path("936", Increase(D("0.04"))))
    b = Scenario(
        "B", replace(shared, start_year=2026, end_year=2035), rate_path("900", Increase(D("0.04")))
    )
    project, report = upgrade_v3_project("P", "", (a, b))
    assert project.facts == shared
    moved = project.runnable(project.scenarios[1])
    # 900 × 1.04 = 936 charged in 2027, now B's first-year value
    assert moved.dues.first_value == 936
    assert by_year(run(moved), "dues") == [
        D(v) for v in (936, 973, 1012, 1053, 1095, 1139, 1184, 1232, 1281, 1332)
    ]
    # each set holds its utilities from the year its scenario started
    assert [(s.name, s.expense_lines[0].year) for s in project.expense_sets] == [
        ("Expenses from A", 2027),
        ("Expenses from B", 2026),
    ]
    assert project.expenses_from == "Expenses from A"
    assert report == [
        "B – its years – its figures change – it now matches A exactly – its expenses are saved"
        " as the set 'Expenses from B'; loading it does not bring back its other facts"
    ]


# ---------------------------------------------------------------- 4. every frequency


def test_all_four_frequencies_with_a_worked_out_fully_funded_balance() -> None:
    """2027–2031, 10 units, $100,000, 2% interest, 3% operating and 4% reserve inflation from
    2026 – utilities $1,000 a month, insurance $6,000 a year from 2029 at its own 10%, a roof of
    $50,000 due 2029 lasting 20 years, painting every 2 years 2028–2030 at $10,000 in 2028's
    dollars; dues 300 rising 5%, a $1,000 assessment in 2030 (spec 4.1, 4.2 and 6)."""
    lines = (
        ExpenseLine(None, D(1000), "Utilities", frequency=Frequency.MONTHLY, id="utilities"),
        ExpenseLine(
            2029, D(6000), "Insurance", frequency=Frequency.YEARLY, inflation=D("0.10"), id="ins"
        ),
        ExpenseLine(2029, D(50000), "Roof", useful_life=20, id="roof"),
        ExpenseLine(
            2028,
            D(10000),
            "Painting",
            nominal=True,
            frequency=Frequency.EVERY,
            interval=2,
            end_year=2030,
            id="painting",
        ),
    )
    facts = replace(
        _set_facts(2027, 2031, "0.04", {}),
        expense_lines=lines,
        expense_base_year=2026,
        units=10,
        current_dues=D(300),
        ffb_from_lines=True,
    )
    plan = Scenario(
        "A",
        facts,
        rate_path("300", Increase(D("0.05"))),
        assessments=(Assessment(2030, D(1000)),),
    )
    result = run(plan)
    assert by_year(result, "dues") == [D(v) for v in (300, 315, 331, 347, 365)]
    assert {y: cents(v) for y, v in result.ffb.items()} == {
        2027: D("51607.69"), 2028: D("61376.00"), 2029: D("61443.20"),
        2030: D("13740.65"), 2031: D("6083.26"), 2032: D("9489.89"),
    }  # fmt: skip
    assert [cents(x) for x in by_year(result, "ending_balance")] == [
        D("126000.00"), D("143960.00"), D("111585.20"), D("134928.18"), D("160660.64"),
    ]  # fmt: skip
    assert [x.quantize(D("0.0001")) for x in by_year(result, "percent_funded")] == [
        D("2.0529"), D("2.3430"), D("8.1208"), D("22.1802"), D("16.9297"),
    ]  # fmt: skip
    # the $10,000 assessment is over 5% of 2030's $41,640 dues; no rise reaches 20%
    assert [y.year for y in result.years if y.needs_vote] == [2030]


# ---------------------------------------------------------------- 5. edge cases over 30 years


def test_edge_cases_over_thirty_years() -> None:
    """2027–2056, 2 units, $1,000, 5% interest; a $24,000 yearly line at 0%; reserve inflation
    10% from 2030 – $1,100 due 2027 (before the base year), $5,000 in 2028's dollars and $100 in
    2056's; typed dues 1,000, 0, 1,000, 1,200, then 1,440.01; a Fully Funded Balance of 50,000
    but 0 in 2028 and 2057; a 50% target."""
    lines = (
        ExpenseLine(
            None, D(24000), "Operating", frequency=Frequency.YEARLY, inflation=D(0), id="op"
        ),
        ExpenseLine(2027, D(1100), "Gate", id="gate"),
        ExpenseLine(2028, D(5000), "Study", nominal=True, id="study"),
        ExpenseLine(2056, D(100), "Sign", nominal=True, id="sign"),
    )
    ffb = {y: 0 if y in (2028, 2057) else 50000 for y in range(2027, 2058)}
    facts = replace(
        _set_facts(2027, 2056, "0.10", ffb),
        starting_balance=D(1000),
        expense_lines=lines,
        expense_base_year=2030,
        interest_rate=D("0.05"),
        units=2,
        current_dues=D(1000),
        target=D("0.5"),
    )
    typed = {2027: D(1000), 2028: D(0), 2029: D(1000), 2030: D(1200)}
    typed |= {y: D("1440.01") for y in range(2031, 2057)}
    result = run(Scenario("F", facts, DuesPath(DuesMode.EXPLICIT, explicit=typed)))
    first5 = result.years[:5]
    # 2027 – 1,000 + 50 interest − 1,100 ÷ 1.1³ (826.45); 2028 – no dues, so a shortfall
    assert [cents(y.ending_balance) for y in first5] == [
        D("223.55"), D("-4765.27"), D("-4765.27"), D("34.73"), D("10596.71"),
    ]  # fmt: skip
    # no interest while the balance is negative (2029 and 2030 start below zero)
    assert [cents(y.interest) for y in first5] == [
        D("50.00"), D("11.18"), D(0), D(0), D("1.74"),
    ]  # fmt: skip
    # 1,000 → 1,200 is exactly the 20% limit; 1,440.01 is over it; after $0 no jump is measured
    assert [y.year for y in result.years if y.needs_vote] == [2031]
    assert [y.year for y in result.years if y.operating_shortfall] == [2028]
    assert result.years[-1].expenses == 100
    s = result.summary
    # 2027 meets its target of 0 (half of 2028's 0) with $223.55 (Gregory, December 12, 2026),
    # but a year with nothing to fund is never the first year met (Gregory, December 13) – 2032
    # ends at 10,596.71 + 529.84 interest + 10,560.24 = 21,686.79, under the 25,000 target
    # balance, 2033 at 21,686.79 + 1,084.34 + 10,560.24 = 33,331.37, which meets it; 2056 has no
    # percent funded, 2057's Fully Funded Balance being 0
    assert result.years[0].target_met
    assert s.first_target_year == 2033
    assert s.pf_end is None
    assert [y.year for y in result.years if y.percent_funded is None] == [2027, 2056]
    assert result.years[-1].target_met  # a balance not below zero meets half of 2057's 0
    assert s.low_years == 2
    assert s.vote_years == 1
    assert s.shortfall_years == 1
    # 12 × (1,000 + 0 + 1,000 + 1,200 + 1,440.01); 12 × (0 − 1,000 + 0 + 200)
    assert s.outlay_first5 == D("55680.12")
    assert s.extra_first4 == -9600


# ---------------------------------------------------------------- 6. the quick check's run


def test_the_quick_checks_figures_on_the_demo_project() -> None:
    """$650 a month rising 4.5%, a $2,000 assessment per unit in the start year – the scenario
    the Quick check screen sends (`quickScenario`, checked in the screens' tests), run on the
    demo project's facts."""
    project = project_from_dict(json.loads(DEMO.read_text(encoding="utf-8")))
    start = project.facts.start_year
    # the figures below rest on these
    assert (start, project.facts.units, project.facts.interest_rate) == (2027, 24, D("0.015"))
    path = rate_path("650", Increase(D("0.045")))
    without = Scenario("Quick", None, path)
    quick = replace(without, assessments=(Assessment(start, D(2000)),))
    result = run(project.runnable(quick))
    assert by_year(result, "dues")[:5] == [D(v) for v in (650, 679, 710, 742, 775)]
    assert by_year(result, "assessment_per_unit")[:2] == [D(2000), D(0)]
    plain = run(project.runnable(without))
    gained = [
        q.ending_balance - p.ending_balance
        for q, p in zip(result.years[:2], plain.years[:2], strict=True)
    ]
    # $2,000 × 24 units in 2027, and 1.5% interest on it in 2028
    assert gained == [D(48000), D(48720)]


# ---------------------------------------------------------------- 7. a year with nothing to fund
# from the math audit of December 12, 2026 – a year whose next Fully Funded Balance is 0 has no
# percent funded and meets its target of 0 unless its balance is negative (spec 6)


def test_zero_fully_funded_balance_years_with_a_negative_balance() -> None:
    """2030–2034, $1,000, 2% interest, 10 units at $100 typed, 0% reserve inflation, a 70%
    target, a $5,000 cushion; a $30,000 roof in 2032 and $50,000 paving in 2033; a Fully Funded
    Balance of 0, 50,000, 40,000, 0 and 0 for 2031–2035."""
    facts = replace(
        _set_facts(2030, 2034, "0", {2030: 0, 2031: 0, 2032: 50000, 2033: 40000, 2034: 0, 2035: 0}),
        starting_balance=D(1000),
        units=10,
        current_dues=D(100),
        cushion=D(5000),
        expense_lines=(
            ExpenseLine(2032, D(30000), "Roof", id="roof"),
            ExpenseLine(2033, D(50000), "Paving", id="paving"),
        ),
    )
    dues = DuesPath(DuesMode.EXPLICIT, explicit={y: D(100) for y in range(2030, 2035)})
    result = run(Scenario("A", facts, dues))
    assert [cents(x) for x in by_year(result, "ending_balance")] == [
        D("13020.00"), D("25280.40"), D("7786.01"), D("-30058.27"), D("-18058.27"),
    ]  # fmt: skip
    assert by_year(result, "percent_funded") == [None, D("0.505608"), D("0.1946502"), None, None]
    assert by_year(result, "target_balance") == [0, 35000, 28000, 0, 0]
    assert by_year(result, "target_met") == [True, False, False, False, False]
    s = result.summary
    # 2030 meets its target of 0, but nothing is to be funded – not the first year met
    assert (s.first_target_year, s.pf_y4, s.pf_end, s.low_years) == (None, None, None, 2)
    assert (cents(s.lowest_balance), s.lowest_balance_year) == (D("-30058.27"), 2033)


def test_a_worked_out_fully_funded_balance_that_retires() -> None:
    """2030–2035, $2,000, 2% interest, 4 units at $50, 3% reserve inflation from 2030; paint
    every 3 years from 2033, last in 2033, $9,000 – not in service in 2030, retired after 2033."""
    paint = ExpenseLine(
        2033, D(9000), "Paint", frequency=Frequency.EVERY, interval=3, end_year=2033, id="paint"
    )
    facts = replace(
        _set_facts(2030, 2035, "0.03", {}),
        starting_balance=D(2000),
        units=4,
        current_dues=D(50),
        expense_base_year=2030,
        expense_lines=(paint,),
        ffb_from_lines=True,
    )
    dues = DuesPath(DuesMode.EXPLICIT, explicit={y: D(50) for y in range(2030, 2036)})
    result = run(Scenario("B", facts, dues))
    assert {y: cents(v) for y, v in result.ffb.items()} == {
        2030: 0, 2031: D("3090.00"), 2032: D("6365.40"), 2033: D("9834.54"),
        2034: 0, 2035: 0, 2036: 0,
    }  # fmt: skip
    assert [cents(x) for x in by_year(result, "ending_balance")] == [
        D("4440.00"), D("6928.80"), D("9467.38"), D("2222.18"), D("4666.62"), D("7159.96"),
    ]  # fmt: skip
    assert [y.year for y in result.years if y.percent_funded is None] == [2033, 2034, 2035]
    assert all(by_year(result, "target_met"))
    assert (result.summary.first_target_year, result.summary.pf_end) == (2030, None)


def test_a_balance_exactly_at_the_target_balance_meets_it() -> None:
    """A Fully Funded Balance of $10,000 and a 70% target – $7,000 meets it, $6,999.99 does not;
    no interest, dues or expenses, so the balance stays as it starts."""
    facts = replace(
        _set_facts(2030, 2034, "0", {y: 10000 for y in range(2030, 2036)}),
        interest_rate=D(0),
    )
    dues = DuesPath(DuesMode.EXPLICIT, explicit={y: D(0) for y in range(2030, 2035)})
    at = run(Scenario("C", replace(facts, starting_balance=D(7000)), dues)).years[0]
    assert (at.percent_funded, at.target_balance, at.target_met) == (D("0.7"), 7000, True)
    below = run(Scenario("C", replace(facts, starting_balance=D("6999.99")), dues)).years[0]
    assert (below.percent_funded, below.target_met) == (D("0.699999"), False)


def test_years_with_nothing_to_fund_are_never_the_first_year_met() -> None:
    """2027–2031, a $10,000 balance that never moves, a 70% target, a Fully Funded Balance of
    0 for 2028 and 2029 – 2027 and 2028 meet a target of nothing and are skipped; 2029 needs
    $35,000 (Gregory, December 13, 2026)."""
    ffb = {2027: 50000, 2028: 0, 2029: 0, 2030: 50000, 2031: 50000, 2032: 50000}
    facts = replace(_set_facts(2027, 2031, "0", ffb), starting_balance=D(10000), interest_rate=D(0))
    dues = DuesPath(DuesMode.EXPLICIT, explicit={y: D(0) for y in range(2027, 2032)})
    result = run(Scenario("A", facts, dues))
    assert by_year(result, "target_met") == [True, True, False, False, False]
    assert result.summary.first_target_year is None
    richer = run(Scenario("A", replace(facts, starting_balance=D(40000)), dues))
    assert richer.summary.first_target_year == 2029


def test_an_adopted_plans_own_fully_funded_balance_decides_its_first_year_met() -> None:
    """The demo's adopted plan, run on its frozen facts with one Fully Funded Balance year set
    to 0 – the year before it meets a target of nothing and is skipped."""
    project = project_from_dict(json.loads(DEMO.read_text(encoding="utf-8")))
    plan = next(s for s in project.scenarios if s.adoption is not None)
    assert plan.facts is not None
    for zero, met, first in (
        (2030, [False, False, True, True, False], 2030),
        (2028, [True, False, True, True, False], 2029),
    ):
        frozen = replace(plan.facts, ffb=dict(plan.facts.ffb) | {zero: D(0)})
        result = run(replace(plan, facts=frozen))
        assert by_year(result, "target_met")[:5] == met
        assert result.summary.first_target_year == first


# ---------------------------------------------------------------- 8. why such a year meets it
# from the math audit of December 17, 2026 – a year that meets a target of nothing says whether
# another year of the projection has something to fund: later ("yet"), else earlier ("left"),
# else none ("never") – judged by each year's next Fully Funded Balance (spec 6)


def _reasons_facts(ffb_next: list[int], interest: str = "0") -> Facts:
    """2027–2031, $50,000, 10 units at $100 a month typed, no operating costs, a 70% target –
    `ffb_next` is each year's next Fully Funded Balance, 2028's to 2032's."""
    ffb = {2027: 100000} | {2028 + i: v for i, v in enumerate(ffb_next)}
    return replace(
        _set_facts(2027, 2031, "0", ffb),
        starting_balance=D(50000),
        interest_rate=D(interest),
        units=10,
        current_dues=D(100),
    )


_HUNDRED = DuesPath(DuesMode.EXPLICIT, explicit={y: D(100) for y in range(2027, 2032)})


def test_a_year_met_with_nothing_to_fund_says_whether_any_comes_later_or_came_before() -> None:
    """Case A: next Fully Funded Balances 0, 100,000, 100,000, 0, 0 – the balance grows by
    $12,000 a year from $50,000, so every year meets its target; case D2: only the last year
    has something to fund."""
    x = 100000
    result = run(Scenario("A", _reasons_facts([0, x, x, 0, 0]), _HUNDRED))
    assert by_year(result, "ending_balance") == [62000, 74000, 86000, 98000, 110000]
    assert all(by_year(result, "target_met"))
    assert by_year(result, "nothing_to_fund") == ["yet", None, None, "left", "left"]
    assert result.summary.first_target_year == 2028
    last = run(Scenario("D2", _reasons_facts([0, 0, 0, 0, x]), _HUNDRED))
    assert by_year(last, "nothing_to_fund") == ["yet", "yet", "yet", "yet", None]
    assert last.summary.first_target_year == 2031


def test_a_year_with_nothing_to_fund_and_a_negative_balance_gives_no_reason() -> None:
    """Case C: next Fully Funded Balances 0, 0, 50,000, 0, 0, 2% interest and a $70,000 roof in
    2027 – 2027 ends at −7,000, so it does not meet even a target of nothing."""
    facts = replace(
        _reasons_facts([0, 0, 50000, 0, 0], "0.02"),
        expense_lines=(ExpenseLine(2027, D(70000), "Roof", id="roof"),),
    )
    result = run(Scenario("C", facts, _HUNDRED))
    assert [cents(x) for x in by_year(result, "ending_balance")] == [
        D("-7000.00"), D("5000.00"), D("17100.00"), D("29442.00"), D("42030.84"),
    ]  # fmt: skip
    assert by_year(result, "target_met") == [False, True, False, True, True]
    assert by_year(result, "nothing_to_fund") == [None, "yet", None, "left", "left"]
    assert result.summary.first_target_year is None


def test_a_component_retired_in_the_first_year_leaves_nothing_left_to_fund() -> None:
    """Case B2: a Fully Funded Balance of 100,000 at the start of 2027 and 0 from 2028 on – the
    only component retires during the first year, so every year meets a target of nothing,
    with something to fund only before it (Gregory, December 17, 2026, "B")."""
    result = run(Scenario("B2", _reasons_facts([0, 0, 0, 0, 0]), _HUNDRED))
    assert by_year(result, "ending_balance") == [62000, 74000, 86000, 98000, 110000]
    assert by_year(result, "nothing_to_fund") == ["left"] * 5
    assert result.summary.first_target_year is None
    # with nothing at the start either, nothing was ever to fund
    never = replace(_reasons_facts([0, 0, 0, 0, 0]), ffb={y: D(0) for y in range(2027, 2033)})
    assert by_year(run(Scenario("B2", never, _HUNDRED)), "nothing_to_fund") == ["never"] * 5


def test_only_the_start_years_own_balance_and_the_projections_years_count() -> None:
    """Cases G, H and I of the math audit of December 17, 2026, on case A's facts – G: 0 at the
    start and 40,000 for 2029 only; H: 100,000 at the start and 50,000 for 2031; I: a kept
    figure of 100,000 for 2026, before the projection, and 0 for every year of it."""
    g = replace(_reasons_facts([0, 40000, 0, 0, 0]), ffb={y: D(0) for y in range(2027, 2033)})
    g = replace(g, ffb={**g.ffb, 2029: D(40000)})
    result = run(Scenario("G", g, _HUNDRED))
    assert by_year(result, "nothing_to_fund") == ["yet", None, "left", "left", "left"]
    assert result.summary.first_target_year == 2028  # 74,000 against 28,000
    h = run(Scenario("H", _reasons_facts([0, 0, 0, 50000, 0]), _HUNDRED))
    assert by_year(h, "nothing_to_fund") == ["yet", "yet", "yet", None, "left"]
    assert h.summary.first_target_year == 2030  # 98,000 against 35,000
    kept = {y: D(0) for y in range(2027, 2033)} | {2026: D(100000)}
    i = run(Scenario("I", replace(_reasons_facts([0] * 5), ffb=kept), _HUNDRED))
    assert by_year(i, "nothing_to_fund") == ["never"] * 5
