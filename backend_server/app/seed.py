"""Seed loader. Idempotent: rerunning inserts only missing rows
(ON CONFLICT DO NOTHING) so it never duplicates or clobbers data.
`reset=True` truncates everything first and restores the exact seed."""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

from sqlalchemy import text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import parse_utc
from app.db import models as m

SEED_PATH = Path(__file__).with_name("seed.json")

_TABLES_IN_DELETE_ORDER = [
    "audit_events",
    "meeting_ratings",
    "meeting_attendees",
    "meetings",
    "todos",
    "issues",
    "milestones",
    "rocks",
    "scores",
    "measurables",
    "memberships",
    "users",
    "teams",
    "companies",
]


def load_seed(path: Path = SEED_PATH) -> dict[str, Any]:
    return json.loads(path.read_text())


def _ts(v: str | None):
    return parse_utc(v) if v else None


def _d(v: str | None):
    return date.fromisoformat(v) if v else None


def _dec(v: Any) -> Decimal | None:
    return None if v is None else Decimal(str(v))


def build_rows(seed: dict[str, Any]) -> list[tuple[type[m.Base], list[dict[str, Any]]]]:
    co = seed["company"]
    rows: list[tuple[type[m.Base], list[dict[str, Any]]]] = [
        (m.Company, [{"id": co["id"], "name": co["name"], "timezone": co["timezone"]}]),
        (m.Team, [{"id": t["id"], "name": t["name"], "company_id": co["id"]} for t in seed["teams"]]),
        (
            m.User,
            [
                {"id": u["id"], "name": u["name"], "email": u["email"], "role": u["role"], "company_id": co["id"]}
                for u in seed["users"]
            ],
        ),
        (m.Membership, seed["memberships"]),
        (
            m.Measurable,
            [
                {
                    "id": x["id"],
                    "team_id": x["team_id"],
                    "name": x["name"],
                    "owner_id": x["owner_id"],
                    "unit": x["unit"],
                    "goal_type": x["goal"]["type"],
                    "goal_value": _dec(x["goal"].get("value")),
                    "goal_min": _dec(x["goal"].get("min")),
                    "goal_max": _dec(x["goal"].get("max")),
                    "sort_order": i,
                }
                for i, x in enumerate(seed["measurables"])
            ],
        ),
        (
            m.Score,
            [
                {"measurable_id": s["measurable_id"], "week_start": _d(s["week_start"]), "value": _dec(s["value"])}
                for s in seed["scores"]
            ],
        ),
        (
            m.Rock,
            [{k: r[k] for k in ("id", "team_id", "title", "owner_id", "quarter", "status")} for r in seed["rocks"]],
        ),
        (
            m.Milestone,
            [
                {"id": x["id"], "rock_id": x["rock_id"], "title": x["title"], "due_date": _d(x["due_date"]), "done": x["done"]}
                for x in seed["milestones"]
            ],
        ),
        (
            m.Issue,
            [
                {
                    "id": i["id"],
                    "team_id": i["team_id"],
                    "title": i["title"],
                    "owner_id": i["owner_id"],
                    "priority": i["priority"],
                    "created_at": _ts(i["created_at"]),
                    "solved_at": _ts(i["solved_at"]),
                    "resolution_note": i["resolution_note"],
                    "source_measurable_id": (i["source"] or {}).get("measurable_id"),
                    "source_week_start": _d((i["source"] or {}).get("week_start")),
                }
                for i in seed["issues"]
            ],
        ),
        (
            m.Todo,
            [
                {
                    "id": t["id"],
                    "team_id": t["team_id"],
                    "title": t["title"],
                    "owner_id": t["owner_id"],
                    "due_date": _d(t["due_date"]),
                    "done_at": _ts(t["done_at"]),
                    "source_issue_id": t["source_issue_id"],
                    "created_at": _ts(t["created_at"]),
                }
                for t in seed["todos"]
            ],
        ),
        (
            m.Meeting,
            [
                {
                    "id": x["id"],
                    "team_id": x["team_id"],
                    "facilitator_id": x["facilitator_id"],
                    "started_at": _ts(x["started_at"]),
                    "ended_at": _ts(x["ended_at"]),
                    "current_section": None,
                    "section_started_at": None,
                }
                for x in seed["meetings"]
            ],
        ),
        (
            m.MeetingAttendee,
            [{"meeting_id": x["id"], "user_id": u, "joined_at": _ts(x["started_at"])} for x in seed["meetings"] for u in x["attendee_ids"]],
        ),
        (
            m.MeetingRating,
            [
                {"meeting_id": x["id"], "user_id": r["user_id"], "rating": r["rating"], "updated_at": _ts(x["ended_at"])}
                for x in seed["meetings"]
                for r in x["ratings"]
            ],
        ),
    ]
    return rows


async def reset_database(session: AsyncSession) -> None:
    await session.execute(text(f"TRUNCATE {', '.join(_TABLES_IN_DELETE_ORDER)} RESTART IDENTITY CASCADE"))


async def seed_database(session: AsyncSession, *, reset: bool = False, seed: dict[str, Any] | None = None) -> None:
    seed = seed or load_seed()
    if reset:
        await reset_database(session)
    for model, rows in build_rows(seed):
        if rows:
            await session.execute(insert(model).values(rows).on_conflict_do_nothing())
    await session.commit()
