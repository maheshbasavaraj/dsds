"""FastAPI web app for Data Structure Design Studio."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from dsds.cases import all_cases, get_case
from dsds.web import store
from dsds.web.serialize import (
    case_playable,
    case_summary,
    grade_choice,
    grade_session,
    resume_payload,
)

STATIC_DIR = Path(__file__).resolve().parent / "static"
VERSION = "0.3.0"

TAGS_METADATA = [
    {"name": "meta", "description": "Health and module metadata."},
    {"name": "cases", "description": "Browse the case catalog and load a playable case (answers stripped)."},
    {"name": "answers", "description": "Grade a single decision or a whole session."},
    {"name": "sessions", "description": "Server-side save/resume of an in-progress play session (SQLite)."},
]

app = FastAPI(
    title="Data Structure Design Studio",
    description=(
        "Scored decision simulator for learning data structures through engineering "
        "judgment. Six cases, each a sequence of 3–4 option decisions scored 1–5."
    ),
    version=VERSION,
    openapi_tags=TAGS_METADATA,
)


class AnswerIn(BaseModel):
    decision_id: str = Field(..., min_length=1, max_length=80)
    choice_key: str = Field(..., min_length=1, max_length=2)


class SessionIn(BaseModel):
    answers: list[AnswerIn] = Field(default_factory=list, max_length=200)


class SavedSessionIn(SessionIn):
    """Play session payload: answers so far plus the resume cursor."""

    step_index: int = Field(0, ge=0, le=500)
    stage: int | None = Field(None, ge=1)


def _case_or_404(case_id: str):
    try:
        return get_case(case_id)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e


@app.get("/api/health", tags=["meta"], summary="Module health, version and case count")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "service": "dsds",
        "version": app.version,
        "case_count": len(all_cases()),
    }


@app.get("/api/cases", tags=["cases"], summary="List all cases in curriculum order")
def list_cases() -> dict[str, Any]:
    return {"cases": [case_summary(c) for c in all_cases()]}


@app.get("/api/cases/{case_id}", tags=["cases"], summary="Load a playable case (no scores spoilers)")
def get_playable_case(case_id: str) -> dict[str, Any]:
    return case_playable(_case_or_404(case_id))


@app.post("/api/cases/{case_id}/answer", tags=["answers"], summary="Grade one decision choice")
def answer_one(case_id: str, body: AnswerIn) -> dict[str, Any]:
    case = _case_or_404(case_id)
    try:
        return grade_choice(case, body.decision_id, body.choice_key)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


@app.post("/api/cases/{case_id}/complete", tags=["answers"], summary="Grade a full session and return the report")
def complete_session(case_id: str, body: SessionIn) -> dict[str, Any]:
    case = _case_or_404(case_id)
    try:
        payload = [{"decision_id": a.decision_id, "choice_key": a.choice_key} for a in body.answers]
        return grade_session(case, payload)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


@app.post(
    "/api/cases/{case_id}/session",
    tags=["sessions"],
    summary="Save the graded in-progress session (answers + resume cursor)",
    status_code=200,
)
def save_session(case_id: str, body: SavedSessionIn) -> dict[str, Any]:
    case = _case_or_404(case_id)
    try:
        payload = [{"decision_id": a.decision_id, "choice_key": a.choice_key} for a in body.answers]
        resume = resume_payload(case, payload, step_index=body.step_index, stage=body.stage)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    saved_at = store.save_session(case_id, resume)
    return {
        "status": "saved",
        "case_id": case_id,
        "answers": len(resume["answers"]),
        "step_index": resume["step_index"],
        "stage": resume["stage"],
        "saved_at": saved_at,
    }


@app.get(
    "/api/cases/{case_id}/session",
    tags=["sessions"],
    summary="Restore the saved session for a case (404 when none)",
)
def get_saved_session(case_id: str) -> dict[str, Any]:
    _case_or_404(case_id)
    saved = store.load_session(case_id)
    if saved is None:
        raise HTTPException(status_code=404, detail=f"No saved session for '{case_id}'")
    return {**saved, "status": "found"}


@app.delete(
    "/api/cases/{case_id}/session",
    tags=["sessions"],
    summary="Delete the saved session for a case",
)
def delete_saved_session(case_id: str) -> dict[str, Any]:
    _case_or_404(case_id)
    removed = store.delete_session(case_id)
    return {"status": "deleted" if removed else "absent", "case_id": case_id}


# Static SPA
if STATIC_DIR.is_dir():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


def _index_response() -> FileResponse:
    index_path = STATIC_DIR / "index.html"
    if not index_path.is_file():
        raise HTTPException(
            status_code=500,
            detail="Frontend not built (missing static/index.html)",
        )
    return FileResponse(index_path)


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return _index_response()


@app.get("/play/{case_id}", include_in_schema=False)
def play_page(case_id: str) -> FileResponse:
    # SPA shell; client loads case by id
    return _index_response()


@app.get("/{full_path:path}", include_in_schema=False)
def spa_fallback(full_path: str, response: Response) -> FileResponse:
    """Serve SPA for client-side routes; never shadow /api/*."""
    if full_path.startswith("api/") or full_path.startswith("static/"):
        raise HTTPException(status_code=404, detail="Not found")
    return _index_response()
