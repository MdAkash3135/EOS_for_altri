"""Pure business rules from spec section 2.6.

Nothing here touches the database or the clock: callers pass "now"/"today"
explicitly, which keeps every rule trivially unit-testable.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Protocol

from app.core.rounding import percent, round_half_up
from app.domain.calendar import CompanyCalendar

# --------------------------------------------------------------------------
# Measurable status
# --------------------------------------------------------------------------


class Status(StrEnum):
    ON_TRACK = "on_track"
    OFF_TRACK = "off_track"
    PENDING = "pending"
    COMPLETE = "complete"


class GoalType(StrEnum):
    AT_LEAST = "at_least"
    AT_MOST = "at_most"
    BETWEEN = "between"
    EXACTLY = "exactly"


@dataclass(frozen=True)
class Goal:
    type: GoalType
    value: Decimal | None = None
    min: Decimal | None = None
    max: Decimal | None = None


# Open/closed: a new goal type is one new entry here, no if/else chain to edit.
_GOAL_CHECKS: dict[GoalType, Callable[[Goal, Decimal], bool]] = {
    GoalType.AT_LEAST: lambda g, v: v >= g.value,  # type: ignore[operator]
    GoalType.AT_MOST: lambda g, v: v <= g.value,  # type: ignore[operator]
    GoalType.BETWEEN: lambda g, v: g.min <= v <= g.max,  # type: ignore[operator]
    GoalType.EXACTLY: lambda g, v: v == g.value,
}


def goal_met(goal: Goal, value: Decimal) -> bool:
    return _GOAL_CHECKS[goal.type](goal, Decimal(str(value)))


def measurable_status(
    goal: Goal, value: Decimal | None, week_start: date, current_week_start: date
) -> Status:
    """Boundaries are on track. Missing score: pending in the current week
    (or a future one), off track once the week is closed."""
    if value is None:
        return Status.PENDING if week_start >= current_week_start else Status.OFF_TRACK
    return Status.ON_TRACK if goal_met(goal, value) else Status.OFF_TRACK


# --------------------------------------------------------------------------
# To-Dos
# --------------------------------------------------------------------------


class TodoLike(Protocol):
    due_date: date
    done_at: datetime | None


TODO_TARGET = Decimal("0.9")


@dataclass(frozen=True)
class Completion:
    due: int
    done: int
    rate_percent: int
    meets_target: bool

    def as_dict(self) -> dict:
        return {
            "due": self.due,
            "done": self.done,
            "rate_percent": self.rate_percent,
            "meets_target": self.meets_target,
        }


def is_done_as_of(todo: TodoLike, now: datetime) -> bool:
    return todo.done_at is not None and todo.done_at <= now


def todo_completion(
    todos: Iterable[TodoLike], week_start: date, cal: CompanyCalendar, now: datetime
) -> Completion | None:
    """To-Dos due in the week, and how many were done by the end of that week
    (company time). Done after the due week counts as not done."""
    week_end = cal.week_end(week_start)
    due = [t for t in todos if week_start <= t.due_date <= week_end]
    if not due:
        return None
    done = sum(
        1 for t in due if is_done_as_of(t, now) and cal.local_date(t.done_at) <= week_end  # type: ignore[arg-type]
    )
    ratio = Decimal(done) / Decimal(len(due))
    return Completion(len(due), done, percent(done, len(due)), ratio >= TODO_TARGET)


def is_overdue(todo: TodoLike, today: date, now: datetime) -> bool:
    return not is_done_as_of(todo, now) and todo.due_date < today


# --------------------------------------------------------------------------
# Rocks
# --------------------------------------------------------------------------


class MilestoneLike(Protocol):
    due_date: date
    done: bool


def rock_status(seeded_status: str, milestones: Sequence[MilestoneLike], today: date) -> Status:
    if seeded_status == Status.COMPLETE:
        return Status.COMPLETE
    if seeded_status == Status.OFF_TRACK:
        return Status.OFF_TRACK
    if any(not m.done and m.due_date < today for m in milestones):
        return Status.OFF_TRACK
    return Status.ON_TRACK


def rock_progress(seeded_status: str, milestones: Sequence[MilestoneLike]) -> int:
    if not milestones:
        return 100 if seeded_status == Status.COMPLETE else 0
    return percent(sum(1 for m in milestones if m.done), len(milestones))


# --------------------------------------------------------------------------
# Issues
# --------------------------------------------------------------------------


class IssueLike(Protocol):
    id: str
    priority: int | None
    created_at: datetime


def issue_sort_key(issue: IssueLike) -> tuple:
    """Priority 5 first down to 1, no priority last; oldest first within."""
    has_priority = issue.priority is not None
    return (0 if has_priority else 1, -(issue.priority or 0), issue.created_at, issue.id)


def order_issues[T: IssueLike](issues: Iterable[T]) -> list[T]:
    return sorted(issues, key=issue_sort_key)


# --------------------------------------------------------------------------
# Meetings
# --------------------------------------------------------------------------


def meeting_rating(ratings: Iterable[int]) -> Decimal | None:
    values = list(ratings)
    if not values:
        return None
    return round_half_up(Decimal(sum(values)) / Decimal(len(values)), 1)
