"""FastAPI dependency wiring: the composition root for per-request objects."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import read_token
from app.services.authz import Actor, load_actor
from app.services.context import ServiceContext
from app.services.errors import NotAuthenticated

bearer = HTTPBearer(auto_error=False)


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    async with request.app.state.sessionmaker() as session:
        yield session


SessionDep = Annotated[AsyncSession, Depends(get_session)]


async def get_ctx(request: Request, session: SessionDep) -> ServiceContext:
    return ServiceContext(session=session, clock=request.app.state.clock, events=request.app.state.hub)


CtxDep = Annotated[ServiceContext, Depends(get_ctx)]


async def get_actor(
    request: Request,
    session: SessionDep,
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> Actor:
    if creds is None:
        raise NotAuthenticated("Missing bearer token")
    user_id = read_token(creds.credentials, request.app.state.settings.jwt_secret)
    actor = await load_actor(session, user_id) if user_id else None
    if actor is None:
        raise NotAuthenticated("Invalid or expired token")
    return actor


ActorDep = Annotated[Actor, Depends(get_actor)]
