"""Rules report: matches the committed answer and recomputes at other dates."""

import json
import os
from pathlib import Path

from app.core.clock import FixedClock, parse_utc
from app.services.report import RulesReportService

_HERE = Path(__file__).resolve()
# Repo root locally; /app/rules_report.json (bind mount) inside the container.
COMMITTED = Path(os.environ.get("RULES_REPORT_PATH", "")) if os.environ.get("RULES_REPORT_PATH") else next(
    (p for p in (_HERE.parents[2] / "rules_report.json", _HERE.parents[1] / "rules_report.json") if p.is_file()),
    _HERE.parents[2] / "rules_report.json",
)


async def report_at(session, now: str) -> dict:
    return await RulesReportService(session, FixedClock(parse_utc(now))).build()


async def test_report_matches_committed_file(session):
    report = await report_at(session, "2026-11-11T15:00:00Z")
    assert report == json.loads(COMMITTED.read_text())


async def test_report_shape(session):
    r = await report_at(session, "2026-11-11T15:00:00Z")
    lead = r["teams"]["team_lead"]
    assert set(r["teams"]) == {"team_lead", "team_sales", "team_ops"}
    assert all(len(weeks) == 13 for weeks in lead["measurable_status"].values())
    assert list(lead["todo_completion"]) [0] == "2026-08-17" and list(lead["todo_completion"])[-1] == "2026-11-09"
    assert lead["todo_completion"]["2026-11-02"] == {"due": 10, "done": 9, "rate_percent": 90, "meets_target": True}
    assert lead["rocks"]["r2"] == {"status": "off_track", "progress_percent": 13}
    assert lead["meetings"]["mt2"]["rating"] == 8.3


async def test_report_at_a_later_date(session):
    r = await report_at(session, "2026-11-18T15:00:00Z")  # one week later
    lead = r["teams"]["team_lead"]
    # The window slides: Aug 24 .. Nov 16; Nov 9 is now a closed week.
    assert list(lead["measurable_status"]["m1"])[0] == "2026-08-24"
    assert lead["measurable_status"]["m1"]["2026-11-09"] == "off_track"  # no score, closed
    assert lead["measurable_status"]["m5"]["2026-11-09"] == "on_track"
    assert lead["measurable_status"]["m1"]["2026-11-16"] == "pending"
    assert lead["overdue_todos"] == ["t12", "t30", "t31", "t32"]
    assert r["teams"]["team_sales"]["overdue_todos"] == ["t40"]
    assert lead["rocks"]["r1"]["status"] == "off_track"  # ms2 (Nov 11) now past due


async def test_report_next_quarter_has_no_current_rocks(session):
    r = await report_at(session, "2027-01-06T15:00:00Z")
    assert r["teams"]["team_lead"]["rocks"] == {}


async def test_report_before_a_meeting_ended_excludes_it(session):
    r = await report_at(session, "2026-11-04T15:30:00Z")  # mt2 still running
    assert set(r["teams"]["team_lead"]["meetings"]) == {"mt1"}
    assert "i6" in r["teams"]["team_lead"]["issue_order"]  # solved at 15:40, not yet
