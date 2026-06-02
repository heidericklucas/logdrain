from __future__ import annotations

from collections.abc import Callable, Iterable
from datetime import datetime

from sqlalchemy import func, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from .anomaly import EwmaDetector
from .clock import Clock, SystemClock
from .drain import Drain, LogCluster
from .events import Broadcaster, Event
from .masking import mask
from .models import Anomaly, Template


class MinerService:
    """The ingest pipeline: mask → Drain → persist → (on a minute roll) EWMA anomaly check.

    Per-template per-minute counts are kept in memory; when a template's minute rolls over, the
    finalized count is fed to that template's EWMA detector and a `rate_anomaly` is emitted if it
    breaks the baseline. A `new_template` is emitted the first time any pattern is seen.
    """

    def __init__(
        self,
        sessionmaker: async_sessionmaker[AsyncSession],
        broadcaster: Broadcaster,
        *,
        clock: Clock | None = None,
        drain: Drain | None = None,
        detector_factory: Callable[[], EwmaDetector] | None = None,
    ) -> None:
        self._sm = sessionmaker
        self._bus = broadcaster
        self._clock: Clock = clock or SystemClock()
        self._drain = drain or Drain()
        self._make_detector: Callable[[], EwmaDetector] = detector_factory or EwmaDetector
        self._detectors: dict[int, EwmaDetector] = {}
        self._buckets: dict[int, tuple[int, int]] = {}

    @property
    def drain(self) -> Drain:
        return self._drain

    async def ingest(self, line: str, at: datetime | None = None) -> tuple[LogCluster, bool]:
        moment = at or self._clock.now()
        cluster, is_new = self._drain.add(mask(line))

        async with self._sm() as session:
            await self._persist(session, cluster, line, is_new=is_new)
            await session.commit()

        if is_new:
            await self._bus.publish(
                Event("new_template", {"cluster_id": cluster.cluster_id, "template": cluster.template})
            )

        await self._track_rate(cluster.cluster_id, moment)
        return cluster, is_new

    async def ingest_many(
        self, lines: Iterable[str], at: datetime | None = None
    ) -> list[tuple[LogCluster, bool]]:
        return [await self.ingest(line, at) for line in lines]

    async def _persist(
        self, session: AsyncSession, cluster: LogCluster, line: str, *, is_new: bool
    ) -> None:
        if is_new:
            session.add(
                Template(
                    cluster_id=cluster.cluster_id,
                    template=cluster.template,
                    token_count=len(cluster.tokens),
                    count=1,
                    example_line=line,
                )
            )
        else:
            await session.execute(
                update(Template)
                .where(Template.cluster_id == cluster.cluster_id)
                .values(template=cluster.template, count=Template.count + 1, last_seen=func.now())
            )

    async def _track_rate(self, cluster_id: int, moment: datetime) -> None:
        minute = int(moment.timestamp() // 60)
        prev = self._buckets.get(cluster_id)

        if prev is None or prev[0] == minute:
            running = (prev[1] if prev else 0) + 1
            self._buckets[cluster_id] = (minute, running)
            return

        # The minute rolled: finalize the previous bucket and score it.
        finalized = float(prev[1])
        detector = self._detectors.setdefault(cluster_id, self._make_detector())
        z = detector.update(finalized)
        if z is not None:
            await self._emit_anomaly(cluster_id, z, finalized, detector.mean)
        self._buckets[cluster_id] = (minute, 1)

    async def _emit_anomaly(
        self, cluster_id: int, z_score: float, observed: float, baseline: float
    ) -> None:
        async with self._sm() as session:
            session.add(
                Anomaly(
                    cluster_id=cluster_id,
                    kind="rate_anomaly",
                    z_score=z_score,
                    observed=observed,
                    baseline=baseline,
                )
            )
            await session.commit()
        await self._bus.publish(
            Event(
                "rate_anomaly",
                {
                    "cluster_id": cluster_id,
                    "z_score": round(z_score, 2),
                    "observed": observed,
                    "baseline": round(baseline, 2),
                },
            )
        )
