"""The local HTTP API the browser front end talks to (spec sections 7 and 8).

Single-user and local: the server binds to 127.0.0.1 only. Because any web page
the user visits could still send requests to a localhost port, every API call
must carry a random token generated at launch and handed only to the app's own
page, and the Host header must name this machine (blocking DNS rebinding).
Request bodies are capped before they are read. Errors are plain language and
never carry a traceback.
"""

from __future__ import annotations

import re
import secrets
import unicodedata
from collections.abc import Awaitable, Callable
from dataclasses import fields, is_dataclass, replace
from datetime import date
from decimal import Decimal
from importlib.metadata import version
from pathlib import Path
from typing import Any
from urllib.parse import quote as url_quote

from fastapi import FastAPI, Query, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from starlette.background import BackgroundTask
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from hoa_app.template import blank_project, blank_scenario
from hoa_engine import InvalidInputs, ProjectFormatError, ScenarioResult, run
from hoa_engine.engine import ffb_of
from hoa_engine.model import (
    MAX_NOTE,
    Project,
    _dec,
    _str,
    adoption_date,
    facts_from_dict,
    project_from_dict,
    project_to_dict,
    scenario_from_dict,
    scenario_to_dict,
)
from hoa_engine.validate import horizon_problem, validate_facts
from hoa_store.store import (
    BadProjectFile,
    Conflict,
    NotFound,
    ProjectStore,
    ReadOnly,
    StoredProject,
    StoreError,
    Unusable,
)
from hoa_workbook.export import export_workbook
from hoa_workbook.read import MAX_FILE_BYTES, WorkbookFormatError, read_workbook

TOKEN_HEADER = "X-HOA-Token"
# the launcher's own key for stopping this server when the app is started again – never in the
# page, so nothing the page runs can stop the server
STOP_HEADER = "X-HOA-Stop"
STOP_PATH = "/api/stop"
TOKEN_PLACEHOLDER = "__HOA_TOKEN__"  # in web/dist/index.html, replaced when served
MAX_JSON_BYTES = 5 * 1024 * 1024
# a workbook upload (the raw file, never a multipart form) plus 1 MB, so a file just over
# read.py's limit gets that limit's plain message rather than this one's
MAX_BODY_BYTES = MAX_FILE_BYTES + 1024 * 1024
ALLOWED_HOSTS = ["127.0.0.1", "localhost"]
CSP = (
    "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; "
    "script-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'none'; "
    "frame-ancestors 'none'; form-action 'none'"
)


class ApiError(Exception):
    def __init__(self, status: int, message: str, problems: list[str] | None = None) -> None:
        super().__init__(message)
        self.status, self.message, self.problems = status, message, problems or []


# ---------------------------------------------------------------- JSON shapes


def to_json(value: Any) -> Any:
    """Engine results as JSON – Decimals as exact strings, dataclasses as objects."""
    if isinstance(value, Decimal):
        return str(value)
    if is_dataclass(value) and not isinstance(value, type):
        return {f.name: to_json(getattr(value, f.name)) for f in fields(value)}
    if isinstance(value, tuple | list):
        return [to_json(v) for v in value]
    return value


def result_json(result: ScenarioResult) -> dict[str, Any]:
    years = []
    for y in result.years:
        row = to_json(y)
        for key in ("expense_lines", "operating_lines"):
            row[key] = [
                {
                    "id": line.id,
                    "frequency": line.frequency.value,
                    "description": line.description,
                    "source": line.source,
                    "nominal": line.nominal,
                    "amount": str(amount),
                }
                for line, amount in getattr(y, key)
            ]
        years.append(row)
    return {
        "years": years,
        "summary": to_json(result.summary),
        "ffb": {str(y): str(v) for y, v in sorted(result.ffb.items())},
    }


def stored_json(stored: StoredProject) -> dict[str, Any]:
    return {
        "id": stored.id,
        "revision": stored.revision,
        "times": stored.times,
        "scenario_times": stored.scenario_times,
        "set_times": stored.set_times,
        "upgrade_notes": list(stored.upgrade_notes),
        "project": project_to_dict(stored.project),
    }


