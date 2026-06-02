from __future__ import annotations

import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse
from sqlalchemy import select
from sse_starlette.sse import EventSourceResponse

from .anomaly import EwmaDetector
from .config import Settings
from .db import create_all, drop_all, make_engine, make_sessionmaker
from .drain import Drain
from .events import Broadcaster
from .models import Anomaly, Template
from .schemas import AnomalyOut, IngestRequest, IngestResponse, IngestResult, TemplateOut
from .seed import seed_into
from .service import MinerService

_STATIC = Path(__file__).parent / "static"


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    engine = make_engine(settings.database_url)
    sessionmaker = make_sessionmaker(engine)
    broadcaster = Broadcaster()
    drain = Drain(depth=settings.drain_depth, sim_threshold=settings.drain_similarity)

    def detector_factory() -> EwmaDetector:
        return EwmaDetector(
            alpha=settings.ewma_alpha,
            z_threshold=settings.ewma_z_threshold,
            warmup=settings.ewma_warmup,
        )

    service = MinerService(sessionmaker, broadcaster, drain=drain, detector_factory=detector_factory)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        if settings.seed_on_start:
            await drop_all(engine)
        await create_all(engine)
        if settings.seed_on_start:
            await seed_into(service)
        yield
        await engine.dispose()

    app = FastAPI(title="logdrain", summary="Streaming log pattern-miner", lifespan=lifespan)

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/v1/ingest", response_model=IngestResponse)
    async def ingest(request: IngestRequest) -> IngestResponse:
        results = [
            IngestResult(cluster_id=cluster.cluster_id, template=cluster.template, is_new=is_new)
            for cluster, is_new in await service.ingest_many(request.lines)
        ]
        return IngestResponse(results=results)

    @app.get("/v1/templates", response_model=list[TemplateOut])
    async def templates() -> list[TemplateOut]:
        async with sessionmaker() as session:
            rows = (
                await session.execute(select(Template).order_by(Template.count.desc()))
            ).scalars().all()
        return [TemplateOut.model_validate(row) for row in rows]

    @app.get("/v1/anomalies", response_model=list[AnomalyOut])
    async def anomalies() -> list[AnomalyOut]:
        async with sessionmaker() as session:
            rows = (
                await session.execute(select(Anomaly).order_by(Anomaly.detected_at.desc()))
            ).scalars().all()
        return [AnomalyOut.model_validate(row) for row in rows]

    @app.post("/v1/seed")
    async def seed() -> dict[str, int]:
        return {"ingested": await seed_into(service)}

    @app.get("/v1/stream")
    async def stream(request: Request) -> EventSourceResponse:
        async def generator() -> AsyncIterator[dict[str, str]]:
            async for event in broadcaster.subscribe():
                if await request.is_disconnected():
                    break
                yield {"event": event.type, "data": json.dumps(event.data)}

        return EventSourceResponse(generator())

    @app.get("/")
    async def index() -> FileResponse:
        return FileResponse(_STATIC / "index.html")

    app.state.service = service
    app.state.sessionmaker = sessionmaker
    app.state.broadcaster = broadcaster
    return app


app = create_app()
