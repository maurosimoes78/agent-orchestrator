"""FastAPI application factory."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.requests import Request

from orchestrator import __version__
from orchestrator.api.sse import run_event_stream
from orchestrator.container import Container
from orchestrator.domain.run import Run


class CreateRunRequest(BaseModel):
    task: str = Field(min_length=3, max_length=4000)


def create_app(container: Container) -> FastAPI:
    orchestrator = container.orchestrator

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        await container.aclose()

    app = FastAPI(title="Agent Orchestrator", version=__version__, lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(container.settings.cors_origins),
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )

    def find_run(run_id: str) -> Run:
        run = orchestrator.get(run_id)
        if run is None:
            raise HTTPException(status_code=404, detail=f"run '{run_id}' not found")
        return run

    @app.get("/api/health")
    async def health() -> dict[str, str]:
        return {"status": "ok", "version": __version__}

    @app.get("/api/config")
    async def config() -> dict[str, Any]:
        return {
            "architect": container.architect_provider.label,
            "worker": container.worker_provider.label,
            "worker_concurrency": container.settings.worker_concurrency,
            "max_attempts": container.settings.max_attempts,
        }

    @app.post("/api/runs", status_code=202)
    async def create_run(body: CreateRunRequest) -> dict[str, Any]:
        return orchestrator.start(body.task.strip()).to_dict()

    @app.get("/api/runs")
    async def list_runs() -> list[dict[str, Any]]:
        return [run.summary() for run in orchestrator.runs()]

    @app.get("/api/runs/{run_id}")
    async def get_run(run_id: str) -> dict[str, Any]:
        return find_run(run_id).to_dict()

    @app.get("/api/runs/{run_id}/events")
    async def run_events(run_id: str, request: Request) -> StreamingResponse:
        run = find_run(run_id)
        return StreamingResponse(
            run_event_stream(container.bus, run, request.is_disconnected),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    dist = container.settings.frontend_dist
    if dist is not None and dist.is_dir():
        app.mount("/", StaticFiles(directory=dist, html=True), name="frontend")

    return app
