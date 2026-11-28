"""Unit tests for every rule in spec 2.6, each with boundary cases."""

from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from app.core.rounding import percent, round_half_up
from app.domain.calendar import CompanyCalendar
from app.domain.rules import (
    Goal,
    GoalType,
    Status,
    is_overdue,
    measurable_status,
    meeting_rating,
    order_issues,
    rock_progress,
    rock_status,
    todo_completion,
)

CAL = CompanyCalendar.for_zone("America/Chicago")
NOW = datetime(2026, 11, 11, 15, 0, tzinfo=UTC)
CURRENT = date(2026, 11, 9)
CLOSED = date(2026, 11, 2)


def utc(*a) -> datetime:
    return datetime(*a, tzinfo=UTC)


# ------------------------------------------------------------------- time
class TestCalendar:
    def test_week_starts_monday_company_time(self):
        assert CAL.week_of(NOW) == CURRENT
        assert CAL.last_closed_week(NOW) == CLOSED

    def test_sunday_night_chicago_is_still_previous_week(self):
        # 2026-11-09T05:59Z is Sun Nov 8 23:59 CST (UTC-6 after DST ended Nov 1)
        assert CAL.week_of(utc(2026, 11, 9, 5, 59)) == date(2026, 11, 2)
        assert CAL.week_of(utc(2026, 11, 9, 6, 1)) == date(2026, 11, 9)

    def test_dst_offset_before_fall_back(self):
        # In October Chicago is UTC-5: Mon 00:00 CDT is 05:00Z
        assert CAL.week_of(utc(2026, 10, 26, 4, 59)) == date(2026, 10, 19)
        assert CAL.week_of(utc(2026, 10, 26, 5, 0)) == date(2026, 10, 26)

    def test_scorecard_has_13_weeks_ending_current(self):
        weeks = CAL.scorecard_weeks(NOW)
        assert len(weeks) == 13 and weeks[0] == date(2026, 8, 17) and weeks[-1] == CURRENT

    def test_quarter(self):
        assert CAL.current_quarter(NOW) == "2026-Q4"
        assert CompanyCalendar.quarter_of(date(2027, 1, 1)) == "2027-Q1"
        # 2027-01-01T03:00Z is still Dec 31 in Chicago
        assert CAL.current_quarter(utc(2027, 1, 1, 3)) == "2026-Q4"


# -------------------------------------------------------------- rounding
@pytest.mark.parametrize(("value", "places", "expected"), [(12.5, 0, "13"), (8.25, 1, "8.3"), (8.24, 1, "8.2"), (0.5, 0, "1")])
def test_round_half_up(value, places, expected):
    assert str(round_half_up(value, places)) == expected


def test_percent_half_up():
    assert percent(1, 8) == 13  # 12.5%
    assert percent(2, 3) == 67


# ---------------------------------------------------- measurable status
D = Decimal


class TestMeasurableStatus:
    @pytest.mark.parametrize(
        ("goal", "value", "expected"),
        [
            (Goal(GoalType.AT_LEAST, D(10)), D(10), Status.ON_TRACK),  # boundary
            (Goal(GoalType.AT_LEAST, D(10)), D("9.99"), Status.OFF_TRACK),
            (Goal(GoalType.AT_MOST, D(3)), D("3.0"), Status.ON_TRACK),  # boundary
            (Goal(GoalType.AT_MOST, D(3)), D("3.01"), Status.OFF_TRACK),
            (Goal(GoalType.BETWEEN, min=D(2), max=D(4)), D(2), Status.ON_TRACK),  # lower
            (Goal(GoalType.BETWEEN, min=D(2), max=D(4)), D(4), Status.ON_TRACK),  # upper
            (Goal(GoalType.BETWEEN, min=D(2), max=D(4)), D("4.5"), Status.OFF_TRACK),
            (Goal(GoalType.BETWEEN, min=D(2), max=D(4)), D("1.8"), Status.OFF_TRACK),
            (Goal(GoalType.EXACTLY, D(1)), D(1), Status.ON_TRACK),
            (Goal(GoalType.EXACTLY, D(1)), D(2), Status.OFF_TRACK),
            (Goal(GoalType.EXACTLY, D(1)), D(0), Status.OFF_TRACK),
        ],
    )
    def test_goal_types(self, goal, value, expected):
        assert measurable_status(goal, value, CLOSED, CURRENT) == expected

    def test_closed_week_without_score_is_off_track(self):
        assert measurable_status(Goal(GoalType.AT_LEAST, D(500)), None, CLOSED, CURRENT) == Status.OFF_TRACK

    def test_current_week_without_score_is_pending(self):
        assert measurable_status(Goal(GoalType.AT_LEAST, D(500)), None, CURRENT, CURRENT) == Status.PENDING

    def test_current_week_with_score_is_judged(self):
        assert measurable_status(Goal(GoalType.AT_LEAST, D(500)), D(520), CURRENT, CURRENT) == Status.ON_TRACK


# ------------------------------------------------------------------ todos
@dataclass
class T:
    due_date: date
    done_at: datetime | None


