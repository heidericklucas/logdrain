from collections.abc import AsyncIterator

import httpx
import pytest_asyncio

from logdrain.app import create_app
from logdrain.config import Settings
from logdrain.db import create_all, drop_all, make_engine


@pytest_asyncio.fixture
async def client(database_url: str) -> AsyncIterator[httpx.AsyncClient]:
    engine = make_engine(database_url)
    await drop_all(engine)
    await create_all(engine)
    await engine.dispose()

    app = create_app(Settings(database_url=database_url))
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as http_client:
        yield http_client


async def test_health(client: httpx.AsyncClient):
    response = await client.get("/health")
    assert response.json() == {"status": "ok"}


async def test_ingest_then_list_templates(client: httpx.AsyncClient):
    response = await client.post(
        "/v1/ingest",
        json={"lines": ["Connection from 10.0.0.5 closed", "Connection from 10.0.0.6 closed"]},
    )
    assert response.status_code == 200
    results = response.json()["results"]
    assert results[0]["is_new"] is True
    assert results[1]["is_new"] is False

    templates = await client.get("/v1/templates")
    assert templates.status_code == 200
    body = templates.json()
    assert len(body) == 1
    assert body[0]["template"] == "Connection from <IP> closed"
    assert body[0]["count"] == 2
