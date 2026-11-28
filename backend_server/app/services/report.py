"""Rules report (spec Part 3 #3): every computed value of 2.6 as JSON.

Computed from the data "as of" the clock, so it can be run at any APP_NOW:
records created after now are ignored and completions after now don't count."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import Clock
from app.db.models import Company, Issue, Measurable, Meeting, Rock, Score, Team, Todo
from app.domain.calendar import CompanyCalendar
from app.domain.rules import is_overdue, measurable_status, order_issues, rock_progress, rock_status, todo_completion
from app.realtime.hub import NullPublisher
from app.services.context import ServiceContext
from app.services.meetings import MeetingSummaryBuilder
from app.services.scorecard import goal_of


class RulesReportService:
    def __init__(self, session: AsyncSession, clock: Clock) -> None:
        self.session = session
        self.clock = clock
        self.ctx = ServiceContext(session, clock, NullPublisher())

    async def build(self) -> dict[str, Any]:
        now = self.clock.now()
        teams = (await self.session.scalars(select(Team).order_by(Team.id))).all()
        out: dict[str, Any] = {"now": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "teams": {}}
        for team in teams:
            company = await self.session.get(Company, team.company_id)
            cal = CompanyCalendar.for_zone(company.timezone)
            out["teams"][team.id] = await self._team(team, cal)
        return out

    async def _team(self, team: Team, cal: CompanyCalendar) -> dict[str, Any]:
        s = self.session
        now = self.clock.now()
        today = cal.local_date(now)
        weeks = cal.scorecard_weeks(now)
        current = cal.week_of(now)

        # Measurable status, 13 weeks
        measurables = (await s.scalars(select(Measurable).where(Measurable.team_id == team.id).order_by(Measurable.id))).all()
        scores = (await s.scalars(select(Score).where(Score.measurable_id.in_([m.id for m in measurables])))).all()
        by_key = {(x.measurable_id, x.week_start): x.value for x in scores}
        measurable_out = {
            m.id: {str(w): measurable_status(goal_of(m), by_key.get((m.id, w)), w, current).value for w in weeks}
            for m in measurables
        }

        # To-Dos
        todos = [
            t
            for t in (await s.scalars(select(Todo).where(Todo.team_id == team.id))).all()
            if t.created_at <= now
        ]
        completion = {}
        for w in weeks:
            c = todo_completion(todos, w, cal, now)
            completion[str(w)] = c.as_dict() if c else None
        overdue = sorted(t.id for t in todos if is_overdue(t, today, now))

        # Rocks (current quarter)
        rocks = (
            await s.scalars(select(Rock).where(Rock.team_id == team.id, Rock.quarter == cal.current_quarter(now)).order_by(Rock.id))
        ).all()
        rocks_out = {
            r.id: {"status": rock_status(r.status, r.milestones, today).value, "progress_percent": rock_progress(r.status, r.milestones)}
            for r in rocks
        }

        # Issue order (unsolved as of now)
        issues = [
            i
            for i in (await s.scalars(select(Issue).where(Issue.team_id == team.id))).all()
            if i.created_at <= now and (i.solved_at is None or i.solved_at > now)
        ]

        # Ended meetings
        meetings = (
            await s.scalars(select(Meeting).where(Meeting.team_id == team.id, Meeting.ended_at.is_not(None)).order_by(Meeting.id))
        ).all()
        builder = MeetingSummaryBuilder(self.ctx)
        meetings_out: dict[str, Any] = {}
        for mt in meetings:
            if mt.ended_at > now:
                continue
            summary = await builder.for_ended(mt, cal)
            meetings_out[mt.id] = {
                "scorecard_week": str(summary.scorecard_week),
                "measurable_status": dict(sorted(summary.measurable_status.items())),
                "issues_solved": summary.issues_solved,
                "todos_created": summary.todos_created,
                "attendee_ids": summary.attendee_ids,
                "rating": summary.rating,
            }

        return {
            "measurable_status": measurable_out,
            "todo_completion": completion,
            "overdue_todos": overdue,
            "rocks": rocks_out,
            "issue_order": [i.id for i in order_issues(issues)],
            "meetings": meetings_out,
        }


