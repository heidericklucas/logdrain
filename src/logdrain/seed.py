"""A bundled sample corpus so the live demo forms templates and fires an anomaly within
seconds, with no external data. Timestamps are synthetic so the per-minute anomaly detection
is deterministic regardless of wall-clock time.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

from .service import MinerService

_SEED_BASE = datetime(2026, 1, 1, 0, 0, 0, tzinfo=UTC)
_BASELINE_MINUTES = 10
_WORKER_NOISE = [0, 2, 1, 3, 0, 2, 1, 2, 0, 3]  # extra worker lines/min → baseline variance
_SPIKE = 60


def _uuid(i: int) -> str:
    h = f"{i:032x}"
    return f"{h[0:8]}-{h[8:12]}-{h[12:16]}-{h[16:20]}-{h[20:32]}"


def _lines_for(i: int) -> list[str]:
    return [
        f"Accepted connection from 10.0.0.{i} port 22",
        f"GET /api/users/{i * 10} 200 in {i * 3} ms",
        f"User u{i} logged in from session {_uuid(i)}",
        f"Cache miss for key product:{i * 7}",
        f"Worker 3 processed job {i * 1000} in {i * 5} ms",
        f"Disk usage on /var/lib/data at {40 + i}%",
    ]


def sample_corpus() -> list[str]:
    """A deterministic set of raw lines spanning every template (used by the golden test)."""
    lines: list[str] = []
    for i in range(1, 6):
        lines.extend(_lines_for(i))
    return lines


def replay() -> Iterator[tuple[datetime, str]]:
    for minute in range(_BASELINE_MINUTES):
        ts = _SEED_BASE + timedelta(minutes=minute)
        for line in sample_corpus():
            yield ts, line
        for k in range(_WORKER_NOISE[minute]):
            yield ts, f"Worker 3 processed job {9000 + k} in {k + 1} ms"

    spike_ts = _SEED_BASE + timedelta(minutes=_BASELINE_MINUTES)
    for j in range(_SPIKE):
        yield spike_ts, f"Worker 3 processed job {j} in {j + 1} ms"

    tail_ts = _SEED_BASE + timedelta(minutes=_BASELINE_MINUTES + 1)
    for line in sample_corpus():
        yield tail_ts, line


async def seed_into(service: MinerService) -> int:
    count = 0
    for ts, line in replay():
        await service.ingest(line, at=ts)
        count += 1
    return count
