"""The local HTTP API (spec sections 7, 8 and the security review's server rules)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import typing
from collections.abc import Iterator
from dataclasses import replace
from decimal import Decimal
from io import BytesIO
from pathlib import Path
from typing import Any

import openpyxl
import pytest
from fastapi import FastAPI
from fastapi.routing import APIRoute
from fastapi.telemetry._api import TelemetryConfig
from fastapi.testclient import TestClient
from opentelemetry import _logs, metrics, propagate, trace
from opentelemetry.context import Context

from hoa_app import api as api_module
from hoa_app import clear_telemetry_settings
from hoa_app.api import STOP_HEADER, TOKEN_HEADER, TOKEN_PLACEHOLDER, create_app
from hoa_engine import project_from_dict, project_to_dict, run
from hoa_store.store import ProjectStore
from hoa_workbook.charts import shared_grid
from hoa_workbook.export import export_workbook

DEMO_FILE = Path(__file__).resolve().parents[2] / "demo" / "fixtures" / "project.json"
DEMO_RAW = json.loads(DEMO_FILE.read_text(encoding="utf-8"))
DEMO = project_from_dict(DEMO_RAW)
TOKEN = "test-token"


@pytest.fixture
def store(tmp_path: Path) -> ProjectStore:
    return ProjectStore(tmp_path / "data")


@pytest.fixture
def static(tmp_path: Path) -> Path:
    web = tmp_path / "dist"
    (web / "assets").mkdir(parents=True)
    (web / "index.html").write_text(
        f'<meta name="hoa-token" content="{TOKEN_PLACEHOLDER}"><div id="root"></div>',
        encoding="utf-8",
    )
    (web / "assets" / "app.js").write_text("console.log(1)", encoding="utf-8")
    return web


@pytest.fixture
def client(store: ProjectStore, static: Path) -> TestClient:
    app = create_app(store, TOKEN, static)
    return TestClient(app, base_url="http://127.0.0.1:8765", headers={TOKEN_HEADER: TOKEN})


@pytest.fixture
def demo_id(client: TestClient) -> str:
    response = client.post("/api/projects", json={"project": DEMO_RAW})
    assert response.status_code == 201
    return str(response.json()["id"])


# ---------------------------------------------------------------- protection


PLAIN = pytest.mark.parametrize("plain", [True, False], ids=["plain-fastapi", "this-app"])


@PLAIN
def test_telemetry_cannot_be_turned_on_from_the_environment(
    plain: bool,
    store: ProjectStore,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    for name in [n for n in os.environ if n.startswith("OTEL_")]:
        monkeypatch.delenv(name)
    exporter = "opentelemetry.exporter.otlp.proto.http._log_exporter"
    monkeypatch.setitem(sys.modules, exporter, None)  # cannot be imported, even if installed
    monkeypatch.setenv("FASTAPI_OTEL_AUTO_CONFIGURE", "true")
    monkeypatch.setenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://127.0.0.1:9")
    app = FastAPI() if plain else create_app(store, TOKEN, None)
    with TestClient(app, base_url="http://127.0.0.1:8765", headers={TOKEN_HEADER: TOKEN}) as c:
        assert c.get("/api/projects").status_code == (404 if plain else 200)
    # with no exporter to import, an attempt to set it up leaves a warning
    warned = any("telemetry configuration failed" in r.getMessage() for r in caplog.records)
    settings = (app._telemetry["auto_configure"], app._telemetry["operation_spans"])
    assert (warned, *settings) == (plain, plain, plain)


def test_every_telemetry_switch_fastapi_has_is_off(store: ProjectStore) -> None:
    # read from FastAPI itself, so a switch a later version adds – on by default – fails here
    switches = [k for k, v in typing.get_type_hints(TelemetryConfig).items() if v is bool]
    assert "tracing" in switches
    app = create_app(store, TOKEN, None)
    assert {k: app._telemetry[k] for k in switches} == dict.fromkeys(switches, False)


def test_opentelemetry_settings_in_the_environment_never_stop_the_app_starting() -> None:
    # OpenTelemetry reads OTEL_PROPAGATORS when FastAPI is imported, and refuses one that is
    # not installed – the app clears every OTEL_ setting before that
    env = {
        **os.environ,
        "OTEL_PROPAGATORS": "b3",
        "OTEL_PYTHON_CONTEXT": "nowhere",
        "OTEL_PYTHON_TRACER_PROVIDER": "nowhere",
        "FASTAPI_OTEL_AUTO_CONFIGURE": "true",
    }
    check = "import os, hoa_app.api; assert not [n for n in os.environ if n.startswith('OTEL_')]"
    done = subprocess.run(
        [sys.executable, "-I", "-c", check], env=env, capture_output=True, text=True, timeout=60
    )
    assert done.returncode == 0, done.stderr
    settings = {"OTEL_SERVICE_NAME": "x", "otel_traces_exporter": "otlp", "PATH": "here"}
    clear_telemetry_settings(settings)
    assert settings == {"PATH": "here"}


class Tracing(trace.TracerProvider):
    """Somebody else's tracing set-up, which notes being asked for a tracer – as Metering and
    Logging below do for theirs."""

    def __init__(self, asked: set[str]) -> None:
        self.asked = asked

    def get_tracer(self, *args: Any, **kwargs: Any) -> trace.Tracer:
        self.asked.add("traces")
        return trace.NoOpTracer()


class Metering(metrics.MeterProvider):
    def __init__(self, asked: set[str]) -> None:
        self.asked = asked

    def get_meter(self, *args: Any, **kwargs: Any) -> metrics.Meter:
        self.asked.add("metrics")
        return metrics.NoOpMeter("test")


class Logging(_logs.LoggerProvider):
    def __init__(self, asked: set[str]) -> None:
        self.asked = asked

    def get_logger(self, *args: Any, **kwargs: Any) -> _logs.Logger:
        self.asked.add("logs")
        return _logs.NoOpLogger("test")


@PLAIN
def test_requests_leave_no_telemetry_even_where_it_is_set_up(
    plain: bool, store: ProjectStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Traces record whole addresses and logs carry exception messages; reading trace headers
    runs a parser that had a denial of service (CVE-2026-126360)."""
    asked: set[str] = set()

    def recorded(*args: Any, **kwargs: Any) -> Context:
        asked.add("trace headers")
        return Context()  # not the real one – it depends on OTEL_PROPAGATORS at import

    monkeypatch.setattr(trace, "get_tracer_provider", lambda: Tracing(asked))
    monkeypatch.setattr(metrics, "get_meter_provider", lambda: Metering(asked))
    monkeypatch.setattr(_logs, "get_logger_provider", lambda: Logging(asked))
    # FastAPI asks for its logger here, which would look the provider up again for itself
    monkeypatch.setattr(_logs, "get_logger", Logging(asked).get_logger)
    monkeypatch.setattr(propagate, "extract", recorded)
    app = FastAPI() if plain else create_app(store, TOKEN, None)
    client = TestClient(app, base_url="http://127.0.0.1:8765", headers={TOKEN_HEADER: TOKEN})
    status = client.get("/api/projects", headers={"traceparent": "00-x"}).status_code
    assert status == (404 if plain else 200)
    assert asked == ({"traces", "metrics", "logs", "trace headers"} if plain else set())


