"""FastAPI application factory for AI QualityLab."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from qualitylab import __version__
from qualitylab.answering import AnswerService
from qualitylab.evaluation import EvaluationRunner, RunHistory


STATIC_DIR = Path(__file__).parent / "static"


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    mode: Literal["demo", "llm"] = "demo"


class EvaluationRequest(BaseModel):
    mode: Literal["demo", "llm"] = "demo"


def create_app(db_path: Path | None = None) -> FastAPI:
    configured_db = db_path
    if configured_db is None and os.getenv("QUALITYLAB_DB"):
        configured_db = Path(os.environ["QUALITYLAB_DB"])
    service = AnswerService()
    history = RunHistory(configured_db)
    runner = EvaluationRunner(service=service, history=history)

    app = FastAPI(
        title="AI QualityLab",
        version=__version__,
        description="Grounded answers and reproducible checks over fictional manuals.",
    )
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    @app.get("/", include_in_schema=False)
    async def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/api/health")
    async def health() -> dict[str, str]:
        return {"status": "ok", "version": __version__}

    @app.get("/api/manuals")
    async def manuals() -> list[dict[str, str]]:
        return service.store.list_manuals()

    @app.post("/api/ask")
    async def ask(request: AskRequest) -> dict[str, object]:
        try:
            return service.ask(request.question, mode=request.mode).to_dict()
        except (RuntimeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/evaluations")
    async def evaluate(request: EvaluationRequest) -> dict[str, object]:
        try:
            return runner.run(mode=request.mode)
        except (RuntimeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/runs")
    async def runs(limit: int = 20) -> list[dict[str, object]]:
        return history.list(limit=min(max(limit, 1), 100))

    @app.get("/api/runs/{run_id}")
    async def run_detail(run_id: str) -> dict[str, object]:
        run = history.get(run_id)
        if run is None:
            raise HTTPException(status_code=404, detail="Evaluation run not found")
        return run

    return app


app = create_app()

