from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from logdrain.anomaly import EwmaDetector
from logdrain.events import Broadcaster
from logdrain.models import Anomaly, Template
from logdrain.service import MinerService

BASE = datetime(2026, 1, 1, tzinfo=UTC)


async def test_ingest_clusters_and_persists_templates(sessionmaker):
    service = MinerService(sessionmaker, Broadcaster())

    await service.ingest("Connection from 10.0.0.1 closed")
    await service.ingest("Connection from 10.0.0.2 closed")

    async with sessionmaker() as session:
        rows = (await session.execute(select(Template))).scalars().all()

    assert len(rows) == 1
    assert rows[0].count == 2
    assert rows[0].template == "Connection from <IP> closed"


async def test_a_rate_spike_emits_and_persists_an_anomaly(sessionmaker):
    service = MinerService(
        sessionmaker,
        Broadcaster(),
        detector_factory=lambda: EwmaDetector(warmup=4, z_threshold=3.0),
    )
    line = "Worker processed job 1"
    baseline = [5, 7, 6, 8, 5, 7, 6]

    for minute, count in enumerate(baseline):
        moment = BASE + timedelta(minutes=minute)
        for _ in range(count):
            await service.ingest(line, at=moment)

    spike_minute = BASE + timedelta(minutes=len(baseline))
    for _ in range(80):
        await service.ingest(line, at=spike_minute)

    # A later minute closes the spike's bucket, which is when the anomaly is scored.
    await service.ingest(line, at=BASE + timedelta(minutes=len(baseline) + 1))

    async with sessionmaker() as session:
        anomalies = (await session.execute(select(Anomaly))).scalars().all()

    assert len(anomalies) >= 1
    assert anomalies[0].kind == "rate_anomaly"
    assert anomalies[0].observed == 80
