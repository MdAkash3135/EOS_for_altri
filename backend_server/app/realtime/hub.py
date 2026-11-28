"""Real-time fan-out. Services depend on the `EventPublisher` protocol; the
in-memory hub is one implementation (a Postgres LISTEN/NOTIFY or Redis
implementation can replace it for multiple backend replicas)."""

from __future__ import annotations

import asyncio
import json
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any, Protocol


class EventPublisher(Protocol):
    async def publish(self, team_id: str, event: dict[str, Any]) -> None: ...


class NullPublisher:
    async def publish(self, team_id: str, event: dict[str, Any]) -> None:  # pragma: no cover
        return None


@dataclass(eq=False)
class Subscriber:
    user_id: str
    queue: asyncio.Queue[str] = field(default_factory=lambda: asyncio.Queue(maxsize=256))


class InMemoryHub:
    """Per-team channels of subscribers with presence tracking."""

    def __init__(self) -> None:
        self._channels: dict[str, set[Subscriber]] = defaultdict(set)
        self._lock = asyncio.Lock()

    async def subscribe(self, team_id: str, user_id: str) -> Subscriber:
        sub = Subscriber(user_id)
        async with self._lock:
            self._channels[team_id].add(sub)
        await self._publish_presence(team_id)
        return sub

    async def unsubscribe(self, team_id: str, sub: Subscriber) -> None:
        async with self._lock:
            self._channels[team_id].discard(sub)
        await self._publish_presence(team_id)

    def online_user_ids(self, team_id: str) -> list[str]:
        return sorted({s.user_id for s in self._channels.get(team_id, ())})

    async def publish(self, team_id: str, event: dict[str, Any]) -> None:
        payload = json.dumps(event, default=str)
        for sub in list(self._channels.get(team_id, ())):
            try:
                sub.queue.put_nowait(payload)
            except asyncio.QueueFull:
                # Slow consumer: drop its backlog and ask it to refetch everything.
                while not sub.queue.empty():
                    sub.queue.get_nowait()
                sub.queue.put_nowait(json.dumps({"type": "resync"}))

    async def _publish_presence(self, team_id: str) -> None:
        await self.publish(team_id, {"type": "presence", "online_user_ids": self.online_user_ids(team_id)})
