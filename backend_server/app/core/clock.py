"""Clock abstraction. Business code depends on `Clock`, never on datetime.now()."""

from __future__ import annotations

import time
from datetime import UTC, datetime, timedelta
from typing import Protocol


def parse_utc(value: str) -> datetime:
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


class Clock(Protocol):
    def now(self) -> datetime:  # always timezone-aware UTC
        ...


class FixedClock:
    """Always returns the same instant. Used by tests and the rules report."""

    def __init__(self, instant: datetime) -> None:
        self._instant = instant

    def now(self) -> datetime:
        return self._instant

    def set(self, instant: datetime) -> None:
        self._instant = instant

    def advance(self, **kwargs: float) -> None:
        self._instant += timedelta(**kwargs)


class RunningClock:
    """Starts at APP_NOW and advances with a monotonic timer (never wall-clock)."""

    def __init__(self, start: datetime) -> None:
        self._start = start
        self._mono0 = time.monotonic()

    def now(self) -> datetime:
        return self._start + timedelta(seconds=time.monotonic() - self._mono0)


def build_clock(app_now: str, mode: str) -> Clock:
    start = parse_utc(app_now)
    return FixedClock(start) if mode == "frozen" else RunningClock(start)
