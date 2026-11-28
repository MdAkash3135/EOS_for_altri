"""Real-time channel: authorization and fan-out of meeting state."""

import asyncio

import pytest
from starlette.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.core.clock import FixedClock, parse_utc
from app.core.config import Settings
from app.main import create_app
from app.seed import seed_database
from tests.conftest import SEED_NOW, TEST_DB


@pytest.fixture
def sync_client():
    app = create_app(
        Settings(database_url=TEST_DB, app_now=SEED_NOW, clock_mode="frozen", jwt_secret="test-secret-0123456789abcdef0123456789"),
        clock=FixedClock(parse_utc(SEED_NOW)),
    )

    async def _seed():
        async with app.state.sessionmaker() as s:
            await seed_database(s, reset=True)
        await app.state.engine.dispose()

    asyncio.run(_seed())
    with TestClient(app) as client:
        yield client


def login(client, who):
    return client.post("/api/auth/login", json={"email": f"{who}@acme.test"}).json()["token"]


def test_ws_rejects_non_members(sync_client):
    token = login(sync_client, "blake")
    with pytest.raises(WebSocketDisconnect):
        with sync_client.websocket_connect(f"/api/teams/team_ops/events?token={token}") as ws:
            ws.receive_json()
    with pytest.raises(WebSocketDisconnect):
        with sync_client.websocket_connect("/api/teams/team_lead/events?token=bad") as ws:
            ws.receive_json()


def test_ws_pushes_meeting_state_to_other_attendees(sync_client):
    blake, ellis = login(sync_client, "blake"), login(sync_client, "ellis")
    with sync_client.websocket_connect(f"/api/teams/team_lead/events?token={ellis}") as ws:
        hello = ws.receive_json()
        assert hello["type"] == "hello" and hello["meeting"] is None
        r = sync_client.post("/api/teams/team_lead/meetings", headers={"authorization": f"Bearer {blake}"})
        mid = r.json()["id"]

        def next_meeting_event():
            while True:
                msg = ws.receive_json()
                if msg["type"] == "meeting":
                    return msg["meeting"]

        assert next_meeting_event()["section"] == "scorecard"
        sync_client.post(f"/api/teams/team_lead/meetings/{mid}/advance", headers={"authorization": f"Bearer {blake}"})
        assert next_meeting_event()["section"] == "ids"

    # Reconnect: the hello frame carries the current state.
    with sync_client.websocket_connect(f"/api/teams/team_lead/events?token={ellis}") as ws:
        hello = ws.receive_json()
        assert hello["meeting"]["id"] == mid and hello["meeting"]["section"] == "ids"
