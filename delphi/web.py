"""Minimal web/UI/API, designed for Cloudera proxy or localhost Docker use."""
from __future__ import annotations

import json
from urllib.parse import urlsplit

from fastapi import BackgroundTasks, FastAPI, HTTPException, Query, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from delphi import logs
from delphi.config import ROOT, Settings
from delphi.evaluators.catalog import EvaluatorDefinition
from delphi.evaluators.engines import INVARIANTS
from delphi.llm import build_request
from delphi.models import Evidence, LLMCall, RerunRequest, ReviewRequest, ReviewTicket
from delphi.service import ReviewService
from delphi.storage import ReviewStore

settings = Settings.from_env()
logs.install(settings.data_dir)
store = ReviewStore(settings.data_dir)
store.recover()
service = ReviewService(settings, store)
app = FastAPI(title="Delphi — Engineering Review", version="0.1.0", docs_url="/api/docs", redoc_url=None)
templates = Jinja2Templates(directory=str(ROOT / "delphi/templates"))
app.state.service = service
app.state.store = store


@app.get("/healthz")
def healthz():
    return {"status": "ok", "app": "delphi", "version": "0.1.0"}


def _evaluator_choices() -> list[dict]:
    """Every evaluator with its versions (newest first), for version pickers."""
    catalog = app.state.service.catalog
    return [{"id": i, "name": catalog.latest(i).name, "stage": catalog.latest(i).stage,
             "versions": [d.version for d in catalog.versions(i)]} for i in catalog.ids()]


def _form_versions(form) -> dict[str, str] | None:
    """Form fields named `evaluator.<id>`; blank means latest."""
    chosen = {key.removeprefix("evaluator."): str(value) for key, value in form.items()
              if key.startswith("evaluator.") and value}
    return chosen or None


@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    return templates.TemplateResponse(request, "index.html", {
        "reviews": app.state.store.latest(), "evaluators": _evaluator_choices(),
        "llm_enabled": app.state.service.settings.llm_enabled,
    })


def _submit(repository_url: str, branch: str | None, tasks: BackgroundTasks,
            evaluator_versions: dict[str, str] | None = None) -> ReviewTicket:
    try:
        ticket_id = app.state.service.start(repository_url, branch, evaluator_versions)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    tasks.add_task(app.state.service.run, ticket_id, branch or None, evaluator_versions)
    ticket = app.state.store.get(ticket_id)
    assert ticket is not None
    return ticket


def _rerun(review_id: str, tasks: BackgroundTasks,
           evaluator_versions: dict[str, str] | None) -> ReviewTicket:
    try:
        ticket_id, run_args = app.state.service.start_rerun(review_id, evaluator_versions)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    tasks.add_task(app.state.service.run, ticket_id, None, **run_args)
    ticket = app.state.store.get(ticket_id)
    assert ticket is not None
    return ticket


@app.post("/reviews")
async def submit_html(request: Request, tasks: BackgroundTasks):
    form = await request.form()
    repository_url = str(form.get("repository_url", ""))
    if not repository_url:
        raise HTTPException(422, "Repository URL is required")
    branch = str(form.get("branch", "")) or None
    ticket = _submit(repository_url, branch, tasks, _form_versions(form))
    return RedirectResponse(f"/reviews/{ticket.review_id}", status_code=status.HTTP_303_SEE_OTHER)


@app.post("/reviews/{review_id}/rerun")
async def rerun_html(review_id: str, request: Request, tasks: BackgroundTasks):
    ticket = _rerun(review_id, tasks, _form_versions(await request.form()))
    return RedirectResponse(f"/reviews/{ticket.review_id}", status_code=status.HTTP_303_SEE_OTHER)


@app.get("/reviews/{review_id}", response_class=HTMLResponse)
def review_detail(request: Request, review_id: str):
    ticket = app.state.store.get(review_id)
    if ticket is None:
        raise HTTPException(404, "Review not found")
    evidence = {e.id: e for e in ticket.report.evidence} if ticket.report else {}
    catalog = app.state.service.catalog
    # Compare what the review ran with what is on disk now: edited or removed definitions
    # mean a re-run of that version would not reproduce the original.
    used = []
    for ref in (ticket.report.evaluators if ticket.report else []):
        current = catalog.get(ref.id, ref.version)
        used.append({"ref": ref, "available": current is not None,
                     "changed": current is not None and current.digest != ref.digest})
    return templates.TemplateResponse(request, "review.html", {
        "ticket": ticket, "evidence_by_id": evidence, "used": used,
        "evaluators": _evaluator_choices(), "llm_enabled": app.state.service.settings.llm_enabled,
        "ran_versions": ticket.report.evaluator_versions if ticket.report else {},
    })


