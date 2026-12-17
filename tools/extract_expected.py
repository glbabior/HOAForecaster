"""Read expected results out of a recalculated workbook in the reference layout.

The workbook's cached values – computed by Excel or LibreOffice from its own
formulas, not by this app's engine – become the acceptance fixtures.

    python tools/extract_expected.py WORKBOOK.xlsx PROJECT.json OUT.json

Plan sheets are matched to the project's scenarios by name. Rows are matched by
label, so the extractor reads both the reference workbook and the demo
workbook. Years outside the project's horizon (a partial first year) are skipped.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

import openpyxl

# label prefix → engine field
PLAN_ROWS = [
    ("Dues per unit per month", "dues"),
    ("Special assessment per unit", "assessment_per_unit"),
    ("Total dues collected", "total_dues"),
    ("Operating expenses", "operating"),
    ("Reserve contribution from dues", "contribution"),
    ("Special assessment to reserves", "assessment"),
    ("Total collected from owners", "total_from_owners"),
    ("Interest earned", "interest"),
    ("Reserve expenses", "expenses"),
    ("Starting reserve balance", "starting_balance"),
    ("Ending reserve balance", "ending_balance"),
    ("Fully Funded Balance", "ffb_next"),
    ("Percent funded at year end", "percent_funded"),
    ("Below minimum cushion?", "low_flag"),
    ("Meets percent-funded target?", "target_met"),
    ("Needs owner vote?", "needs_vote"),
    ("Operating shortfall?", "operating_shortfall"),
    ("Owner cost – dues per unit per year", "owner_dues_year"),
    ("Owner cost – dues + assessment", "owner_cost_year"),
    ("Increase vs", "dues_increase_vs_current"),
    ("Cumulative owner cost", "cumulative_owner_cost"),
    ("Cumulative extra cost", "cumulative_extra"),
    ("Extra vs current dues", "extra_vs_current"),
    ("Target balance", "target_balance"),
]
FLAG_TRUE = {
    "low_flag": "LOW",
    "target_met": "yes",
    "needs_vote": "yes",
    "operating_shortfall": "yes",
}


# a year that meets a target of nothing says why – written only when it is not None, so a
# workbook without such a year gives the figures it always did
NOTHING_TO_FUND = {
    "yes – nothing to fund yet": "yet",
    "yes – nothing left to fund": "left",
    "yes – nothing to fund": "never",
}


def _num(value: Any) -> str:
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ValueError(f"expected a number, got {value!r}")
    return repr(value)


def _flag(key: str, value: Any) -> bool:
    # anything but the two expected words – an error value above all – must fail loudly
    allowed = {FLAG_TRUE[key]: True, "ok" if key == "low_flag" else "no": False}
    if value not in allowed:
        raise ValueError(f"{key} should be one of {sorted(allowed)}, found {value!r}")
    return allowed[value]


def _plan(ws: Any, years: range) -> dict[str, dict[str, Any]]:
    header = {ws.cell(4, c).value: c for c in range(2, ws.max_column + 1)}
    out: dict[str, dict[str, Any]] = {str(y): {} for y in years}
    for r in range(5, ws.max_row + 1):
        label = ws.cell(r, 1).value
        if not isinstance(label, str):
            continue
        if label.startswith("Charts – "):
            break  # the export's own inputs below its charts reuse some of these labels
        key = next((k for prefix, k in PLAN_ROWS if label.startswith(prefix)), None)
        if key is None:
            continue
        for y in years:
            v = ws.cell(r, header[y]).value
            if key == "target_met" and v in NOTHING_TO_FUND:
                out[str(y)] |= {"target_met": True, "nothing_to_fund": NOTHING_TO_FUND[v]}
            elif key in FLAG_TRUE:
                out[str(y)][key] = _flag(key, v)
            elif key == "percent_funded":
                out[str(y)][key] = _measure(v)  # a dash when next year's FFB is 0
            else:
                out[str(y)][key] = _num(v)
    return out


def _measure(value: Any) -> str | None:
    """A figure, or None for a dash – a scenario too short for the measure, or a percent
    funded of a year whose next Fully Funded Balance is 0."""
    return None if value == "–" else _num(value)


def _summary(ws: Any, plan_col: int, start: int, end: int) -> dict[str, Any]:
    out: dict[str, Any] = {}
    point: dict[int | str, str] = {start + 3: "y4", start + 8: "y9", end: "end"}
    # when the scenarios cover different years the labels count years of each projection
    point |= {"year 4": "y4", "year 9": "y9", "the projection": "end"}
    for r in range(5, ws.max_row + 1):
        label = ws.cell(r, 1).value
        if not isinstance(label, str) or label.startswith("Year-end"):
            break
        v = ws.cell(r, plan_col).value
        # a "start–end" range, else a single trailing year – never a dollar figure in the label
        span = re.search(r"\b((?:19|20)\d\d)–((?:19|20)\d\d)\b", label)
        single = re.search(r"\b((?:19|20)\d\d|year \d+|the projection)$", label)
        years: list[int | str] = (
            [int(y) for y in span.groups()]
            if span
            else [int(single[1]) if single[1].isdigit() else single[1]]
            if single
            else []
        )
        if label.startswith("Dues per unit per month"):
            at = years[0] if years else None
            key = "y1" if at in (start, "year 1") else None if at is None else point.get(at)
            if key is None:
                raise ValueError(f"unrecognised dues measure {label!r}")
            out[f"dues_{key}"] = _measure(v)
        elif label.startswith("Special assessments per unit"):
            out["total_assessments"] = _measure(v)
        elif label.startswith("Year of lowest"):
            out["lowest_balance_year"] = int(v)
        elif label.startswith("Lowest year-end"):
            out["lowest_balance"] = _measure(v)
        elif label.startswith("Years below minimum cushion"):
            out["low_years"] = int(v)
        elif label.startswith("Years needing an owner vote"):
            out["vote_years"] = int(v)
        elif label.startswith("Years with an operating shortfall"):
            out["shortfall_years"] = int(v)
        elif label.startswith("Reserve balance end of"):
            out[f"balance_{point[years[0]]}"] = _measure(v)
        elif label.startswith("Percent funded end of"):
            out[f"pf_{point[years[0]]}"] = _measure(v)
        elif label.startswith("First year percent-funded target"):
            out["first_target_year"] = v if isinstance(v, int | float) else None
        elif label.startswith("Owner outlay per unit"):
            first = "first" in label or (len(years) == 2 and years[1] != end)
            out["outlay_first5" if first else "outlay_total"] = _measure(v)
        elif label.startswith("Extra cost vs"):
            first = "first" in label or (len(years) == 2 and years[1] != end)
            out["extra_first4" if first else "extra_total"] = _measure(v)
        elif label.startswith("Average owner cost"):
            out["avg_owner_cost"] = _measure(v)
        elif label.startswith("Average extra cost"):
            out["avg_extra"] = _measure(v)
    if isinstance(out.get("first_target_year"), float):
        out["first_target_year"] = int(out["first_target_year"])
    return out


def _plan_sheet(wb: Any, name: str) -> Any:
    """The sheet named after the scenario, or – when the name had to be cleaned up to be a
    legal sheet name – the sheet whose title cell holds it."""
    if name in wb.sheetnames:
        return wb[name]
    for ws in wb.worksheets:
        if ws["A1"].value == name:
            return ws
    raise ValueError(f"no sheet for scenario {name!r}")


def _horizon(project: dict[str, Any], s: dict[str, Any]) -> tuple[int, int]:
    """A scenario's start and end year – an adopted plan's own facts or else the project's
    (schema 4), its own facts (schema 3), or in an older project file the baseline as the
    scenario saw it (an adopted plan's frozen copy, its own values)."""
    if s.get("facts") is not None:
        own = s["facts"]
    elif "facts" in project:
        own = project["facts"]
    else:
        frozen = (s.get("adoption") or {}).get("baseline")
        own = {**(frozen or project["baseline"]), **s.get("changes", {}).get("values", {})}
    return own["start_year"], own["end_year"]


def extract(workbook: Path, project: dict[str, Any]) -> dict[str, Any]:
    wb = openpyxl.load_workbook(workbook, data_only=True)
    compare = wb["Compare"]
    columns = {compare.cell(4, c).value: c for c in range(2, compare.max_column + 1)}
    scenarios = {}
    for s in project["scenarios"]:
        name = s["name"]
        start, end = _horizon(project, s)
        scenarios[name] = {
            "years": _plan(_plan_sheet(wb, name), range(start, end + 1)),
            "summary": _summary(compare, columns[name], start, end),
        }
    return {"workbook": workbook.name, "scenarios": scenarios}


def main() -> None:
    workbook, project_path, out_path = (Path(a) for a in sys.argv[1:4])
    project = json.loads(project_path.read_text(encoding="utf-8"))
    result = extract(workbook, project)
    out_path.write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {out_path}")


if __name__ == "__main__":
    main()
