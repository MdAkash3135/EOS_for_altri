"""WebSocket channel per team. The socket only pushes; all writes go through
REST so authorization and validation have exactly one code path."""

from __future__ import annotations

import asyncio
import contextlib
import json

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, status

from app.core.security import read_token
from app.services.authz import load_actor
from app.services.context import ServiceContext
from app.services.errors import DomainError
from app.services.meetings import MeetingService

router = APIRouter(tags=["realtime"])

HEARTBEAT_SECONDS = 20


@router.websocket("/teams/{team_id}/events")
async def team_events(websocket: WebSocket, team_id: str, token: str = "") -> None:
    app = websocket.app
    user_id = read_token(token, app.state.settings.jwt_secret)
    hub = app.state.hub
    async with app.state.sessionmaker() as session:
        actor = await load_actor(session, user_id) if user_id else None
        if actor is None:
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="unauthenticated")
            return
        ctx = ServiceContext(session=session, clock=app.state.clock, events=hub)
        try:
            await ctx.policy.readable_team(actor, team_id)
            active = await MeetingService(ctx).active(actor, team_id)
        except DomainError as exc:
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason=exc.code)
            return

    await websocket.accept()
    sub = await hub.subscribe(team_id, actor.id)
    # Late join / reconnect: the first frame is the full current state.
    await websocket.send_text(
        json.dumps(
            {
                "type": "hello",
                "online_user_ids": hub.online_user_ids(team_id),
                "meeting": active.model_dump(mode="json") if active else None,
            }
        )
    )

    async def pump() -> None:
        while True:
            try:
                msg = await asyncio.wait_for(sub.queue.get(), timeout=HEARTBEAT_SECONDS)
            except TimeoutError:
                msg = json.dumps({"type": "ping"})
            await websocket.send_text(msg)

    async def drain() -> None:
        while True:
            await websocket.receive_text()  # client pings; content ignored

    tasks = [asyncio.create_task(pump()), asyncio.create_task(drain())]
    try:
        await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    except WebSocketDisconnect:
        pass
    finally:
        for t in tasks:
            t.cancel()
        for t in tasks:
            with contextlib.suppress(BaseException):
                await t
        await hub.unsubscribe(team_id, sub)