@app.post("/api/reviews", response_model=ReviewTicket, status_code=202)
def submit_api(payload: ReviewRequest, tasks: BackgroundTasks):
    return _submit(payload.repository_url, payload.branch, tasks, payload.evaluator_versions)


@app.post("/api/reviews/{review_id}/rerun", response_model=ReviewTicket, status_code=202)
def rerun_api(review_id: str, payload: RerunRequest, tasks: BackgroundTasks):
    """Re-run a completed review at the same commit; omitted evaluators use their latest version."""
    return _rerun(review_id, tasks, payload.evaluator_versions)


@app.get("/api/reviews/{review_id}", response_model=ReviewTicket)
def get_review(review_id: str):
    ticket = app.state.store.get(review_id)
    if ticket is None:
        raise HTTPException(404, "Review not found")
    return ticket


@app.get("/api/reviews", response_model=list[ReviewTicket])
def list_reviews():
    return app.state.store.latest()


def _completed_or_404(review_id: str) -> ReviewTicket:
    ticket = app.state.store.get(review_id)
    if ticket is None:
        raise HTTPException(404, "Review not found")
    return ticket


def _pretty_json(text: str | None) -> str | None:
    """Indent JSON text for display; leave anything else as it was."""
    if not text:
        return text
    try:
        return json.dumps(json.loads(text), indent=2)
    except ValueError:
        return text


@app.get("/reviews/{review_id}/llm", response_class=HTMLResponse)
def llm_calls_page(request: Request, review_id: str):
    ticket = _completed_or_404(review_id)
    calls = app.state.store.llm_calls(review_id)
    return templates.TemplateResponse(request, "llm_calls.html", {
        "ticket": ticket, "calls": calls, "summary": ticket.report.llm_usage if ticket.report else None,
        "pretty": _pretty_json,
    })


@app.get("/api/reviews/{review_id}/llm-calls", response_model=list[LLMCall])
def get_llm_calls(review_id: str):
    _completed_or_404(review_id)
    return app.state.store.llm_calls(review_id)


def _llm_runs(limit: int = 200) -> list[ReviewTicket]:
    return [t for t in app.state.store.latest(limit) if t.report and t.report.llm_usage]


@app.get("/llm", response_class=HTMLResponse)
def llm_runs_page(request: Request):
    return templates.TemplateResponse(request, "llm_runs.html", {"runs": _llm_runs()})


@app.get("/api/llm/runs")
def get_llm_runs():
    return [{"review_id": t.review_id, "repository_url": t.repository_url,
             "revision": t.report.revision, "created_at": t.created_at,
             "rerun_of": t.report.rerun_of, **t.report.llm_usage.model_dump()}
            for t in _llm_runs()]


@app.get("/llm/compare", response_class=HTMLResponse)
def llm_compare_page(request: Request, ids: list[str] = Query(default=[])):
    runs = []
    for review_id in dict.fromkeys(ids):
        ticket = app.state.store.get(review_id)
        if ticket and ticket.report and ticket.report.llm_usage:
            calls = {c.principle_id: c for c in app.state.store.llm_calls(review_id)}
            runs.append({"ticket": ticket, "usage": ticket.report.llm_usage, "calls": calls})
    if len(runs) < 2:
        raise HTTPException(422, "Choose at least two LLM-assisted reviews to compare")
    principles = app.state.service.doctrine.principles
    disagreements = {p["id"] for p in principles
                     if len({(r["calls"].get(p["id"]).final_status if r["calls"].get(p["id"]) else None)
                             for r in runs}) > 1}
    return templates.TemplateResponse(request, "llm_compare.html", {
        "runs": runs, "principles": principles, "disagreements": disagreements,
        "same_commit": len({r["ticket"].report.revision for r in runs}) == 1,
        "same_repo": len({r["ticket"].repository_url for r in runs}) == 1,
    })


LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR")


def _log_entries(review: str | None, level: str | None) -> list[dict]:
    level = level.upper() if level and level.upper() in LOG_LEVELS else None
    return logs.recent(app.state.service.settings.data_dir,
                       review_id=review or None, min_level=level)


@app.get("/logs", response_class=HTMLResponse)
def logs_page(request: Request, review: str | None = None, level: str | None = None):
    return templates.TemplateResponse(request, "logs.html", {
        "entries": _log_entries(review, level), "review": review or "",
        "level": (level or "").upper(), "levels": LOG_LEVELS,
    })