def test_api_calls_without_the_launch_token_are_refused(client: TestClient) -> None:
    for headers in ({}, {TOKEN_HEADER: "guess"}):
        response = client.get("/api/projects", headers={TOKEN_HEADER: ""} | headers)
        assert response.status_code == 403
        assert "did not come from HOAForecaster" in response.json()["message"]


def test_requests_for_other_host_names_are_refused(store: ProjectStore) -> None:
    rebound = TestClient(create_app(store, TOKEN, None), base_url="http://evil.example:8765")
    assert rebound.get("/api/projects", headers={TOKEN_HEADER: TOKEN}).status_code == 400


def test_api_responses_are_not_cached_or_sniffed(client: TestClient) -> None:
    response = client.get("/api/projects")
    assert response.headers["Cache-Control"] == "no-store"
    assert response.headers["X-Content-Type-Options"] == "nosniff"


def test_oversized_bodies_are_refused_before_they_are_read(
    store: ProjectStore, static: Path
) -> None:
    small = TestClient(
        api_module.BodyLimit(create_app(store, TOKEN, static), limit=100),
        base_url="http://127.0.0.1:8765",
        headers={TOKEN_HEADER: TOKEN},
    )
    response = small.post("/api/projects", json={"project": DEMO_RAW})
    assert response.status_code == 413
    response = small.post("/api/projects", content=b"x", headers={"Content-Length": "nope"})
    assert response.status_code == 413


