"""Authorization policy (spec 2.4). Single place that answers "may this user
do X in this team?" Every service calls it; the UI hiding buttons is only UX."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Membership, Team, User
from app.services.errors import Forbidden, NotFound


class Role(StrEnum):
    ADMIN = "admin"
    TEAM_MEMBER = "team_member"
    OBSERVER = "observer"


@dataclass(frozen=True)
class Actor:
    id: str
    name: str
    role: Role
    company_id: str
    team_ids: frozenset[str]

    @property
    def is_admin(self) -> bool:
        return self.role == Role.ADMIN

    @property
    def can_write(self) -> bool:
        """Admins and Team Members change data; Observers never do."""
        return self.role in (Role.ADMIN, Role.TEAM_MEMBER)

    def can_read_team(self, team_id: str) -> bool:
        return self.is_admin or team_id in self.team_ids


async def load_actor(session: AsyncSession, user_id: str) -> Actor | None:
    user = await session.get(User, user_id)
    if user is None:
        return None
    team_ids = (await session.scalars(select(Membership.team_id).where(Membership.user_id == user_id))).all()
    return Actor(user.id, user.name, Role(user.role), user.company_id, frozenset(team_ids))


class TeamPolicy:
    """Resolves a team for an actor and enforces read/write access."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def readable_team(self, actor: Actor, team_id: str) -> Team:
        team = await self._session.get(Team, team_id)
        if team is None or team.company_id != actor.company_id:
            raise NotFound("Team not found")
        if not actor.can_read_team(team_id):
            raise Forbidden("You are not a member of this team")
        return team

    async def writable_team(self, actor: Actor, team_id: str) -> Team:
        team = await self.readable_team(actor, team_id)
        self.require_write(actor)
        return team

    @staticmethod
    def require_write(actor: Actor) -> None:
        if not actor.can_write:
            raise Forbidden("Observers have read-only access")

    async def eligible_owner_ids(self, team_id: str) -> set[str]:
        """Owners: the team's Admins and Team Members, plus company Admins."""
        rows = await self._session.execute(
            select(User.id)
            .outerjoin(Membership, (Membership.user_id == User.id) & (Membership.team_id == team_id))
            .where(
                (User.role == Role.ADMIN)
                | ((User.role == Role.TEAM_MEMBER) & (Membership.team_id.is_not(None)))
            )
        )
        return {r[0] for r in rows}