@app.get("/api/logs")
def get_logs(review: str | None = None, level: str | None = None):
    return _log_entries(review, level)


def _definition_dict(definition: EvaluatorDefinition) -> dict:
    return {
        "id": definition.id, "version": definition.version, "name": definition.name,
        "stage": definition.stage, "implementation": definition.implementation,
        "released": definition.released, "summary": definition.summary,
        "changes": definition.changes, "sha256": definition.digest, "config": definition.config,
        "invariants": list(INVARIANTS.get(definition.implementation, ())),
    }


def _runtime(definition: EvaluatorDefinition) -> dict | None:
    """Deployment settings that affect the LLM stage. Never includes the API key itself."""
    if definition.stage != "refinement":
        return None
    current = app.state.service.settings
    host = urlsplit(current.llm_base_url).hostname if current.llm_base_url else None
    return {"enabled": current.llm_enabled, "model": current.llm_model or None,
            "endpoint_host": host, "timeout_seconds": current.llm_timeout_seconds,
            "api_key_configured": bool(current.llm_api_key)}


def _example_request(definition: EvaluatorDefinition) -> dict | None:
    """What the LLM stage sends for one principle, built by the same code as real calls."""
    if definition.stage != "refinement":
        return None
    sample = Evidence(
        id="ev-0123456789abcdef", kind="output_validation", description="Example evidence",
        path="src/app.py", line_start=42, line_end=42,
        excerpt="answer = AnswerSchema.model_validate_json(raw_output)",
        collector="regex-source-signals",
    )
    doctrine = app.state.service.doctrine
    principle = next(p for p in doctrine.principles if p["id"] == "P02")
    body = build_request(definition, app.state.service.settings.llm_model or "<DELPHI_LLM_MODEL>",
                         principle, [sample])
    messages = body.pop("messages")
    return {"params": json.dumps(body, indent=2), "system": messages[0]["content"],
            "user": json.dumps(json.loads(messages[1]["content"]), indent=2)}


def _definition_or_404(evaluator_id: str, version: str | None) -> EvaluatorDefinition:
    catalog = app.state.service.catalog
    if evaluator_id not in catalog.ids():
        raise HTTPException(404, "Evaluator not found")
    definition = catalog.get(evaluator_id, version) if version else catalog.latest(evaluator_id)
    if definition is None:
        raise HTTPException(404, "Evaluator version not found")
    return definition


@app.get("/evaluators", response_class=HTMLResponse)
def evaluators_page(request: Request):
    catalog = app.state.service.catalog
    return templates.TemplateResponse(request, "evaluators.html", {
        "evaluators": [{"latest": catalog.latest(i), "versions": catalog.versions(i)}
                       for i in catalog.ids()],
        "llm_enabled": app.state.service.settings.llm_enabled,
    })


@app.get("/evaluators/{evaluator_id}", response_class=HTMLResponse)
def evaluator_page(request: Request, evaluator_id: str, version: str | None = None):
    definition = _definition_or_404(evaluator_id, version)
    return templates.TemplateResponse(request, "evaluator.html", {
        "d": definition, "versions": app.state.service.catalog.versions(evaluator_id),
        "is_latest": definition == app.state.service.catalog.latest(evaluator_id),
        "invariants": INVARIANTS.get(definition.implementation, ()),
        "runtime": _runtime(definition), "example": _example_request(definition),
    })


@app.get("/api/evaluators")
def list_evaluators():
    catalog = app.state.service.catalog
    return [{"id": i, "name": catalog.latest(i).name, "stage": catalog.latest(i).stage,
             "latest": catalog.latest(i).version,
             "versions": [d.version for d in catalog.versions(i)]} for i in catalog.ids()]


@app.get("/api/evaluators/{evaluator_id}/{version}")
def get_evaluator(evaluator_id: str, version: str):
    definition = _definition_or_404(evaluator_id, version)
    return {**_definition_dict(definition), "runtime": _runtime(definition)}


@app.get("/api/doctrine")
def get_doctrine():
    doctrine = app.state.service.doctrine
    return {"id": doctrine.identifier, "version": doctrine.version, "sha256": doctrine.digest,
            "principles": list(doctrine.principles)}

from fastapi.staticfiles import StaticFiles  # noqa: E402
app.mount("/static", StaticFiles(directory=str(ROOT / "delphi/static")), name="static")
