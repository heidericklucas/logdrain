from __future__ import annotations

import os
from collections.abc import AsyncIterator, Iterator

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from logdrain.db import create_all, drop_all, make_engine, make_sessionmaker


@pytest.fixture(scope="session")
def database_url() -> Iterator[str]:
    env = os.environ.get("LOGDRAIN_TEST_PG")
    if env:
        yield env
        return
    from testcontainers.postgres import PostgresContainer

    with PostgresContainer("postgres:17", driver="asyncpg") as postgres:
        yield postgres.get_connection_url()


@pytest_asyncio.fixture
async def sessionmaker(database_url: str) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    engine = make_engine(database_url)
    await drop_all(engine)
    await create_all(engine)
    yield make_sessionmaker(engine)
    await engine.dispose()