def test_json_endpoints_need_json(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    assert (
        client.post("/api/run", content=b"{}", headers={"Content-Type": "text/plain"}).status_code
        == 415
    )
    response = client.post(
        "/api/run", content=b"{oops", headers={"Content-Type": "application/json"}
    )
    assert response.status_code == 400
    assert client.post("/api/run", json=[1]).status_code == 400
    monkeypatch.setattr(api_module, "MAX_JSON_BYTES", 10)
    assert client.post("/api/run", json={"baseline": {}}).status_code == 413


def test_no_route_reads_a_form_so_a_form_upload_is_refused_plainly(client: TestClient) -> None:
    # uploads are the raw file – a Form or File parameter would need a multipart parser, which
    # the app does not install
    routes = [r for r in client.app.routes if isinstance(r, APIRoute)]
    assert routes and all(r.body_field is None for r in routes)
    form = {"file": ("plan.xlsx", b"PK\x03\x04", "application/octet-stream")}
    response = client.post("/api/import/workbook", files=form)
    assert response.status_code == 422
    assert "not an Excel workbook" in response.json()["message"]


def test_unexpected_failures_return_a_plain_message_not_a_traceback(
    store: ProjectStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    def boom(*_: object) -> None:
        raise RuntimeError("secret internals")

    monkeypatch.setattr(store, "list_projects", boom)
    app = create_app(store, TOKEN, None)
    client = TestClient(
        app,
        base_url="http://127.0.0.1",
        headers={TOKEN_HEADER: TOKEN},
        raise_server_exceptions=False,
    )
    response = client.get("/api/projects")
    assert response.status_code == 500
    assert "secret" not in response.text


# ---------------------------------------------------------------- projects


def test_project_lifecycle(client: TestClient, demo_id: str) -> None:
    listed = client.get("/api/projects").json()
    assert [p["id"] for p in listed["projects"]] == [demo_id]
    stored = client.get(f"/api/projects/{demo_id}").json()
    assert stored["revision"] == 1 and stored["project"]["name"] == DEMO.name

    edited = {**stored["project"], "notes": "Edited"}
    saved = client.put(f"/api/projects/{demo_id}", json={"project": edited, "base_revision": 1})
    assert saved.status_code == 200 and saved.json()["revision"] == 2

    stale = client.put(f"/api/projects/{demo_id}", json={"project": edited, "base_revision": 1})
    assert stale.status_code == 409 and "saved elsewhere" in stale.json()["message"]

    assert client.delete(f"/api/projects/{demo_id}").status_code == 204
    assert client.get(f"/api/projects/{demo_id}").status_code == 404


@pytest.mark.parametrize(
    ("body", "status", "message"),
    [
        ({}, 422, "a new project needs a name"),
        ({"project": None}, 422, "the project is missing"),
        ({"project": {"name": "x", "scenarios": [{"name": "y"}]}}, 422, "missing 'facts'"),
    ],
)
def test_bad_projects_are_refused(client: TestClient, body: Any, status: int, message: str) -> None:
    response = client.post("/api/projects", json=body)
    assert response.status_code == status and message in response.json()["message"]


def test_a_save_must_name_its_revision(client: TestClient, demo_id: str) -> None:
    for base in (None, "1", True):
        response = client.put(
            f"/api/projects/{demo_id}", json={"project": DEMO_RAW, "base_revision": base}
        )
        assert response.status_code == 422 and "which revision" in response.json()["message"]


def test_ids_that_are_not_ours_are_not_found(client: TestClient) -> None:
    assert client.get("/api/projects/..%2F..%2Fsecret").status_code == 404
    assert client.get("/api/projects/0123456789ab").status_code == 404


# ---------------------------------------------------------------- results


def test_project_results_cover_every_scenario(client: TestClient, demo_id: str) -> None:
    body = client.get(f"/api/projects/{demo_id}/results").json()
    assert set(body) == {"scenarios"}
    assert set(body["scenarios"]) == {s.name for s in DEMO.scenarios}
    first = body["scenarios"]["Dues only"]["result"]
    assert first["summary"]["low_years"] == 1
    assert isinstance(first["years"][0]["ending_balance"], str)  # exact decimal strings
    assert {"description", "amount", "nominal", "source"} <= set(
        first["years"][0]["expense_lines"][0]
    )


def test_results_report_each_scenario_s_problems_instead_of_failing(client: TestClient) -> None:
    raw = json.loads(json.dumps(DEMO_RAW))
    raw["scenarios"][0]["dues"]["overrides"] = {"2099": "5"}  # outside the horizon
    raw["scenarios"][1]["dues"]["increases"] = []  # no increase for its years
    created = client.post("/api/projects", json={"project": raw}).json()
    body = client.get(f"/api/projects/{created['id']}/results").json()["scenarios"]
    first, second, third = (s["name"] for s in raw["scenarios"][:3])
    assert "outside" in body[first]["problems"][0]
    assert body[second]["problems"]
    assert "result" in body[third]  # one scenario's problems are its own
    # the project's facts are every scenario's – a problem there is every one's, but an
    # adopted plan keeps its own
    raw["facts"]["units"] = 0
    created = client.post("/api/projects", json={"project": raw}).json()
    body = client.get(f"/api/projects/{created['id']}/results").json()["scenarios"]
    adopted = {s["name"] for s in raw["scenarios"] if s["adoption"]}
    for name, outcome in body.items():
        assert ("result" in outcome) == (name in adopted), name


def test_live_run_for_the_editors(client: TestClient) -> None:
    scenario, facts = DEMO_RAW["scenarios"][0], DEMO_RAW["facts"]
    result = client.post("/api/run", json={"scenario": scenario, "facts": facts}).json()
    assert len(result["years"]) == DEMO.facts.end_year - DEMO.facts.start_year + 1
    assert {y["nothing_to_fund"] for y in result["years"]} == {None}  # every year has something
    # a year with nothing to fund says why it meets its target – a string, or null (spec 6)
    first = DEMO.facts.start_year
    nothing = {**facts, "ffb": {**facts["ffb"], str(first + 1): "0"}}
    years = client.post("/api/run", json={"scenario": scenario, "facts": nothing}).json()["years"]
    assert [y["nothing_to_fund"] for y in years[:2]] == ["yet", None]

    bad = {**facts, "units": 0}  # the facts as they are being edited
    response = client.post("/api/run", json={"scenario": scenario, "facts": bad})
    assert response.status_code == 422 and "at least one unit" in response.json()["problems"][0]
    alone = client.post("/api/run", json={"scenario": scenario})  # no facts to run on
    assert alone.status_code == 422 and "no facts to run on" in alone.json()["problems"][0]
    broken = client.post("/api/run", json={"scenario": scenario, "facts": {"units": 1}})
    assert broken.status_code == 422 and "missing" in broken.json()["message"]
    assert client.post("/api/run", json={"scenario": {}}).status_code == 422
    assert client.post("/api/run", json={}).status_code == 422


def test_live_results_for_every_scenario_as_the_projects_facts_are_edited(
    client: TestClient,
) -> None:
    raw = json.loads(json.dumps(DEMO_RAW))
    raw["facts"]["interest_rate"] = "0.05"
    body = client.post("/api/run-project", json={"project": raw}).json()["scenarios"]
    assert set(body) == {s.name for s in DEMO.scenarios}
    before = client.post("/api/run-project", json={"project": DEMO_RAW}).json()["scenarios"]
    for s in DEMO.scenarios:  # a richer rate changes every plan but an adopted one
        assert (body[s.name] == before[s.name]) == (s.adoption is not None), s.name
    assert client.post("/api/run-project", json={}).status_code == 422


def test_removed_addresses_are_gone(client: TestClient, demo_id: str) -> None:
    for method, path in (
        ("post", f"/api/projects/{demo_id}/baseline-impact"),
        ("get", f"/api/projects/{demo_id}/drafts"),
        ("put", f"/api/projects/{demo_id}/drafts"),
    ):
        response = client.request(method.upper(), path, json={})
        assert response.status_code in (404, 405)


# ---------------------------------------------------------------- export and import


def test_project_file_export_and_import(client: TestClient, demo_id: str) -> None:
    exported = client.get(f"/api/projects/{demo_id}/export.json")
    assert exported.status_code == 200
    assert (
        'filename="Maple Row Condominiums (fictional demo).json"'
        in exported.headers["Content-Disposition"]
    )
    imported = client.post("/api/import/project", content=exported.content)
    assert imported.status_code == 201 and imported.json()["project"] == project_to_dict(DEMO)
    bad = client.post("/api/import/project", content=b"{nope")
    assert bad.status_code == 422 and "not a readable project file" in bad.json()["message"]


def test_workbook_export_carries_the_chosen_scenarios_and_a_shared_scale(
    client: TestClient, demo_id: str
) -> None:
    response = client.get(
        f"/api/projects/{demo_id}/export.xlsx?scenario=Dues only&scenario=Steady increase"
    )
    assert response.status_code == 200
    wb = openpyxl.load_workbook(BytesIO(response.content))
    assert wb.sheetnames[-2:] == ["Dues only", "Steady increase"]
    assert "the same dollar scale" in str(wb["Charts"]["A2"].value)
    everything = client.get(f"/api/projects/{demo_id}/export.xlsx")
    # Method, Project, Compare and Charts, then one sheet per scenario
    assert len(openpyxl.load_workbook(BytesIO(everything.content)).sheetnames) == 5 + len(
        DEMO.scenarios
    )
    unknown = client.get(f"/api/projects/{demo_id}/export.xlsx?scenario=Nope")
    assert unknown.status_code == 422 and "no scenario named" in unknown.json()["message"]


def test_workbook_export_refuses_a_chosen_scenario_with_problems(client: TestClient) -> None:
    raw = json.loads(json.dumps(DEMO_RAW))
    raw["scenarios"][0]["dues"]["overrides"] = {"2099": "5"}
    raw["scenarios"][1]["dues"]["increases"] = []
    created = client.post("/api/projects", json={"project": raw}).json()
    url = f"/api/projects/{created['id']}/export.xlsx"
    first, second, third = (s["name"] for s in raw["scenarios"][:3])
    for name, problem in ((first, "outside"), (second, "increase")):
        response = client.get(url, params={"scenario": name})
        assert response.status_code == 422
        assert name in response.json()["message"] and problem in response.json()["message"]
    assert client.get(url).status_code == 422  # all of them, including the two with problems
    assert client.get(url, params={"scenario": third}).status_code == 200


def test_workbook_import(client: TestClient) -> None:
    response = client.post("/api/import/workbook", content=export_workbook(DEMO))
    assert response.status_code == 201
    # equal values, not text – a workbook holds no saved expense sets (spec 7.6)
    plain = tuple(
        s if s.adoption is None else replace(s, adoption=replace(s.adoption, expenses_from=None))
        for s in DEMO.scenarios
    )
    assert project_from_dict(response.json()["project"]) == replace(
        DEMO, scenarios=plain, expense_sets=(), expenses_from=None
    )
    bad = client.post("/api/import/workbook", content=b"not a zip")
    assert bad.status_code == 422 and "not an Excel workbook" in bad.json()["message"]


def test_download_names_survive_any_project_name() -> None:
    header = api_module._download_name('Evil"\r\nName/../é', ".json")
    assert "\r" not in header and "\n" not in header
    assert 'filename="EvilName..' in header and "filename*=UTF-8''" in header
    assert api_module._download_name("???", ".json").startswith(
        'attachment; filename="project.json"'
    )


def test_dollar_axis_is_none_without_scenarios() -> None:
    assert api_module.dollar_axis(DEMO, []) is None


def test_the_demos_shared_scale_as_workbook_md_gives_it() -> None:
    names = [s.name for s in DEMO.scenarios]
    low, high = api_module.dollar_axis(DEMO, names) or (Decimal(0), Decimal(0))
    assert round(low, 2) == Decimal("-55200.87") and high == Decimal(1140000)
    grid = shared_grid(low, high)
    assert (grid.dollar_min, grid.dollar_max, grid.dollar_step, grid.percent_min) == (
        Decimal(-250000),
        Decimal(1250000),
        Decimal(250000),
        Decimal("-0.2"),
    )


def test_dollar_axis_reaches_every_dollar_line_the_balance_chart_draws() -> None:
    # a Fully Funded Balance ten times the demo's, so it is the tallest line
    big = {y: v * 10 for y, v in DEMO.facts.ffb.items()}
    project = replace(DEMO, facts=replace(DEMO.facts, ffb=big))
    names = [s.name for s in project.scenarios]
    low, high = api_module.dollar_axis(project, names) or (None, None)
    years = [y for s in project.runnable_scenarios() for y in run(s).years]
    assert max(y.ffb_next for y in years) > max(y.ending_balance for y in years)
    lines = [
        (y.expenses, y.total_from_owners, y.ending_balance, y.ffb_next, y.target_balance)
        for y in years
    ]
    for drawn in lines:
        for v in drawn:
            assert low is not None and high is not None and low <= v <= high
    assert high == max(max(drawn) for drawn in lines)


# ---------------------------------------------------------------- the front end


def test_the_page_carries_the_token_and_a_strict_policy(client: TestClient) -> None:
    for path in ("/", "/projects/abc", "/compare"):
        page = client.get(path, headers={TOKEN_HEADER: ""})
        assert page.status_code == 200
        assert f'content="{TOKEN}"' in page.text and TOKEN_PLACEHOLDER not in page.text
        assert "default-src 'self'" in page.headers["Content-Security-Policy"]


def test_static_files_are_served_but_nothing_outside_the_build(client: TestClient) -> None:
    assert client.get("/assets/app.js").text == "console.log(1)"
    escape = client.get("/..%2F..%2Fdata%2Fprojects")
    assert TOKEN_PLACEHOLDER not in escape.text and "console" not in escape.text
    assert client.get("/api/nothing-here").status_code == 404


def test_without_a_build_only_the_api_is_served(store: ProjectStore) -> None:
    client = TestClient(create_app(store, TOKEN, None), base_url="http://127.0.0.1")
    assert client.get("/").status_code == 404


# ---------------------------------------------------------------- review follow-ups


@pytest.mark.parametrize(
    "path",
    ["/%5c%5c192.0.2.1%5cshare%5cx", "//192.0.2.1/share/x", "/C:%5cWindows%5cwin.ini", "/../x"],
)
def test_no_request_reaches_the_file_system(client: TestClient, path: str) -> None:
    started = time.monotonic()
    page = client.get(path)
    assert time.monotonic() - started < 2  # no network share was contacted
    assert f'content="{TOKEN}"' in page.text  # just the app's page


def test_the_page_always_carries_the_token_and_is_never_cached(client: TestClient) -> None:
    page = client.get("/index.html")
    assert f'content="{TOKEN}"' in page.text and TOKEN_PLACEHOLDER not in page.text
    assert page.headers["Cache-Control"] == "no-store"


def test_framework_errors_use_the_apps_shape(client: TestClient, store: ProjectStore) -> None:
    wrong_method = client.patch("/api/projects")
    assert wrong_method.status_code == 405
    assert wrong_method.json() == {"message": "that action is not available here", "problems": []}
    api_only = TestClient(create_app(store, TOKEN, None), base_url="http://127.0.0.1")
    missing = api_only.get("/api/nothing", headers={TOKEN_HEADER: TOKEN})
    assert missing.json() == {"message": "no such address", "problems": []}


def test_a_blank_project_from_the_specs_defaults(client: TestClient) -> None:
    created = client.post("/api/projects", json={"name": "  New building  "})
    assert created.status_code == 201
    project = created.json()["project"]
    assert project["name"] == "New building" and project["schema_version"] == 4
    assert "baseline" not in project
    (scenario,) = project["scenarios"]
    assert scenario["facts"] is None  # it uses the project's
    f = project["facts"]
    assert f["end_year"] - f["start_year"] == 13
    assert (f["expense_inflation"], f["interest_rate"], f["target"]) == ("0.03", "0.02", "0.7")
    assert set(f["ffb"]) == {str(y) for y in range(f["start_year"], f["end_year"] + 2)}
    assert scenario["adoption"] is None
    for name in (None, "", "   ", 5):
        assert client.post("/api/projects", json={"name": name}).status_code == 422
    bad = client.post("/api/projects", json={"name": "bell\u0007"})
    assert bad.status_code == 422 and "control characters" in bad.json()["message"]


def test_a_blank_scenario_from_the_specs_defaults(client: TestClient) -> None:
    blank = client.get("/api/blank-scenario", params={"name": "  Option C  "})
    assert blank.status_code == 200
    scenario = blank.json()
    assert scenario["name"] == "Option C" and scenario["adoption"] is None
    assert scenario["facts"] is None  # a funding plan on the project's facts
    assert scenario["dues"] == {
        "mode": "rate",
        "first_value": "0",
        "increases": [{"first_year": None, "last_year": None, "rate": "0.03"}],
        "overrides": {},
    }
    # its dues start at the project's current dues when the screen says what they are
    at = client.get("/api/blank-scenario", params={"name": "D", "dues": "560"}).json()
    assert at["dues"]["first_value"] == "560"
    refused = client.get("/api/blank-scenario", params={"name": "D", "dues": "lots"})
    assert refused.status_code == 422 and "should be a number" in refused.json()["message"]
    for name in ("", "   ", "x" * 201, "bell\a", "del\x7f"):
        refused = client.get("/api/blank-scenario", params={"name": name})
        assert refused.status_code == 422, name
        assert refused.json()["message"] == "a new scenario needs a usable name"


def test_a_run_carries_the_fully_funded_balance_it_used(client: TestClient) -> None:
    facts = {**DEMO_RAW["facts"], "ffb_from_lines": True}
    worked = DEMO_RAW["scenarios"][0]
    result = client.post("/api/run", json={"scenario": worked, "facts": facts}).json()
    f = facts
    assert list(result["ffb"]) == [str(y) for y in range(f["start_year"], f["end_year"] + 2)]
    assert all(isinstance(v, str) and float(v) > 0 for v in result["ffb"].values())
    for year in result["years"]:  # each year's percent funded is against next year's figure
        assert year["ffb_next"] == result["ffb"][str(year["year"] + 1)]


def test_about_names_the_data_folder(client: TestClient, store: ProjectStore) -> None:
    about = client.get("/api/about").json()
    assert about["data_folder"] == str(store.root) and about["version"]


def test_revisions_are_positive(client: TestClient, demo_id: str) -> None:
    for base in (0, -1):
        body = {"project": DEMO_RAW, "base_revision": base}
        assert client.put(f"/api/projects/{demo_id}", json=body).status_code == 422


def test_download_names_drop_invisible_direction_marks() -> None:
    header = api_module._download_name("invoice\u202egpj.exe", ".json")
    assert "%E2%80%AE" not in header  # U+202E right-to-left override


def test_a_streamed_upload_over_the_limit_is_cut_off(tmp_path: Path) -> None:
    app = api_module.BodyLimit(create_app(ProjectStore(tmp_path), "t", None), limit=100)
    client = TestClient(app, base_url="http://127.0.0.1", headers={TOKEN_HEADER: "t"})

    def chunks() -> Iterator[bytes]:  # no Content-Length – sent chunked
        for _ in range(10):
            yield b"x" * 50

    with client:  # also runs the app's startup and shutdown
        response = client.post("/api/import/project", content=chunks())
    assert response.status_code == 413


# ---------------------------------------------------------------- adopted plans (spec 5.2)


def test_adopting_and_un_adopting_a_plan(client: TestClient, demo_id: str) -> None:
    body = {"name": "Dues only", "date": "2026-11-03", "note": "Vote", "base_revision": 1}
    adopted = client.post(f"/api/projects/{demo_id}/adopt", json=body)
    assert adopted.status_code == 200
    plan = adopted.json()["project"]["scenarios"][0]["adoption"]
    # the demo already has an adopted plan, so this one is adopted second
    assert (plan["date"], plan["note"], plan["sequence"]) == ("2026-11-03", "Vote", 2)
    again = client.post(f"/api/projects/{demo_id}/adopt", json={**body, "base_revision": 2})
    assert again.status_code == 409 and "already an adopted plan" in again.json()["message"]
    project = adopted.json()["project"]
    project["scenarios"][0]["description"] = "changed"
    edit = client.put(f"/api/projects/{demo_id}", json={"project": project, "base_revision": 2})
    assert edit.status_code == 409 and "cannot be changed" in edit.json()["message"]
    back = client.post(f"/api/projects/{demo_id}/unadopt", json={"base_revision": 2})
    assert back.json()["project"]["scenarios"][0]["adoption"] is None


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"date": "the 3rd"}, "not a date"),
        ({"date": "2026-W45-2"}, "not a date"),
        ({"date": None}, "needs the scenario's name, a date and a note"),
        ({"note": "x" * 2001}, "too long or holds control characters"),
        ({"note": "bell\x07"}, "too long or holds control characters"),
    ],
)
def test_adoption_requests_are_checked(
    client: TestClient, demo_id: str, change: dict[str, object], message: str
) -> None:
    body = {"name": "Dues only", "date": "2026-11-03", "note": "", "base_revision": 1, **change}
    response = client.post(f"/api/projects/{demo_id}/adopt", json=body)
    assert response.status_code == 422 and message in response.json()["message"]


