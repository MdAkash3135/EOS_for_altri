"""Rocks (read-only): computed status and progress for the current quarter."""

from __future__ import annotations

from sqlalchemy import select

from app.db.models import Rock
from app.domain.rules import rock_progress, rock_status
from app.schemas import MilestoneOut, RockOut, RocksOut
from app.services.authz import Actor
from app.services.context import ServiceContext


class RockService:
    def __init__(self, ctx: ServiceContext) -> None:
        self.ctx = ctx

    async def list(self, actor: Actor, team_id: str) -> RocksOut:
        team = await self.ctx.policy.readable_team(actor, team_id)
        cal = await self.ctx.calendar(team.company_id)
        now = self.ctx.now()
        today = cal.local_date(now)
        quarter = cal.current_quarter(now)
        rocks = (
            await self.ctx.session.scalars(
                select(Rock).where(Rock.team_id == team_id, Rock.quarter == quarter).order_by(Rock.id)
            )
        ).all()
        out = []
        for r in rocks:
            ms = list(r.milestones)
            out.append(
                RockOut(
                    id=r.id, title=r.title, owner=await self.ctx.user_ref(r.owner_id), quarter=r.quarter,
                    status=rock_status(r.status, ms, today).value, seeded_status=r.status,
                    progress_percent=rock_progress(r.status, ms),
                    milestones=[
                        MilestoneOut(id=m.id, title=m.title, due_date=m.due_date, done=m.done, past_due=not m.done and m.due_date < today)
                        for m in ms
                    ],
                )
            )
        return RocksOut(quarter=quarter, rocks=out)