def _results(project: Project) -> dict[str, Any]:
    """Every scenario's results, or its problems when its inputs are invalid – each on the facts
    it runs on (the project's, or an adopted plan's own)."""
    out: dict[str, Any] = {}
    for s in project.runnable_scenarios():
        try:
            out[s.name] = {"result": result_json(run(s))}
        except InvalidInputs as e:
            out[s.name] = {"problems": e.problems}
    return out


def _project_run(project: Project) -> dict[str, Any]:
    """Every scenario's results, and the project's own facts' problems and Fully Funded Balance –
    what the project's facts screens show (spec 7.1, 7.2)."""
    f = project.facts
    horizon = horizon_problem(f)
    problems = [horizon] if horizon else validate_facts(f)
    ffb = (
        {}
        if problems
        else {str(y): str(v) for y, v in ffb_of(f).items() if f.start_year <= y <= f.end_year + 1}
    )
    return {"scenarios": _results(project), "problems": problems, "ffb": ffb}


def dollar_axis(project: Project, names: list[str]) -> tuple[Decimal, Decimal] | None:
    """The shared dollar range for the Charts sheet – expenses, collections, balances, the
    Fully Funded Balance and the target balance, every dollar line chart 1 draws."""
    values: list[Decimal] = []
    for s in project.runnable_scenarios():
        if s.name in names:
            try:
                for y in run(s).years:
                    values += [
                        y.expenses,
                        y.total_from_owners,
                        y.ending_balance,
                        y.ffb_next,
                        y.target_balance,
                    ]
            except InvalidInputs:
                return None
    return (min(values), max(values)) if values else None


def _download_name(name: str, suffix: str) -> str:
    """Content-Disposition for a download named after the project, safe in any header."""
    ascii_name = re.sub(r"[^A-Za-z0-9 ._()-]", "", name).strip() or "project"
    visible = "".join(ch for ch in name if unicodedata.category(ch) not in ("Cc", "Cf"))
    utf8 = url_quote(re.sub(r"[/\\\"]", "", visible) or "project")
    return f"attachment; filename=\"{ascii_name}{suffix}\"; filename*=UTF-8''{utf8}{suffix}"


# ---------------------------------------------------------------- middleware


class BodyLimit:
    """Refuse a request body over the limit – by Content-Length up front, and by counting
    while it streams, so nothing larger is ever held in memory."""

    def __init__(self, app: ASGIApp, limit: int) -> None:
        self.app, self.limit = app, limit

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        length = dict(scope["headers"]).get(b"content-length")
        if length is not None and (not length.isdigit() or int(length) > self.limit):
            await _too_large(send)
            return
        seen, over = 0, False

        async def counted() -> Message:
            nonlocal seen, over
            message = await receive()
            if message["type"] == "http.request":
                seen += len(message.get("body", b""))
                if seen > self.limit:
                    # end the body here – the app sees a dropped connection and stops reading
                    over = True
                    return {"type": "http.disconnect"}
            return message

        async def unless_over(message: Message) -> None:
            if not over:  # the app's reply to a cut-off body is replaced by the 413 below
                await send(message)

        try:
            await self.app(scope, counted, unless_over)
        except Exception:
            if not over:
                raise
        if over:  # a chunked upload that grew past the limit
            await _too_large(send)


async def _too_large(send: Send) -> None:
    body = b'{"message": "the upload is larger than this app accepts", "problems": []}'
    await send(
        {
            "type": "http.response.start",
            "status": 413,
            "headers": [(b"content-type", b"application/json")],
        }
    )
    await send({"type": "http.response.body", "body": body})


# ---------------------------------------------------------------- the app