def test_an_adopted_plan_keeps_its_inputs_and_figures(client: TestClient, demo_id: str) -> None:
    before = client.get(f"/api/projects/{demo_id}/results").json()["scenarios"]["Dues only"]
    body = {"name": "Dues only", "date": "2026-11-03", "note": "", "base_revision": 1}
    project = client.post(f"/api/projects/{demo_id}/adopt", json=body).json()["project"]
    plan = next(s for s in project["scenarios"] if s["name"] == "Dues only")
    original = next(s for s in DEMO_RAW["scenarios"] if s["name"] == "Dues only")
    # it keeps the project's facts as they were, and the set they came from
    assert plan["adoption"]["expenses_from"] == DEMO_RAW["expenses_from"]
    assert original["facts"] is None and plan["facts"] == DEMO_RAW["facts"]
    after = client.get(f"/api/projects/{demo_id}/results").json()["scenarios"]["Dues only"]
    assert after == before
    # its facts cannot be edited by a save
    plan["facts"]["units"] = 1
    edit = client.put(f"/api/projects/{demo_id}", json={"project": project, "base_revision": 2})
    assert edit.status_code == 409


def test_a_rename_keeps_the_scenario_s_created_time(client: TestClient, demo_id: str) -> None:
    stored = client.get(f"/api/projects/{demo_id}").json()
    project = stored["project"]
    name = next(s["name"] for s in project["scenarios"] if s["adoption"] is None)
    created = stored["scenario_times"][name]["created"]
    for s in project["scenarios"]:
        if s["name"] == name:
            s["name"] = "Renamed"
    saved = client.put(f"/api/projects/{demo_id}", json={"project": project, "base_revision": 1})
    assert saved.status_code == 200
    assert saved.json()["scenario_times"]["Renamed"]["created"] == created
    assert "baseline_times" not in saved.json()


