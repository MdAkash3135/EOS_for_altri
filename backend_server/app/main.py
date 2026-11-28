"""App factory (composition root). Tests build the app with their own clock
and database; production reads everything from the environment."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError

from app.api.routers import auth, meetings, teams, ws
from app.core.clock import Clock, build_clock
from app.core.config import Settings, get_settings
from app.db.session import make_engine, make_sessionmaker
from app.realtime.hub import InMemoryHub
from app.services.errors import DomainError

API_DESCRIPTION = """
REST API for the EOS weekly-meeting app.

* All endpoints except `/api/auth/*` need `Authorization: Bearer <token>`.
* Team-scoped resources live under `/api/teams/{team_id}/...`; access to the
  team is checked on every request (Admins: every team; others: their teams).
* Observers get `403` on every write.
* Times are ISO 8601 UTC. Weeks are identified by their Monday (`week_start`,
  company time zone). Due dates are company-time calendar dates.
* Real-time: `GET ws://.../api/teams/{team_id}/events?token=...` pushes
  `hello`, `meeting`, `invalidate`, `presence` and `ping` events.
* Errors: `{"error": code, "message": str, "details": {}}`.
"""


def create_app(settings: Settings | None = None, clock: Clock | None = None) -> FastAPI:
    settings = settings or get_settings()
    engine = make_engine(settings.database_url)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        yield
        await engine.dispose()

    app = FastAPI(title="EOS Meetings API", version="1.0.0", description=API_DESCRIPTION, lifespan=lifespan, docs_url="/api/docs", openapi_url="/api/openapi.json")
    app.state.settings = settings
    app.state.engine = engine
    app.state.sessionmaker = make_sessionmaker(engine)
    app.state.clock = clock or build_clock(settings.app_now, settings.clock_mode)
    app.state.hub = InMemoryHub()

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(DomainError)
    async def domain_error(_: Request, exc: DomainError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content={"error": exc.code, "message": exc.message, "details": exc.details})

    @app.exception_handler(IntegrityError)
    async def integrity_error(_: Request, exc: IntegrityError) -> JSONResponse:
        # Database constraints are the last line of defence.
        return JSONResponse(status_code=409, content={"error": "constraint_violation", "message": "Rejected by a database constraint", "details": {}})

    @app.exception_handler(RequestValidationError)
    async def validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        errors = [{"loc": list(e["loc"]), "msg": e["msg"]} for e in exc.errors()]
        return JSONResponse(status_code=422, content={"error": "invalid", "message": "Request validation failed", "details": {"errors": errors}})

    @app.get("/api/health", tags=["meta"])
    async def health() -> dict:
        return {"ok": True, "now": app.state.clock.now().isoformat()}

    for r in (auth.router, teams.router, meetings.router, ws.router):
        app.include_router(r, prefix="/api")
    return app


app = create_app()