class TestTodoCompletion:
    def test_exactly_90_percent_meets_target(self):
        todos = [T(date(2026, 11, 4), utc(2026, 11, 4, 12))] * 9 + [T(date(2026, 11, 4), None)]
        c = todo_completion(todos, CLOSED, CAL, NOW)
        assert (c.due, c.done, c.rate_percent, c.meets_target) == (10, 9, 90, True)

    def test_just_under_90_misses_even_if_rounding_would_say_90(self):
        # 17/19 = 89.47% -> rounds to 89; 26/29 = 89.66% -> rounds to 90 but misses
        todos = [T(date(2026, 11, 4), utc(2026, 11, 4, 12))] * 26 + [T(date(2026, 11, 4), None)] * 3
        c = todo_completion(todos, CLOSED, CAL, NOW)
        assert c.rate_percent == 90 and c.meets_target is False

    def test_done_by_sunday_2359_company_time_counts(self):
        c = todo_completion([T(date(2026, 11, 6), utc(2026, 11, 9, 5, 59))], CLOSED, CAL, NOW)
        assert c.done == 1

    def test_done_after_due_week_counts_as_not_done(self):
        c = todo_completion([T(date(2026, 11, 8), utc(2026, 11, 9, 6, 1))], CLOSED, CAL, NOW)
        assert (c.done, c.rate_percent, c.meets_target) == (0, 0, False)

    def test_done_early_counts(self):
        c = todo_completion([T(date(2026, 11, 6), utc(2026, 10, 20, 12))], CLOSED, CAL, NOW)
        assert c.done == 1

    def test_zero_due_means_no_rate(self):
        assert todo_completion([T(date(2026, 10, 1), None)], CLOSED, CAL, NOW) is None

    def test_done_after_now_is_not_done_yet(self):
        c = todo_completion([T(date(2026, 11, 4), utc(2026, 11, 4, 12))], CLOSED, CAL, utc(2026, 11, 4, 11))
        assert c.done == 0


class TestOverdue:
    TODAY = date(2026, 11, 11)

    def test_due_today_is_not_overdue(self):
        assert not is_overdue(T(self.TODAY, None), self.TODAY, NOW)

    def test_due_yesterday_is_overdue(self):
        assert is_overdue(T(date(2026, 11, 10), None), self.TODAY, NOW)

    def test_done_is_never_overdue(self):
        assert not is_overdue(T(date(2026, 11, 1), utc(2026, 11, 3)), self.TODAY, NOW)


# ------------------------------------------------------------------ rocks
@dataclass
class M:
    due_date: date
    done: bool


class TestRocks:
    TODAY = date(2026, 11, 11)

    def test_milestone_due_today_is_not_past_due(self):
        assert rock_status("on_track", [M(self.TODAY, False)], self.TODAY) == Status.ON_TRACK

    def test_unfinished_past_due_milestone_makes_off_track(self):
        assert rock_status("on_track", [M(date(2026, 11, 10), False)], self.TODAY) == Status.OFF_TRACK

    def test_done_past_milestone_is_fine(self):
        assert rock_status("on_track", [M(date(2026, 10, 1), True)], self.TODAY) == Status.ON_TRACK

    def test_no_milestones_uses_seeded_status(self):
        assert rock_status("on_track", [], self.TODAY) == Status.ON_TRACK
        assert rock_status("off_track", [], self.TODAY) == Status.OFF_TRACK

    def test_complete_wins_over_past_due(self):
        assert rock_status("complete", [M(date(2026, 1, 1), False)], self.TODAY) == Status.COMPLETE

    def test_progress(self):
        assert rock_progress("on_track", [M(self.TODAY, True)] + [M(self.TODAY, False)] * 7) == 13  # 12.5 -> 13
        assert rock_progress("on_track", [M(self.TODAY, True), M(self.TODAY, False), M(self.TODAY, False)]) == 33

    def test_progress_without_milestones(self):
        assert rock_progress("on_track", []) == 0
        assert rock_progress("complete", []) == 100


# ----------------------------------------------------------------- issues
@dataclass
class I:
    id: str
    priority: int | None
    created_at: datetime


def test_issue_order():
    issues = [
        I("none-old", None, utc(2026, 1, 1)),
        I("p3", 3, utc(2026, 10, 5)),
        I("p5-new", 5, utc(2026, 10, 20)),
        I("p5-old", 5, utc(2026, 10, 14)),
        I("p1", 1, utc(2026, 1, 1)),
    ]
    assert [i.id for i in order_issues(issues)] == ["p5-old", "p5-new", "p3", "p1", "none-old"]


# ---------------------------------------------------------------- meeting
class TestMeetingRating:
    def test_average_rounds_half_up(self):
        assert meeting_rating([8, 9, 8, 8]) == Decimal("8.3")

    def test_one_decimal(self):
        assert str(meeting_rating([8, 9, 7])) == "8.0"

    def test_no_ratings_no_score(self):
        assert meeting_rating([]) is None
