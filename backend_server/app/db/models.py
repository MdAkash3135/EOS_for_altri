"""ORM models. Integrity rules live in the database as constraints, not only
in application code (spec 2.7)."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

TS = DateTime(timezone=True)


class Base(DeclarativeBase):
    pass


class Company(Base):
    __tablename__ = "companies"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    timezone: Mapped[str] = mapped_column(String(64))


class Team(Base):
    __tablename__ = "teams"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id"))
    name: Mapped[str] = mapped_column(String(200))


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('admin','team_member','observer')", name="ck_users_role"),
    )
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id"))
    name: Mapped[str] = mapped_column(String(200))
    email: Mapped[str] = mapped_column(String(320), unique=True)
    role: Mapped[str] = mapped_column(String(20))


class Membership(Base):
    __tablename__ = "memberships"
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    team_id: Mapped[str] = mapped_column(ForeignKey("teams.id", ondelete="CASCADE"), primary_key=True)


class Measurable(Base):
    __tablename__ = "measurables"
    __table_args__ = (
        CheckConstraint(
            "(goal_type IN ('at_least','at_most','exactly') AND goal_value IS NOT NULL "
            " AND goal_min IS NULL AND goal_max IS NULL) OR "
            "(goal_type = 'between' AND goal_value IS NULL AND goal_min IS NOT NULL "
            " AND goal_max IS NOT NULL AND goal_min <= goal_max)",
            name="ck_measurables_goal",
        ),
        UniqueConstraint("id", "team_id", name="uq_measurables_id_team"),
    )
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    team_id: Mapped[str] = mapped_column(ForeignKey("teams.id"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    unit: Mapped[str] = mapped_column(String(20))
    goal_type: Mapped[str] = mapped_column(String(20))
    goal_value: Mapped[Decimal | None] = mapped_column(Numeric(14, 4))
    goal_min: Mapped[Decimal | None] = mapped_column(Numeric(14, 4))
    goal_max: Mapped[Decimal | None] = mapped_column(Numeric(14, 4))
    sort_order: Mapped[int] = mapped_column(Integer, default=0)


class Score(Base):
    __tablename__ = "scores"
    __table_args__ = (
        # Weeks are identified by their Monday (ISO day-of-week 1).
        CheckConstraint("EXTRACT(ISODOW FROM week_start) = 1", name="ck_scores_monday"),
    )
    measurable_id: Mapped[str] = mapped_column(
        ForeignKey("measurables.id", ondelete="CASCADE"), primary_key=True
    )
    week_start: Mapped[date] = mapped_column(Date, primary_key=True)
    value: Mapped[Decimal] = mapped_column(Numeric(14, 4))
    version: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    updated_at: Mapped[datetime | None] = mapped_column(TS)
    updated_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"))


class Rock(Base):
    __tablename__ = "rocks"
    __table_args__ = (
        CheckConstraint("status IN ('on_track','off_track','complete')", name="ck_rocks_status"),
        CheckConstraint("quarter ~ '^[0-9]{4}-Q[1-4]$'", name="ck_rocks_quarter"),
    )
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    team_id: Mapped[str] = mapped_column(ForeignKey("teams.id"), index=True)
    title: Mapped[str] = mapped_column(String(300))
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    quarter: Mapped[str] = mapped_column(String(7))
    status: Mapped[str] = mapped_column(String(20))
    milestones: Mapped[list[Milestone]] = relationship(
        order_by="Milestone.due_date", lazy="selectin"
    )


class Milestone(Base):
    __tablename__ = "milestones"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    rock_id: Mapped[str] = mapped_column(ForeignKey("rocks.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(300))
    due_date: Mapped[date] = mapped_column(Date)
    done: Mapped[bool] = mapped_column(Boolean, default=False)


class Issue(Base):
    __tablename__ = "issues"
    __table_args__ = (
        CheckConstraint("length(btrim(title)) > 0", name="ck_issues_title"),
        CheckConstraint("priority IS NULL OR priority BETWEEN 1 AND 5", name="ck_issues_priority"),
        # Solved <=> has a resolution note.
        CheckConstraint(
            "(solved_at IS NULL AND resolution_note IS NULL) OR "
            "(solved_at IS NOT NULL AND resolution_note IS NOT NULL AND length(btrim(resolution_note)) > 0)",
            name="ck_issues_solved_note",
        ),
        CheckConstraint("solved_at IS NULL OR solved_at >= created_at", name="ck_issues_solved_after"),
        # A source is a (Measurable, week) pair: both or neither.
        CheckConstraint(
            "(source_measurable_id IS NULL) = (source_week_start IS NULL)", name="ck_issues_source_pair"
        ),
        CheckConstraint(
            "source_week_start IS NULL OR EXTRACT(ISODOW FROM source_week_start) = 1",
            name="ck_issues_source_monday",
        ),
        # No duplicate open Issue per Measurable+week. This index is what makes
        # "Make it an Issue" safe under concurrent clicks.
        Index(
            "uq_issues_open_source",
            "source_measurable_id",
            "source_week_start",
            unique=True,
            postgresql_where=text("solved_at IS NULL AND source_measurable_id IS NOT NULL"),
        ),
        Index("ix_issues_team_open", "team_id", "solved_at"),
        UniqueConstraint("id", "team_id", name="uq_issues_id_team"),
        # The source Measurable must belong to the Issue's team.
        ForeignKeyConstraint(
            ["source_measurable_id", "team_id"],
            ["measurables.id", "measurables.team_id"],
            name="fk_issues_source_measurable_team",
        ),
    )
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    team_id: Mapped[str] = mapped_column(ForeignKey("teams.id"))
    title: Mapped[str] = mapped_column(String(300))
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    priority: Mapped[int | None] = mapped_column(SmallInteger)
    created_at: Mapped[datetime] = mapped_column(TS)
    solved_at: Mapped[datetime | None] = mapped_column(TS)
    resolution_note: Mapped[str | None] = mapped_column(Text)
    source_measurable_id: Mapped[str | None] = mapped_column(String(64))
    source_week_start: Mapped[date | None] = mapped_column(Date)
    version: Mapped[int] = mapped_column(Integer, default=1, server_default="1")


class Todo(Base):
    __tablename__ = "todos"
    __table_args__ = (
        CheckConstraint("length(btrim(title)) > 0", name="ck_todos_title"),
        Index("ix_todos_team_due", "team_id", "due_date"),
        # The source Issue must belong to the To-Do's team.
        ForeignKeyConstraint(
            ["source_issue_id", "team_id"],
            ["issues.id", "issues.team_id"],
            name="fk_todos_source_issue_team",
        ),
    )
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    team_id: Mapped[str] = mapped_column(ForeignKey("teams.id"))
    title: Mapped[str] = mapped_column(String(300))
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    due_date: Mapped[date] = mapped_column(Date)
    done_at: Mapped[datetime | None] = mapped_column(TS)
    source_issue_id: Mapped[str | None] = mapped_column(String(64), index=True)
    created_at: Mapped[datetime] = mapped_column(TS)


class Meeting(Base):
    __tablename__ = "meetings"
    __table_args__ = (
        CheckConstraint(
            "current_section IS NULL OR current_section IN ('scorecard','ids','conclude')",
            name="ck_meetings_section",
        ),
        # Active meeting has a section and section start; ended one has neither.
        CheckConstraint(
            "(ended_at IS NULL AND current_section IS NOT NULL AND section_started_at IS NOT NULL) OR "
            "(ended_at IS NOT NULL AND ended_at >= started_at)",
            name="ck_meetings_lifecycle",
        ),
        # One active meeting per team, enforced by Postgres.
        Index(
            "uq_meetings_one_active_per_team",
            "team_id",
            unique=True,
            postgresql_where=text("ended_at IS NULL"),
        ),
    )
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    team_id: Mapped[str] = mapped_column(ForeignKey("teams.id"), index=True)
    facilitator_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    started_at: Mapped[datetime] = mapped_column(TS)
    ended_at: Mapped[datetime | None] = mapped_column(TS)
    current_section: Mapped[str | None] = mapped_column(String(20))
    section_started_at: Mapped[datetime | None] = mapped_column(TS)
    # Frozen at end of meeting so later edits don't rewrite history (2.8 #5).
    summary_snapshot: Mapped[dict | None] = mapped_column(JSONB)
    version: Mapped[int] = mapped_column(Integer, default=1, server_default="1")


class MeetingAttendee(Base):
    __tablename__ = "meeting_attendees"
    meeting_id: Mapped[str] = mapped_column(
        ForeignKey("meetings.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), primary_key=True)
    joined_at: Mapped[datetime | None] = mapped_column(TS)


class MeetingRating(Base):
    __tablename__ = "meeting_ratings"
    __table_args__ = (
        CheckConstraint("rating BETWEEN 1 AND 10", name="ck_meeting_ratings_range"),
        # Only attendees can rate.
        ForeignKeyConstraint(
            ["meeting_id", "user_id"],
            ["meeting_attendees.meeting_id", "meeting_attendees.user_id"],
            ondelete="CASCADE",
        ),
    )
    meeting_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    rating: Mapped[int] = mapped_column(SmallInteger)
    updated_at: Mapped[datetime | None] = mapped_column(TS)


class AuditEvent(Base):
    """Append-only audit trail of every write (bonus)."""

    __tablename__ = "audit_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    at: Mapped[datetime] = mapped_column(TS)
    actor_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    team_id: Mapped[str] = mapped_column(ForeignKey("teams.id"), index=True)
    action: Mapped[str] = mapped_column(String(64))
    entity: Mapped[str] = mapped_column(String(32))
    entity_id: Mapped[str] = mapped_column(String(128))
    data: Mapped[dict | None] = mapped_column(JSONB)
