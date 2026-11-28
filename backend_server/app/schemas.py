"""API contracts (request and response models). Validation of inputs at the
API edge happens here; the database constraints are the second line."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Role = Literal["admin", "team_member", "observer"]
Status = Literal["on_track", "off_track", "pending"]
RockStatus = Literal["on_track", "off_track", "complete"]
Section = Literal["scorecard", "ids", "conclude"]


class Model(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


# ---------------------------------------------------------------- users/teams
class UserRef(Model):
    id: str
    name: str


class UserOut(Model):
    id: str
    name: str
    email: str
    role: Role


class TeamOut(Model):
    id: str
    name: str


class MeOut(Model):
    user: UserOut
    teams: list[TeamOut]


class LoginIn(Strict):
    email: str = Field(min_length=3, max_length=320)


class LoginOut(Model):
    token: str
    user: UserOut


class CalendarOut(Model):
    now: datetime
    timezone: str
    today: date
    current_week: date
    last_closed_week: date
    current_quarter: str


class TeamMemberOut(Model):
    id: str
    name: str
    role: Role


class TeamDetailOut(Model):
    id: str
    name: str
    members: list[TeamMemberOut]
    eligible_owner_ids: list[str]
    calendar: CalendarOut
    can_write: bool


# ------------------------------------------------------------------ scorecard
class GoalOut(Model):
    type: Literal["at_least", "at_most", "between", "exactly"]
    value: float | None = None
    min: float | None = None
    max: float | None = None


class ScoreCellOut(Model):
    week_start: date
    value: float | None
    status: Status
    version: int | None
    open_issue_id: str | None


class MeasurableRowOut(Model):
    id: str
    name: str
    unit: str
    owner: UserRef
    goal: GoalOut
    cells: list[ScoreCellOut]


class ScorecardOut(Model):
    team_id: str
    weeks: list[date]
    current_week: date
    last_closed_week: date
    measurables: list[MeasurableRowOut]


class ScoreIn(Strict):
    value: float = Field(allow_inf_nan=False, ge=-1e9, le=1e9)
    # Optional lost-update protection: send the version you edited.
    expected_version: int | None = Field(default=None, ge=0)


# --------------------------------------------------------------------- issues
class IssueSourceOut(Model):
    measurable_id: str
    measurable_name: str
    week_start: date


class IssueOut(Model):
    id: str
    title: str
    owner: UserRef
    priority: int | None
    created_at: datetime
    solved_at: datetime | None
    resolution_note: str | None
    source: IssueSourceOut | None
    todo_ids: list[str]
    version: int


class MakeIssueOut(Model):
    issue: IssueOut
    created: bool


class IssueCreateIn(Strict):
    title: str = Field(min_length=1, max_length=300)
    priority: int | None = Field(default=None, ge=1, le=5)


class IssuePatchIn(Strict):
    priority: int | None = Field(ge=1, le=5)
    expected_version: int | None = Field(default=None, ge=0)


class IssueSolveIn(Strict):
    note: str = Field(min_length=1, max_length=2000)

    @field_validator("note")
    @classmethod
    def not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("note is required")
        return v


class TodoCreateIn(Strict):
    title: str = Field(min_length=1, max_length=300)
    owner_id: str = Field(min_length=1, max_length=64)


# ---------------------------------------------------------------------- todos
class TodoSourceOut(Model):
    issue_id: str
    issue_title: str


class TodoOut(Model):
    id: str
    title: str
    owner: UserRef
    due_date: date
    done_at: datetime | None
    created_at: datetime
    overdue: bool
    source: TodoSourceOut | None


class CompletionOut(Model):
    week_start: date
    due: int
    done: int
    rate_percent: int | None
    meets_target: bool | None


class TodoListOut(Model):
    todos: list[TodoOut]
    last_closed_week_completion: CompletionOut


class TodoPatchIn(Strict):
    done: bool


# ---------------------------------------------------------------------- rocks
class MilestoneOut(Model):
    id: str
    title: str
    due_date: date
    done: bool
    past_due: bool


class RockOut(Model):
    id: str
    title: str
    owner: UserRef
    quarter: str
    status: RockStatus
    seeded_status: RockStatus
    progress_percent: int
    milestones: list[MilestoneOut]


class RocksOut(Model):
    quarter: str
    rocks: list[RockOut]


# ------------------------------------------------------------------- meetings
class AgendaItemOut(Model):
    key: Section
    label: str
    minutes: int


class RatingOut(Model):
    user_id: str
    rating: int


class MeetingStateOut(Model):
    id: str
    team_id: str
    status: Literal["active", "ended"]
    facilitator: UserRef
    started_at: datetime
    ended_at: datetime | None
    section: Section | None
    section_started_at: datetime | None
    section_elapsed_seconds: float | None
    section_over_time: bool
    server_now: datetime
    agenda: list[AgendaItemOut]
    attendees: list[TeamMemberOut]
    ratings: list[RatingOut]
    average_rating: float | None
    scorecard_week: date
    version: int


class MeetingListItemOut(Model):
    id: str
    started_at: datetime
    ended_at: datetime | None
    facilitator: UserRef
    rating: float | None


class SummaryIssueOut(Model):
    id: str
    title: str
    resolution_note: str | None


class SummaryTodoOut(Model):
    id: str
    title: str
    owner_id: str
    due_date: date


class SummaryMeasurableOut(Model):
    id: str
    name: str
    value: float | None
    status: Status


class MeetingSummaryOut(Model):
    meeting_id: str
    team_id: str
    started_at: datetime
    ended_at: datetime
    scorecard_week: date
    measurable_status: dict[str, Status]
    measurables: list[SummaryMeasurableOut]
    issues_solved: list[str]
    issues: list[SummaryIssueOut]
    todos_created: list[str]
    todos: list[SummaryTodoOut]
    attendee_ids: list[str]
    attendees: list[UserRef]
    rating: float | None
    frozen: bool


class RatingIn(Strict):
    rating: int = Field(ge=1, le=10)


class ErrorOut(Model):
    error: str
    message: str
    details: dict = {}
