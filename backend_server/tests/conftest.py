"""Fixture and clock strategy

* One real Postgres database (`eos_test`), migrated once per session with
  Alembic, then TRUNCATEd and reseeded from seed.json before every test, so
  each test starts from the exact seed state.
* The app is built with a `FixedClock` at APP_NOW (2026-11-11T15:00:00Z);
  tests move time explicitly with `clock.set()` / `clock.advance()`.
* HTTP goes through httpx's ASGI transport: no network, but every request
  still gets its own DB session/transaction, so concurrency tests are real.
"""

from __future__ import annotations

import os
import subprocess
import sys
from collections.abc import AsyncIterator
from pathlib import Path

import httpx
import pytest

from app.core.clock import FixedClock, parse_utc
from app.core.config import Settings
from app.main import create_app
from app.seed import seed_database

ROOT = Path(__file__).resolve().parents[1]
SEED_NOW = "2026-11-11T15:00:00Z"
TEST_DB = os.environ.get("TEST_DATABASE_URL", "postgresql+psycopg://eos:eos@localhost:5544/eos_test")


@pytest.fixture(scope="session", autouse=True)
def migrated_db() -> None:
    env = {**os.environ, "DATABASE_URL": TEST_DB}
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=ROOT, env=env, check=True)


@pytest.fixture
def clock() -> FixedClock:
    return FixedClock(parse_utc(SEED_NOW))


@pytest.fixture
async def app(clock: FixedClock):
    application = create_app(Settings(database_url=TEST_DB, app_now=SEED_NOW, clock_mode="frozen", jwt_secret="test-secret-0123456789abcdef0123456789"), clock=clock)
    async with application.state.sessionmaker() as session:
        await seed_database(session, reset=True)
    yield application
    await application.state.engine.dispose()


@pytest.fixture
async def session(app):
    async with app.state.sessionmaker() as s:
        yield s


class Api:
    """Tiny helper: one authenticated client per seeded user."""

    def __init__(self, app) -> None:
        self.app = app
        self._clients: dict[str, httpx.AsyncClient] = {}

    async def as_user(self, email_prefix: str) -> httpx.AsyncClient:
        if email_prefix not in self._clients:
            client = httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app), base_url="http://test/api")
            r = await client.post("/auth/login", json={"email": f"{email_prefix}@acme.test"})
            assert r.status_code == 200, r.text
            client.headers["authorization"] = f"Bearer {r.json()['token']}"
            self._clients[email_prefix] = client
        return self._clients[email_prefix]

    async def anonymous(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app), base_url="http://test/api")

    async def close(self) -> None:
        for c in self._clients.values():
            await c.aclose()


@pytest.fixture
async def api(app) -> AsyncIterator[Api]:
    helper = Api(app)
    yield helper
    await helper.close()
