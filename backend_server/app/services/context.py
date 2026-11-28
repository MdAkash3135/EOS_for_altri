"""Per-request dependencies shared by services (dependency inversion: services
receive a clock, a publisher and a session; they never construct them)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import Clock
from app.db.models import AuditEvent, Company, User
from app.domain.calendar import CompanyCalendar
from app.realtime.hub import EventPublisher
from app.schemas import UserRef
from app.services.authz import Actor, TeamPolicy


@dataclass
class ServiceContext:
    session: AsyncSession
    clock: Clock
    events: EventPublisher
    _calendars: dict[str, CompanyCalendar] = field(default_factory=dict)
    _users: dict[str, User] = field(default_factory=dict)

    @property
    def policy(self) -> TeamPolicy:
        return TeamPolicy(self.session)

    def now(self) -> datetime:
        return self.clock.now()

    async def calendar(self, company_id: str) -> CompanyCalendar:
        if company_id not in self._calendars:
            company = await self.session.get(Company, company_id)
            self._calendars[company_id] = CompanyCalendar.for_zone(company.timezone if company else "UTC")
        return self._calendars[company_id]

    async def users(self) -> dict[str, User]:
        if not self._users:
            self._users = {u.id: u for u in (await self.session.scalars(select(User))).all()}
        return self._users

    async def user_ref(self, user_id: str) -> UserRef:
        user = (await self.users()).get(user_id)
        return UserRef(id=user_id, name=user.name if user else user_id)

    def audit(self, actor: Actor, team_id: str, action: str, entity: str, entity_id: str, data: dict[str, Any] | None = None) -> None:
        """Adds an audit row to the current transaction (committed with the change)."""
        self.session.add(
            AuditEvent(
                at=self.now(), actor_id=actor.id, team_id=team_id, action=action,
                entity=entity, entity_id=entity_id, data=data,
            )
        )

    async def notify(self, team_id: str, *resources: str) -> None:
        await self.events.publish(team_id, {"type": "invalidate", "resources": list(resources)})