# ---------------------------------------------------------------- restarting


def test_restart_stops_this_server_only_after_answering(store: ProjectStore) -> None:
    calls: list[str] = []
    app = create_app(store, TOKEN, None, on_restart=lambda: calls.append("restart"))
    client = TestClient(app, base_url="http://127.0.0.1:8765", headers={TOKEN_HEADER: TOKEN})
    assert client.get("/api/about").json()["can_restart"] is True
    answer = client.post("/api/restart")
    assert (answer.status_code, answer.json(), calls) == (202, {"restarting": True}, ["restart"])


def test_restart_is_refused_where_nothing_can_start_a_fresh_server(client: TestClient) -> None:
    assert client.get("/api/about").json()["can_restart"] is False
    answer = client.post("/api/restart")
    assert answer.status_code == 409 and "cannot restart itself" in answer.json()["message"]


def test_restart_needs_the_token(store: ProjectStore) -> None:
    app = create_app(store, TOKEN, None, on_restart=lambda: pytest.fail("restarted"))
    client = TestClient(app, base_url="http://127.0.0.1:8765")
    assert client.post("/api/restart").status_code == 403


# ---------------------------------------------------------------- stopping for a new launch


def test_a_new_launch_stops_this_server_with_its_stop_key(store: ProjectStore) -> None:
    calls: list[str] = []
    app = create_app(store, TOKEN, None, stop_key="stop-key", on_stop=lambda: calls.append("x"))
    client = TestClient(app, base_url="http://127.0.0.1:8765")
    answer = client.post("/api/stop", headers={STOP_HEADER: "stop-key"})
    assert (answer.status_code, answer.json(), calls) == (202, {"stopping": True}, ["x"])