def create_app(
    store: ProjectStore,
    token: str,
    static_dir: Path | None,
    on_restart: Callable[[], None] | None = None,
    stop_key: str | None = None,
    on_stop: Callable[[], None] | None = None,
) -> FastAPI:
    """The app. `on_restart`, given by the launcher, stops this server so the launcher starts a
    fresh one; without it the app cannot restart itself. `on_stop` stops it for good when the app
    is started again – asked with `stop_key`, which only the launcher has."""
    if (stop_key is None) != (on_stop is None):
        raise ValueError("a stop key and what stopping does are given together, or neither")
    app = FastAPI(
        title="HOAForecaster",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        # FastAPI's own telemetry stays off, even where the environment asks for it
        # (operation spans need a request record the others make – off as a second guard)
        telemetry={
            "tracing": False,
            "metrics": False,
            "logs": False,
            "operation_spans": False,
            "auto_configure": False,
        },
    )

    @app.middleware("http")
    async def guard(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        if request.url.path == STOP_PATH:
            sent = request.headers.get(STOP_HEADER, "")
            if stop_key is None or not secrets.compare_digest(sent.encode(), stop_key.encode()):
                return JSONResponse(
                    {"message": "only HOAForecaster's launcher can stop it", "problems": []},
                    status_code=403,
                )
        elif request.url.path.startswith("/api/"):
            sent = request.headers.get(TOKEN_HEADER, "")
            if not secrets.compare_digest(sent.encode(), token.encode()):
                return JSONResponse(
                    {"message": "this request did not come from HOAForecaster", "problems": []},
                    status_code=403,
                )
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        else:
            response.headers["Content-Security-Policy"] = CSP
        return response

    app.add_middleware(TrustedHostMiddleware, allowed_hosts=ALLOWED_HOSTS)
    app.add_middleware(BodyLimit, limit=MAX_BODY_BYTES)

    @app.exception_handler(ApiError)
    async def api_error(_: Request, e: ApiError) -> JSONResponse:
        return JSONResponse({"message": e.message, "problems": e.problems}, status_code=e.status)

    @app.exception_handler(StoreError)
    async def store_error(_: Request, e: StoreError) -> JSONResponse:
        statuses = {NotFound: 404, Conflict: 409, ReadOnly: 409, BadProjectFile: 422, Unusable: 422}
        status = statuses.get(type(e), 503)
        return JSONResponse({"message": str(e), "problems": []}, status_code=status)

    @app.exception_handler(StarletteHTTPException)
    async def http_error(_: Request, e: StarletteHTTPException) -> JSONResponse:
        messages = {404: "no such address", 405: "that action is not available here"}
        message = messages.get(e.status_code, "the request could not be handled")
        return JSONResponse({"message": message, "problems": []}, status_code=e.status_code)

    @app.exception_handler(Exception)
    async def unexpected(_: Request, __: Exception) -> JSONResponse:
        return JSONResponse(
            {"message": "something went wrong – the details are in the server log", "problems": []},
            status_code=500,
        )

    async def body_json(request: Request) -> dict[str, Any]:
        data = await request.body()
        if len(data) > MAX_JSON_BYTES:
            raise ApiError(413, "the request is larger than 5 MB")
        if request.headers.get("content-type", "").split(";")[0].strip() != "application/json":
            raise ApiError(415, "send the request as JSON")
        try:
            body = await request.json()
        except (ValueError, RecursionError):
            raise ApiError(400, "the request is not readable JSON") from None
        if not isinstance(body, dict):
            raise ApiError(400, "the request should be a JSON object")
        return body

    def parse_project(raw: Any) -> Project:
        if not isinstance(raw, dict):
            raise ApiError(422, "the project is missing")
        try:
            return project_from_dict(raw)
        except ProjectFormatError as e:
            raise ApiError(422, str(e)) from None

    def revision(raw: Any) -> int:
        if not isinstance(raw, int) or isinstance(raw, bool) or raw < 1:
            raise ApiError(422, "the request must say which revision it started from")
        return raw

    # ------------------------------------------------------------ projects

    @app.get("/api/projects")
    def list_projects() -> dict[str, Any]:
        summaries, unreadable = store.list_projects()
        return {"projects": to_json(summaries), "unreadable": unreadable}

    @app.post("/api/projects", status_code=201)
    async def create_project(request: Request) -> dict[str, Any]:
        """A project as sent, or – given only a name – a blank one with the spec's defaults."""
        body = await body_json(request)
        if "project" in body:
            project = await run_in_threadpool(parse_project, body.get("project"))
            return stored_json(store.create(project))
        name = body.get("name")
        if not isinstance(name, str) or not name.strip():
            raise ApiError(422, "a new project needs a name")
        try:
            project = blank_project(name.strip(), date.today())
        except ProjectFormatError as e:
            raise ApiError(422, str(e)) from None
        return stored_json(store.create(project))

    @app.get("/api/blank-scenario")
    def new_blank_scenario(name: str = "New scenario", dues: str = "0") -> dict[str, Any]:
        """A blank funding plan, its dues starting at the project's current dues, for the
        new-scenario screen (spec 7.2)."""
        try:
            usable = _str(name).strip()  # no control characters, as in any project text
        except ValueError:
            usable = ""
        if not usable or len(name) > 200:
            raise ApiError(422, "a new scenario needs a usable name")
        try:
            return scenario_to_dict(blank_scenario(usable, str(_dec(dues))))
        except (TypeError, ValueError):
            raise ApiError(422, "the current dues should be a number") from None

    @app.get("/api/about")
    def about() -> dict[str, Any]:
        return {
            "data_folder": str(store.root),
            "version": version("hoaforecaster"),
            "can_restart": on_restart is not None,
        }

    @app.post("/api/restart", status_code=202)
    def restart() -> JSONResponse:
        """Stop this server so the launcher starts a fresh one – after this answer is sent."""
        if on_restart is None:
            raise ApiError(409, "this copy of the app cannot restart itself – start it again")
        return JSONResponse(
            {"restarting": True}, status_code=202, background=BackgroundTask(on_restart)
        )

    @app.post(STOP_PATH, status_code=202)
    def stop() -> JSONResponse:
        """Stop this server for good – the app was started again. After this answer is sent."""
        assert on_stop is not None  # given with the key, and nothing passes the guard without one
        return JSONResponse({"stopping": True}, status_code=202, background=BackgroundTask(on_stop))

    @app.get("/api/projects/{project_id}")
    def get_project(project_id: str) -> dict[str, Any]:
        return stored_json(store.get(project_id))

    @app.put("/api/projects/{project_id}")
    async def save_project(project_id: str, request: Request) -> dict[str, Any]:
        body = await body_json(request)
        project = await run_in_threadpool(parse_project, body.get("project"))
        base = revision(body.get("base_revision"))
        # off the event loop – a save reads the project back, and may upgrade an older file
        return stored_json(await run_in_threadpool(store.save, project_id, project, base))

    @app.post("/api/projects/{project_id}/adopt")
    async def adopt(project_id: str, request: Request) -> dict[str, Any]:
        """Adopt a scenario as the board's plan (spec 5.2)."""
        body = await body_json(request)
        name, note, when = body.get("name"), body.get("note", ""), body.get("date")
        if not isinstance(name, str) or not isinstance(note, str) or not isinstance(when, str):
            raise ApiError(422, "an adoption needs the scenario's name, a date and a note")
        try:
            adopted_on = adoption_date(when)
        except ValueError:
            raise ApiError(422, "the adoption date is not a date") from None
        if len(note) > MAX_NOTE or any(ord(c) < 32 and c not in "\t\n\r" for c in note):
            raise ApiError(422, "the adoption note is too long or holds control characters")
        base = revision(body.get("base_revision"))
        stored = await run_in_threadpool(store.adopt, project_id, name, adopted_on, note, base)
        return stored_json(stored)

    @app.post("/api/projects/{project_id}/dismiss-notes")
    async def dismiss_notes(project_id: str, request: Request) -> dict[str, Any]:
        """The upgrade notes have been read (spec 8.2)."""
        body = await body_json(request)
        base = revision(body.get("base_revision"))
        return stored_json(await run_in_threadpool(store.dismiss_notes, project_id, base))

    @app.post("/api/projects/{project_id}/unadopt")
    async def unadopt(project_id: str, request: Request) -> dict[str, Any]:
        """Un-adopt the current adopted plan (spec 5.2)."""
        body = await body_json(request)
        base = revision(body.get("base_revision"))
        return stored_json(await run_in_threadpool(store.unadopt, project_id, base))

    @app.delete("/api/projects/{project_id}", status_code=204)
    def delete_project(project_id: str) -> Response:
        store.delete(project_id)
        return Response(status_code=204)

    @app.get("/api/projects/{project_id}/results")
    def project_results(project_id: str) -> dict[str, Any]:
        return {"scenarios": _results(store.get(project_id).project)}

    # ------------------------------------------------------------ live results

    @app.post("/api/run")
    async def run_scenario(request: Request) -> dict[str, Any]:
        """One scenario as it is being edited, for the live results (spec 7.2)."""
        body = await body_json(request)
        try:
            scenario = scenario_from_dict(body.get("scenario") or {})
            # one on the project's facts gets them sent alongside, as they are being edited
            if scenario.facts is None and body.get("facts") is not None:
                scenario = replace(scenario, facts=facts_from_dict(body["facts"]))
        except ProjectFormatError as e:
            raise ApiError(422, str(e)) from None
        try:
            return result_json(run(scenario))
        except InvalidInputs as e:
            raise ApiError(422, "the inputs have problems", e.problems) from None

    @app.post("/api/run-project")
    async def run_project(request: Request) -> dict[str, Any]:
        """Every scenario of a project as it is being edited – the project's facts and expenses
        screens show each scenario's key results (spec 7.1)."""
        body = await body_json(request)
        # off the event loop – a large project's every scenario takes a moment
        project = await run_in_threadpool(parse_project, body.get("project"))
        return await run_in_threadpool(_project_run, project)

    # ------------------------------------------------------------ export and import

    @app.get("/api/projects/{project_id}/export.json")
    def export_project(project_id: str) -> Response:
        stored = store.get(project_id)
        return Response(
            store.export_bytes(project_id),
            media_type="application/json",
            headers={"Content-Disposition": _download_name(stored.project.name, ".json")},
        )

    @app.get("/api/projects/{project_id}/export.xlsx")
    def export_xlsx(project_id: str, scenario: list[str] = Query(default=[])) -> Response:  # noqa: B008
        stored = store.get(project_id)
        project = stored.project
        names = scenario or [s.name for s in project.scenarios]
        try:
            data = export_workbook(project, None, names, dollar_axis(project, names))
        except ValueError as e:
            raise ApiError(422, str(e)) from None
        return Response(
            data,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": _download_name(project.name, ".xlsx")},
        )

    @app.post("/api/import/project", status_code=201)
    async def import_project(request: Request) -> dict[str, Any]:
        data = await request.body()
        # parsed off the event loop, so a slow file never holds up other requests
        return stored_json(await run_in_threadpool(store.import_bytes, data))

    @app.post("/api/import/workbook", status_code=201)
    async def import_workbook(request: Request) -> dict[str, Any]:
        data = await request.body()  # held in memory only; BodyLimit has capped it
        try:
            project = await run_in_threadpool(read_workbook, data)
        except WorkbookFormatError as e:
            raise ApiError(422, str(e)) from None
        return stored_json(store.create(project))

    # ------------------------------------------------------------ the front end

    if static_dir is not None:
        page = (
            (static_dir / "index.html")
            .read_text(encoding="utf-8")
            .replace(TOKEN_PLACEHOLDER, token)
        )
        # Every file of the build, listed once at start-up. A request is served only on an
        # exact match, so no text from a request ever reaches the file system – not "..",
        # not a drive letter, not a Windows network path.
        files = {
            f.relative_to(static_dir).as_posix(): f
            for f in static_dir.rglob("*")
            if f.is_file() and f.name != "index.html"
        }

        @app.get("/{path:path}", include_in_schema=False)
        def front_end(path: str) -> Response:
            if path.startswith("api/"):
                raise ApiError(404, "no such address")
            if path in files:
                return FileResponse(files[path])
            # every other address is a screen of the single-page app – serve it the token
            return HTMLResponse(page, headers={"Cache-Control": "no-store"})

    return app
