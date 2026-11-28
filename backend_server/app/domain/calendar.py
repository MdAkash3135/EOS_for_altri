"""Company-time calendar math: weeks (Monday-based), quarters, local dates.

All stored timestamps are UTC. Weeks and due dates are interpreted in the
company time zone, so DST transitions are handled by zoneinfo.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

WEEKS_ON_SCORECARD = 13


@dataclass(frozen=True)
class CompanyCalendar:
    tz: ZoneInfo

    @classmethod
    def for_zone(cls, name: str) -> "CompanyCalendar":
        return cls(ZoneInfo(name))

    def local_date(self, instant: datetime) -> date:
        return instant.astimezone(self.tz).date()

    @staticmethod
    def week_start_of(day: date) -> date:
        return day - timedelta(days=day.weekday())

    def week_of(self, instant: datetime) -> date:
        return self.week_start_of(self.local_date(instant))

    @staticmethod
    def week_end(week_start: date) -> date:
        """Last calendar day (Sunday) of the week."""
        return week_start + timedelta(days=6)

    def last_closed_week(self, instant: datetime) -> date:
        return self.week_of(instant) - timedelta(days=7)

    def scorecard_weeks(self, instant: datetime, count: int = WEEKS_ON_SCORECARD) -> list[date]:
        """Oldest first, ending with the current week."""
        current = self.week_of(instant)
        return [current - timedelta(days=7 * i) for i in range(count - 1, -1, -1)]

    @staticmethod
    def quarter_of(day: date) -> str:
        return f"{day.year}-Q{(day.month - 1) // 3 + 1}"

    def current_quarter(self, instant: datetime) -> str:
        return self.quarter_of(self.local_date(instant))