def test_the_page_cannot_stop_the_server(store: ProjectStore) -> None:
    # the page's token never stops it, nor a wrong key – only the launcher's own key does
    calls: list[str] = []
    app = create_app(store, TOKEN, None, stop_key="stop-key", on_stop=lambda: calls.append("x"))
    client = TestClient(app, base_url="http://127.0.0.1:8765")
    for headers in ({TOKEN_HEADER: TOKEN}, {STOP_HEADER: "wrong"}, {}):
        assert client.post("/api/stop", headers=headers).status_code == 403
    assert calls == []


def test_without_a_stop_key_nothing_stops_the_server(client: TestClient) -> None:
    assert client.post("/api/stop", headers={STOP_HEADER: ""}).status_code == 403


def test_a_stop_key_comes_with_what_stopping_does(store: ProjectStore) -> None:
    with pytest.raises(ValueError, match="together"):
        create_app(store, TOKEN, None, stop_key="stop-key")
    with pytest.raises(ValueError, match="together"):
        create_app(store, TOKEN, None, on_stop=lambda: None)


def test_an_upgraded_projects_notes_are_shown_until_dismissed(client: TestClient) -> None:
    older = Path(__file__).resolve().parents[1] / "engine" / "fixtures" / "demo_schema3.json"
    imported = client.post("/api/import/project", content=older.read_bytes()).json()
    assert len(imported["upgrade_notes"]) == 2
    assert set(imported["set_times"]) == {e["name"] for e in imported["project"]["expense_sets"]}
    url = f"/api/projects/{imported['id']}/dismiss-notes"
    read = client.post(url, json={"base_revision": imported["revision"]}).json()
    assert read["upgrade_notes"] == []
    assert client.post(url, json={"base_revision": imported["revision"]}).status_code == 409
    assert client.post(url, json={}).status_code == 422
