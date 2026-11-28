"""Level 10 Meeting: lifecycle state machine owned by the server.

State lives in Postgres (meetings row), so any backend process can serve any
client and a refresh/reconnect simply reads it back. The timer is derived from
`section_started_at` and the server clock; nothing on the client is trusted."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError

from app.db.models import Issue, Measurable, Meeting, MeetingAttendee, MeetingRating, Score, Team, Todo, User
from app.domain.calendar import CompanyCalendar
from app.domain.rules import measurable_status, meeting_rating
from app.schemas import (
    AgendaItemOut,
    MeetingListItemOut,
    MeetingStateOut,
    MeetingSummaryOut,
    RatingOut,
    SummaryIssueOut,
    SummaryMeasurableOut,
    SummaryTodoOut,
    TeamMemberOut,
    UserRef,
)
from app.services.authz import Actor, Role
from app.services.context import ServiceContext
from app.services.errors import Conflict, Forbidden, Invalid, NotFound
from app.services.ids import new_id
from app.services.scorecard import goal_of

AGENDA: list[AgendaItemOut] = [
    AgendaItemOut(key="scorecard", label="Scorecard", minutes=5),
    AgendaItemOut(key="ids", label="IDS", minutes=60),
    AgendaItemOut(key="conclude", label="Conclude", minutes=10),
]
_ORDER = [a.key for a in AGENDA]
_MINUTES = {a.key: a.minutes for a in AGENDA}


def _f(v) -> float | None:
    return None if v is None else float(v)


class MeetingSummaryBuilder:
    """Computes a meeting summary from data. Single responsibility: shared by
    the API, the end-of-meeting snapshot and the rules report."""

    def __init__(self, ctx: ServiceContext) -> None:
        self.ctx = ctx

    async def build(self, meeting: Meeting, cal: CompanyCalendar, ended_at: datetime | None = None) -> MeetingSummaryOut:
        s = self.ctx.session
        end = ended_at or meeting.ended_at
        assert end is not None
        week = cal.last_closed_week(meeting.started_at)
        meeting_week = cal.week_of(meeting.started_at)

        measurables = (
            await s.scalars(select(Measurable).where(Measurable.team_id == meeting.team_id).order_by(Measurable.sort_order, Measurable.id))
        ).all()
        scores = {
            sc.measurable_id: sc.value
            for sc in (
                await s.scalars(select(Score).where(Score.measurable_id.in_([m.id for m in measurables]), Score.week_start == week))
            ).all()
        }
        m_out = [
            SummaryMeasurableOut(
                id=m.id, name=m.name, value=_f(scores.get(m.id)),
                status=measurable_status(goal_of(m), scores.get(m.id), week, meeting_week).value,
            )
            for m in measurables
        ]
        issues = (
            await s.scalars(
                select(Issue)
                .where(Issue.team_id == meeting.team_id, Issue.solved_at >= meeting.started_at, Issue.solved_at <= end)
                .order_by(Issue.id)
            )
        ).all()
        todos = (
            await s.scalars(
                select(Todo)
                .where(Todo.team_id == meeting.team_id, Todo.created_at >= meeting.started_at, Todo.created_at <= end)
                .order_by(Todo.id)
            )
        ).all()
        attendee_ids = sorted(
            (await s.scalars(select(MeetingAttendee.user_id).where(MeetingAttendee.meeting_id == meeting.id))).all()
        )
        ratings = (await s.scalars(select(MeetingRating.rating).where(MeetingRating.meeting_id == meeting.id))).all()
        rating = meeting_rating(ratings)
        return MeetingSummaryOut(
            meeting_id=meeting.id, team_id=meeting.team_id, started_at=meeting.started_at, ended_at=end,
            scorecard_week=week, measurable_status={m.id: m.status for m in m_out}, measurables=m_out,
            issues_solved=sorted(i.id for i in issues),
            issues=[SummaryIssueOut(id=i.id, title=i.title, resolution_note=i.resolution_note) for i in issues],
            todos_created=sorted(t.id for t in todos),
            todos=[SummaryTodoOut(id=t.id, title=t.title, owner_id=t.owner_id, due_date=t.due_date) for t in todos],
            attendee_ids=attendee_ids, attendees=[await self.ctx.user_ref(u) for u in attendee_ids],
            rating=_f(rating), frozen=False,
        )

    async def for_ended(self, meeting: Meeting, cal: CompanyCalendar) -> MeetingSummaryOut:
        if meeting.summary_snapshot:
            return MeetingSummaryOut.model_validate({**meeting.summary_snapshot, "frozen": True})
        return await self.build(meeting, cal)


class MeetingService:
    def __init__(self, ctx: ServiceContext) -> None:
        self.ctx = ctx
        self.summaries = MeetingSummaryBuilder(ctx)

    # ----------------------------------------------------------------- reads
    async def _meeting(self, team_id: str, meeting_id: str, *, for_update: bool = False) -> Meeting:
        stmt = select(Meeting).where(Meeting.id == meeting_id, Meeting.team_id == team_id)
        if for_update:
            stmt = stmt.with_for_update()
        meeting = await self.ctx.session.scalar(stmt.execution_options(populate_existing=True))
        if meeting is None:
            raise NotFound("Meeting not found")
        return meeting

    async def state(self, meeting: Meeting) -> MeetingStateOut:
        s = self.ctx.session
        team_company = await s.scalar(select(Team.company_id).where(Team.id == meeting.team_id))
        cal = await self.ctx.calendar(team_company)
        now = self.ctx.now()
        attendees = (
            await s.execute(
                select(User.id, User.name, User.role)
                .join(MeetingAttendee, MeetingAttendee.user_id == User.id)
                .where(MeetingAttendee.meeting_id == meeting.id)
                .order_by(MeetingAttendee.joined_at, User.id)
            )
        ).all()
        ratings = (
            await s.scalars(select(MeetingRating).where(MeetingRating.meeting_id == meeting.id).order_by(MeetingRating.user_id))
        ).all()
        elapsed = over = None
        if meeting.ended_at is None and meeting.section_started_at is not None:
            elapsed = max(0.0, (now - meeting.section_started_at).total_seconds())
            over = elapsed > _MINUTES[meeting.current_section] * 60
        return MeetingStateOut(
            id=meeting.id, team_id=meeting.team_id, status="active" if meeting.ended_at is None else "ended",
            facilitator=await self.ctx.user_ref(meeting.facilitator_id), started_at=meeting.started_at, ended_at=meeting.ended_at,
            section=meeting.current_section, section_started_at=meeting.section_started_at, section_elapsed_seconds=elapsed,
            section_over_time=bool(over), server_now=now, agenda=AGENDA,
            attendees=[TeamMemberOut(id=a.id, name=a.name, role=a.role) for a in attendees],
            ratings=[RatingOut(user_id=r.user_id, rating=r.rating) for r in ratings],
            average_rating=_f(meeting_rating([r.rating for r in ratings])),
            scorecard_week=cal.last_closed_week(meeting.started_at), version=meeting.version,
        )

    async def get(self, actor: Actor, team_id: str, meeting_id: str) -> MeetingStateOut:
        await self.ctx.policy.readable_team(actor, team_id)
        return await self.state(await self._meeting(team_id, meeting_id))

    async def active(self, actor: Actor, team_id: str) -> MeetingStateOut | None:
        await self.ctx.policy.readable_team(actor, team_id)
        meeting = await self.ctx.session.scalar(
            select(Meeting).where(Meeting.team_id == team_id, Meeting.ended_at.is_(None)).execution_options(populate_existing=True)
        )
        return await self.state(meeting) if meeting else None

    async def list_ended(self, actor: Actor, team_id: str) -> list[MeetingListItemOut]:
        await self.ctx.policy.readable_team(actor, team_id)
        meetings = (
            await self.ctx.session.scalars(
                select(Meeting).where(Meeting.team_id == team_id, Meeting.ended_at.is_not(None)).order_by(Meeting.started_at.desc())
            )
        ).all()
        out = []
        for m in meetings:
            ratings = (await self.ctx.session.scalars(select(MeetingRating.rating).where(MeetingRating.meeting_id == m.id))).all()
            out.append(
                MeetingListItemOut(
                    id=m.id, started_at=m.started_at, ended_at=m.ended_at, facilitator=await self.ctx.user_ref(m.facilitator_id),
                    rating=_f(meeting_rating(ratings)),
                )
            )
        return out

    async def summary(self, actor: Actor, team_id: str, meeting_id: str) -> MeetingSummaryOut:
        team = await self.ctx.policy.readable_team(actor, team_id)
        meeting = await self._meeting(team_id, meeting_id)
        if meeting.ended_at is None:
            raise Conflict("Meeting has not ended yet")
        return await self.summaries.for_ended(meeting, await self.ctx.calendar(team.company_id))

    # ---------------------------------------------------------------- writes
    async def _broadcast(self, meeting: Meeting) -> MeetingStateOut:
        state = await self.state(meeting)
        await self.ctx.events.publish(meeting.team_id, {"type": "meeting", "meeting": state.model_dump(mode="json")})
        return state

    async def _add_attendee(self, meeting_id: str, user_id: str) -> None:
        await self.ctx.session.execute(
            insert(MeetingAttendee).values(meeting_id=meeting_id, user_id=user_id, joined_at=self.ctx.now()).on_conflict_do_nothing()
        )

    async def start(self, actor: Actor, team_id: str) -> MeetingStateOut:
        await self.ctx.policy.writable_team(actor, team_id)
        now = self.ctx.now()
        meeting = Meeting(
            id=new_id("mt"), team_id=team_id, facilitator_id=actor.id, started_at=now,
            current_section=_ORDER[0], section_started_at=now, version=1,
        )
        self.ctx.session.add(meeting)
        try:
            await self.ctx.session.flush()
        except IntegrityError:
            # uq_meetings_one_active_per_team: someone else started first.
            await self.ctx.session.rollback()
            existing = await self.ctx.session.scalar(select(Meeting.id).where(Meeting.team_id == team_id, Meeting.ended_at.is_(None)))
            raise Conflict("This team already has an active meeting", meeting_id=existing) from None
        await self._add_attendee(meeting.id, actor.id)
        self.ctx.audit(actor, team_id, "meeting.start", "meeting", meeting.id)
        await self.ctx.session.commit()
        return await self._broadcast(meeting)

    async def join(self, actor: Actor, team_id: str, meeting_id: str) -> MeetingStateOut:
        await self.ctx.policy.readable_team(actor, team_id)  # Observers may join
        meeting = await self._meeting(team_id, meeting_id)
        if meeting.ended_at is not None:
            return await self.state(meeting)
        await self._add_attendee(meeting.id, actor.id)
        await self.ctx.session.commit()
        return await self._broadcast(meeting)

    def _require_facilitator(self, actor: Actor, meeting: Meeting) -> None:
        if meeting.facilitator_id != actor.id:
            raise Forbidden("Only the facilitator can control the meeting")
        if meeting.ended_at is not None:
            raise Conflict("Meeting has ended")

    async def advance(self, actor: Actor, team_id: str, meeting_id: str, expected_section: str | None = None) -> MeetingStateOut:
        await self.ctx.policy.writable_team(actor, team_id)
        meeting = await self._meeting(team_id, meeting_id, for_update=True)  # serializes control actions
        self._require_facilitator(actor, meeting)
        if expected_section is not None and expected_section != meeting.current_section:
            raise Conflict("Meeting already moved on", section=meeting.current_section)
        idx = _ORDER.index(meeting.current_section)
        if idx == len(_ORDER) - 1:
            raise Invalid("Conclude is the last section; end the meeting instead")
        meeting.current_section = _ORDER[idx + 1]
        meeting.section_started_at = self.ctx.now()
        meeting.version += 1
        self.ctx.audit(actor, team_id, "meeting.advance", "meeting", meeting.id, {"section": meeting.current_section})
        await self.ctx.session.commit()
        return await self._broadcast(meeting)

    async def end(self, actor: Actor, team_id: str, meeting_id: str) -> MeetingStateOut:
        team = await self.ctx.policy.writable_team(actor, team_id)
        meeting = await self._meeting(team_id, meeting_id, for_update=True)
        self._require_facilitator(actor, meeting)
        now = self.ctx.now()
        cal = await self.ctx.calendar(team.company_id)
        snapshot = await self.summaries.build(meeting, cal, ended_at=now)
        meeting.ended_at = now
        meeting.current_section = None
        meeting.section_started_at = None
        meeting.summary_snapshot = snapshot.model_dump(mode="json", exclude={"frozen"})
        meeting.version += 1
        self.ctx.audit(actor, team_id, "meeting.end", "meeting", meeting.id)
        await self.ctx.session.commit()
        state = await self._broadcast(meeting)
        await self.ctx.notify(team_id, "meetings")
        return state

    async def rate(self, actor: Actor, team_id: str, meeting_id: str, rating: int) -> MeetingStateOut:
        await self.ctx.policy.writable_team(actor, team_id)  # Observers cannot rate
        meeting = await self._meeting(team_id, meeting_id, for_update=True)  # no rating after end
        if meeting.ended_at is not None:
            raise Conflict("Meeting has ended; ratings are final")
        if meeting.current_section != "conclude":
            raise Invalid("Ratings open in the Conclude section")
        is_attendee = await self.ctx.session.scalar(
            select(MeetingAttendee.user_id).where(MeetingAttendee.meeting_id == meeting.id, MeetingAttendee.user_id == actor.id)
        )
        if not is_attendee:
            raise Forbidden("Only attendees can rate the meeting")
        await self.ctx.session.execute(
            insert(MeetingRating)
            .values(meeting_id=meeting.id, user_id=actor.id, rating=rating, updated_at=self.ctx.now())
            .on_conflict_do_update(
                index_elements=[MeetingRating.meeting_id, MeetingRating.user_id],
                set_={"rating": rating, "updated_at": self.ctx.now()},
            )
        )
        await self.ctx.session.commit()
        return await self._broadcast(meeting)


__all__ = ["AGENDA", "MeetingService", "MeetingSummaryBuilder", "Role", "UserRef"]
