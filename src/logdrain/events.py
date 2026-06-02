"""A tiny in-process pub/sub used to fan events out to every connected SSE client."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any


@dataclass
class Event:
    type: str
    data: dict[str, Any]


class Broadcaster:
    def __init__(self, max_queue: int = 1000) -> None:
        self._subscribers: set[asyncio.Queue[Event]] = set()
        self._max_queue = max_queue

    async def publish(self, event: Event) -> None:
        for queue in list(self._subscribers):
            if queue.qsize() < self._max_queue:
                queue.put_nowait(event)
            # A slow client that fills its queue simply drops events rather than blocking ingest.

    async def subscribe(self) -> AsyncIterator[Event]:
        queue: asyncio.Queue[Event] = asyncio.Queue()
        self._subscribers.add(queue)
        try:
            while True:
                yield await queue.get()
        finally:
            self._subscribers.discard(queue)
