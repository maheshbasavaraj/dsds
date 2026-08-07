"""FastAPI web app for Data Structure Design Studio."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from dsds.cases import all_cases, get_case
from dsds.web.serialize import case_playable, case_summary, grade_choice, grade_session

STATIC_DIR = Path(__file__).resolve().parent / "static"

app = FastAPI(
    title="Data Structure Design Studio",
    description="Scored decision simulator for learning data structures through engineering judgment.",
    version="0.2.0",
)


class AnswerIn(BaseModel):
    decision_id: str
    choice_key: str = Field(..., min_length=1, max_length=2)


class SessionIn(BaseModel):
    answers: list[AnswerIn]


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "dsds"}


@app.get("/api/cases")
def list_cases() -> dict[str, Any]:
    return {"cases": [case_summary(c) for c in all_cases()]}


@app.get("/api/cases/{case_id}")
def get_playable_case(case_id: str) -> dict[str, Any]:
    try:
        case = get_case(case_id)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    return case_playable(case)


@app.post("/api/cases/{case_id}/answer")
def answer_one(case_id: str, body: AnswerIn) -> dict[str, Any]:
    try:
        case = get_case(case_id)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    try:
        return grade_choice(case, body.decision_id, body.choice_key)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


@app.post("/api/cases/{case_id}/complete")
def complete_session(case_id: str, body: SessionIn) -> dict[str, Any]:
    try:
        case = get_case(case_id)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    try:
        payload = [{"decision_id": a.decision_id, "choice_key": a.choice_key} for a in body.answers]
        return grade_session(case, payload)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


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


@app.get("/")
def index() -> FileResponse:
    return _index_response()


@app.get("/play/{case_id}")
def play_page(case_id: str) -> FileResponse:
    # SPA shell; client loads case by id
    return _index_response()


@app.get("/{full_path:path}")
def spa_fallback(full_path: str) -> FileResponse:
    """Serve SPA for client-side routes; never shadow /api/*."""
    if full_path.startswith("api/") or full_path.startswith("static/"):
        raise HTTPException(status_code=404, detail="Not found")
    return _index_response()
