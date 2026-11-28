from fastapi import APIRouter, Request
from sqlalchemy import select

from app.api.deps import ActorDep, CtxDep, SessionDep
from app.core.security import issue_token
from app.db.models import Team, User
from app.schemas import LoginIn, LoginOut, MeOut, TeamOut, UserOut
from app.services.errors import NotAuthenticated

router = APIRouter(tags=["auth"])


@router.get("/auth/users", response_model=list[UserOut], summary="Seeded users for the sign-in switcher")
async def list_login_users(session: SessionDep) -> list[UserOut]:
    users = (await session.scalars(select(User).order_by(User.id))).all()
    return [UserOut.model_validate(u) for u in users]


@router.post("/auth/login", response_model=LoginOut, summary="Sign in as a seeded user (no password, per spec)")
async def login(body: LoginIn, request: Request, session: SessionDep) -> LoginOut:
    user = await session.scalar(select(User).where(User.email == body.email.lower()))
    if user is None:
        raise NotAuthenticated("Unknown user")
    s = request.app.state.settings
    return LoginOut(token=issue_token(user.id, s.jwt_secret, s.jwt_ttl_hours), user=UserOut.model_validate(user))


@router.get("/me", response_model=MeOut)
async def me(actor: ActorDep, ctx: CtxDep) -> MeOut:
    user = await ctx.session.get(User, actor.id)
    stmt = select(Team).where(Team.company_id == actor.company_id).order_by(Team.name)
    if not actor.is_admin:
        stmt = stmt.where(Team.id.in_(actor.team_ids))
    teams = (await ctx.session.scalars(stmt)).all()
    return MeOut(user=UserOut.model_validate(user), teams=[TeamOut.model_validate(t) for t in teams])
