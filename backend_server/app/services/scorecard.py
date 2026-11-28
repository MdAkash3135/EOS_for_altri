"""Scorecard: 13-week grid, inline score edits and "Make it an Issue"."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import and_, select, update
from sqlalchemy.dialects.postgresql import insert

from app.db.models import Issue, Measurable, Score
from app.domain.calendar import CompanyCalendar
from app.domain.rules import Goal, GoalType, Status, measurable_status
from app.schemas import GoalOut, MakeIssueOut, MeasurableRowOut, ScoreCellOut, ScorecardOut
from app.services.authz import Actor
from app.services.context import ServiceContext
from app.services.errors import Conflict, Invalid, NotFound
from app.services.ids import new_id
from app.services.issues import IssueService


def goal_of(m: Measurable) -> Goal:
    return Goal(GoalType(m.goal_type), m.goal_value, m.goal_min, m.goal_max)


def _num(v: Decimal | None) -> float | None:
    return None if v is None else float(v)


def issue_title(measurable_name: str, week_start: date) -> str:
    return f"{measurable_name}, week of {week_start.strftime('%b')} {week_start.day}"


class ScorecardService:
    def __init__(self, ctx: ServiceContext) -> None:
        self.ctx = ctx

    async def _measurables(self, team_id: str) -> list[Measurable]:
        stmt = select(Measurable).where(Measurable.team_id == team_id).order_by(Measurable.sort_order, Measurable.id)
        return list((await self.ctx.session.scalars(stmt)).all())

    async def _measurable(self, team_id: str, measurable_id: str) -> Measurable:
        m = await self.ctx.session.get(Measurable, measurable_id)
        if m is None or m.team_id != team_id:
            raise NotFound("Measurable not found")
        return m

    def _check_week(self, cal: CompanyCalendar, week_start: date) -> None:
        weeks = cal.scorecard_weeks(self.ctx.now())
        if week_start not in weeks:
            raise Invalid("week_start must be a Monday within the 13-week scorecard window", allowed=[str(w) for w in weeks])

    async def get(self, actor: Actor, team_id: str) -> ScorecardOut:
        team = await self.ctx.policy.readable_team(actor, team_id)
        cal = await self.ctx.calendar(team.company_id)
        now = self.ctx.now()
        weeks = cal.scorecard_weeks(now)
        current = cal.week_of(now)
        measurables = await self._measurables(team_id)
        ids = [m.id for m in measurables]
        scores = (
            await self.ctx.session.scalars(
                select(Score).where(Score.measurable_id.in_(ids), Score.week_start.between(weeks[0], weeks[-1]))
            )
        ).all()
        by_key = {(s.measurable_id, s.week_start): s for s in scores}
        open_issues = (
            await self.ctx.session.execute(
                select(Issue.id, Issue.source_measurable_id, Issue.source_week_start).where(
                    Issue.team_id == team_id, Issue.solved_at.is_(None), Issue.source_measurable_id.is_not(None)
                )
            )
        ).all()
        issue_by_key = {(r.source_measurable_id, r.source_week_start): r.id for r in open_issues}

        rows = []
        for m in measurables:
            goal = goal_of(m)
            cells = []
            for w in weeks:
                s = by_key.get((m.id, w))
                cells.append(
                    ScoreCellOut(
                        week_start=w,
                        value=_num(s.value) if s else None,
                        status=measurable_status(goal, s.value if s else None, w, current).value,
                        version=s.version if s else None,
                        open_issue_id=issue_by_key.get((m.id, w)),
                    )
                )
            rows.append(
                MeasurableRowOut(
                    id=m.id, name=m.name, unit=m.unit, owner=await self.ctx.user_ref(m.owner_id),
                    goal=GoalOut(type=m.goal_type, value=_num(m.goal_value), min=_num(m.goal_min), max=_num(m.goal_max)),
                    cells=cells,
                )
            )
        return ScorecardOut(
            team_id=team_id, weeks=weeks, current_week=current, last_closed_week=cal.last_closed_week(now), measurables=rows
        )

    async def set_score(
        self, actor: Actor, team_id: str, measurable_id: str, week_start: date, value: float, expected_version: int | None
    ) -> ScoreCellOut:
        team = await self.ctx.policy.writable_team(actor, team_id)
        m = await self._measurable(team_id, measurable_id)
        cal = await self.ctx.calendar(team.company_id)
        self._check_week(cal, week_start)
        dec = Decimal(str(value))
        now = self.ctx.now()
        s = self.ctx.session
        if expected_version is None:
            # Last save wins: atomic upsert, version bumps on every write.
            stmt = (
                insert(Score)
                .values(measurable_id=m.id, week_start=week_start, value=dec, version=1, updated_at=now, updated_by=actor.id)
                .on_conflict_do_update(
                    index_elements=[Score.measurable_id, Score.week_start],
                    set_={"value": dec, "version": Score.version + 1, "updated_at": now, "updated_by": actor.id},
                )
                .returning(Score.version)
            )
            version = (await s.execute(stmt)).scalar_one()
        elif expected_version == 0:
            # Client saw an empty cell: only insert if still empty.
            stmt = (
                insert(Score)
                .values(measurable_id=m.id, week_start=week_start, value=dec, version=1, updated_at=now, updated_by=actor.id)
                .on_conflict_do_nothing()
                .returning(Score.version)
            )
            version = (await s.execute(stmt)).scalar_one_or_none()
            if version is None:
                raise Conflict("Score was changed by someone else", resource="score")
        else:
            stmt = (
                update(Score)
                .where(and_(Score.measurable_id == m.id, Score.week_start == week_start, Score.version == expected_version))
                .values(value=dec, version=Score.version + 1, updated_at=now, updated_by=actor.id)
                .returning(Score.version)
            )
            version = (await s.execute(stmt)).scalar_one_or_none()
            if version is None:
                raise Conflict("Score was changed by someone else", resource="score")
        self.ctx.audit(actor, team_id, "score.set", "score", f"{m.id}:{week_start}", {"value": str(dec)})
        await s.commit()
        await self.ctx.notify(team_id, "scorecard")
        current = cal.week_of(now)
        return ScoreCellOut(
            week_start=week_start, value=float(dec), status=measurable_status(goal_of(m), dec, week_start, current).value,
            version=version, open_issue_id=None,
        )

    async def clear_score(self, actor: Actor, team_id: str, measurable_id: str, week_start: date) -> None:
        team = await self.ctx.policy.writable_team(actor, team_id)
        m = await self._measurable(team_id, measurable_id)
        self._check_week(await self.ctx.calendar(team.company_id), week_start)
        score = await self.ctx.session.get(Score, (m.id, week_start))
        if score is not None:
            await self.ctx.session.delete(score)
            self.ctx.audit(actor, team_id, "score.clear", "score", f"{m.id}:{week_start}")
            await self.ctx.session.commit()
            await self.ctx.notify(team_id, "scorecard")

    async def make_issue(self, actor: Actor, team_id: str, measurable_id: str, week_start: date) -> MakeIssueOut:
        """Creates the Issue for an off-track cell, or returns the open one.

        Duplicate-free under concurrency: INSERT ... ON CONFLICT DO NOTHING
        against the partial unique index uq_issues_open_source. Exactly one
        concurrent insert wins; losers read the winner's row."""
        team = await self.ctx.policy.writable_team(actor, team_id)
        m = await self._measurable(team_id, measurable_id)
        cal = await self.ctx.calendar(team.company_id)
        self._check_week(cal, week_start)
        s = self.ctx.session

        existing = await self._open_issue_id(m.id, week_start)
        if existing is None:
            score = await s.get(Score, (m.id, week_start))
            status = measurable_status(goal_of(m), score.value if score else None, week_start, cal.week_of(self.ctx.now()))
            if status != Status.OFF_TRACK:
                raise Invalid(f"Only off-track scores can become Issues (this one is {status.value})")
            new = new_id("i")
            stmt = (
                insert(Issue)
                .values(
                    id=new, team_id=team_id, title=issue_title(m.name, week_start), owner_id=actor.id, priority=None,
                    created_at=self.ctx.now(), source_measurable_id=m.id, source_week_start=week_start,
                )
                .on_conflict_do_nothing(
                    index_elements=[Issue.source_measurable_id, Issue.source_week_start],
                    index_where=and_(Issue.solved_at.is_(None), Issue.source_measurable_id.is_not(None)),
                )
                .returning(Issue.id)
            )
            created_id = (await s.execute(stmt)).scalar_one_or_none()
            if created_id is not None:
                self.ctx.audit(actor, team_id, "issue.create_from_score", "issue", created_id, {"measurable_id": m.id, "week_start": str(week_start)})
                await s.commit()
                await self.ctx.notify(team_id, "issues", "scorecard")
                return MakeIssueOut(issue=await IssueService(self.ctx).issue_out_by_id(created_id), created=True)
            # Lost the race: the winner's row is committed and visible now
            # (READ COMMITTED), so read it back instead of creating a duplicate.
            existing = await self._open_issue_id(m.id, week_start)
        if existing is None:  # pragma: no cover - solved between statements
            raise Conflict("Please retry")
        return MakeIssueOut(issue=await IssueService(self.ctx).issue_out_by_id(existing), created=False)

    async def _open_issue_id(self, measurable_id: str, week_start: date) -> str | None:
        return await self.ctx.session.scalar(
            select(Issue.id).where(
                Issue.source_measurable_id == measurable_id, Issue.source_week_start == week_start, Issue.solved_at.is_(None)
            )
        )
