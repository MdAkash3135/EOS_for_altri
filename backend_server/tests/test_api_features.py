"""Behaviour of the Team page and Meeting endpoints against the seed data."""

import asyncio

from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError

from app.db.models import Issue

MAKE = "/teams/team_lead/scorecard/{m}/weeks/{w}/issue"


# ------------------------------------------------------------ make it an issue
async def test_concurrent_make_it_an_issue_returns_one_issue(api, session):
    users = [await api.as_user(u) for u in ("blake", "casey", "dana", "avery")]
    # m3 week of Nov 2 is off track (4.5 > 4) and has no Issue yet.
    calls = [u.post(MAKE.format(m="m3", w="2026-11-02")) for u in users for _ in range(5)]
    responses = await asyncio.gather(*calls)
    assert all(r.status_code in (200, 201) for r in responses), [r.text for r in responses]
    ids = {r.json()["issue"]["id"] for r in responses}
    assert len(ids) == 1
    assert sum(r.json()["created"] for r in responses) == 1
    count = await session.scalar(
        select(func.count()).select_from(Issue).where(Issue.source_measurable_id == "m3", Issue.solved_at.is_(None))
    )
    assert count == 1


async def test_make_it_an_issue_returns_existing_unsolved(api):
    blake = await api.as_user("blake")
    r = await blake.post(MAKE.format(m="m1", w="2026-11-02"))
    assert r.status_code == 200 and r.json() == {"issue": r.json()["issue"], "created": False}
    assert r.json()["issue"]["id"] == "i5"


async def test_make_it_an_issue_creates_with_title_and_owner(api):
    casey = await api.as_user("casey")
    r = await casey.post(MAKE.format(m="m5", w="2026-10-19"))  # missing score in closed week -> off track
    assert r.status_code == 201
    issue = r.json()["issue"]
    assert issue["title"] == "Cash on hand, week of Oct 19"
    assert issue["owner"]["id"] == "u3"
    assert issue["source"] == {"measurable_id": "m5", "measurable_name": "Cash on hand", "week_start": "2026-10-19"}


async def test_after_solving_a_new_issue_can_be_made(api):
    blake = await api.as_user("blake")
    assert (await blake.post("/teams/team_lead/issues/i5/solve", json={"note": "Pipeline review"})).status_code == 200
    r = await blake.post(MAKE.format(m="m1", w="2026-11-02"))
    assert r.status_code == 201 and r.json()["issue"]["id"] != "i5"


async def test_make_it_an_issue_rejects_on_track_and_pending(api):
    blake = await api.as_user("blake")
    assert (await blake.post(MAKE.format(m="m1", w="2026-10-19"))).status_code == 422  # 12 >= 10
    assert (await blake.post(MAKE.format(m="m1", w="2026-11-09"))).status_code == 422  # pending
    assert (await blake.post(MAKE.format(m="m6", w="2026-11-02"))).status_code == 404  # other team's measurable


# --------------------------------------------------------------------- scores
async def test_edit_score_updates_status(api):
    blake = await api.as_user("blake")
    r = await blake.put("/teams/team_lead/scorecard/m1/weeks/2026-11-09", json={"value": 10})
    assert r.status_code == 200 and r.json()["status"] == "on_track"
    card = (await blake.get("/teams/team_lead/scorecard")).json()
    cell = next(m for m in card["measurables"] if m["id"] == "m1")["cells"][-1]
    assert cell["value"] == 10 and cell["status"] == "on_track"


async def test_score_validation(api):
    blake = await api.as_user("blake")
    assert (await blake.put("/teams/team_lead/scorecard/m1/weeks/2026-11-10", json={"value": 1})).status_code == 422  # not Monday
    assert (await blake.put("/teams/team_lead/scorecard/m1/weeks/2026-11-16", json={"value": 1})).status_code == 422  # future
    assert (await blake.put("/teams/team_lead/scorecard/m1/weeks/2026-11-09", json={"value": "abc"})).status_code == 422
    assert (await blake.put("/teams/team_lead/scorecard/m1/weeks/2026-11-09", json={"value": 1, "x": 1})).status_code == 422


async def test_score_lost_update_protection(api):
    blake, casey = await api.as_user("blake"), await api.as_user("casey")
    path = "/teams/team_lead/scorecard/m1/weeks/2026-11-02"
    assert (await blake.put(path, json={"value": 11, "expected_version": 1})).status_code == 200
    stale = await casey.put(path, json={"value": 7, "expected_version": 1})
    assert stale.status_code == 409


# --------------------------------------------------------------------- issues
async def test_issue_create_validation_and_order(api):
    blake = await api.as_user("blake")
    assert (await blake.post("/teams/team_lead/issues", json={"title": "   "})).status_code == 422
    assert (await blake.post("/teams/team_lead/issues", json={"title": "x", "priority": 6})).status_code == 422
    r = await blake.post("/teams/team_lead/issues", json={"title": "Newest P5", "priority": 5})
    assert r.status_code == 201 and r.json()["owner"]["id"] == "u2"
    order = [i["id"] for i in (await blake.get("/teams/team_lead/issues")).json()]
    assert order == ["i2", "i1", r.json()["id"], "i5", "i3", "i4"]


async def test_solve_requires_note_and_moves_to_solved(api):
    blake = await api.as_user("blake")
    assert (await blake.post("/teams/team_lead/issues/i3/solve", json={"note": "  "})).status_code == 422
    assert (await blake.post("/teams/team_lead/issues/i3/solve", json={"note": "Weekend rota"})).status_code == 200
    solved = (await blake.get("/teams/team_lead/issues?state=solved")).json()
    assert "i3" in [i["id"] for i in solved]
    assert (await blake.post("/teams/team_lead/issues/i3/solve", json={"note": "again"})).status_code == 409


async def test_add_todo_from_issue(api):
    blake = await api.as_user("blake")
    r = await blake.post("/teams/team_lead/issues/i1/todos", json={"title": "Call recruiter", "owner_id": "u3"})
    assert r.status_code == 201
    todo = r.json()
    assert todo["due_date"] == "2026-11-18" and todo["source"]["issue_id"] == "i1"
    # Observers and non-members can't own To-Dos.
    assert (await blake.post("/teams/team_lead/issues/i1/todos", json={"title": "x", "owner_id": "u5"})).status_code == 422
    assert (await blake.post("/teams/team_lead/issues/i1/todos", json={"title": "x", "owner_id": "u8"})).status_code == 422


async def test_todo_done_and_undo(api, clock):
    blake = await api.as_user("blake")
    r = await blake.patch("/teams/team_lead/todos/t31", json={"done": True})
    assert r.json()["done_at"].startswith("2026-11-11T15:00") and r.json()["overdue"] is False
    r = await blake.patch("/teams/team_lead/todos/t31", json={"done": False})
    assert r.json()["done_at"] is None and r.json()["overdue"] is True


async def test_todo_list_flags_overdue_and_completion(api):
    data = (await (await api.as_user("blake")).get("/teams/team_lead/todos")).json()
    assert sorted(t["id"] for t in data["todos"] if t["overdue"]) == ["t12", "t31"]
    assert data["last_closed_week_completion"] == {"week_start": "2026-11-02", "due": 10, "done": 9, "rate_percent": 90, "meets_target": True}


async def test_rocks(api):
    rocks = {r["id"]: r for r in (await (await api.as_user("blake")).get("/teams/team_lead/rocks")).json()["rocks"]}
    assert rocks["r2"]["status"] == "off_track" and rocks["r2"]["progress_percent"] == 13
    assert rocks["r1"]["status"] == "on_track" and rocks["r3"]["progress_percent"] == 100


# --------------------------------------------------------- database integrity
async def test_database_rejects_invalid_rows(session):
    for sql in [
        "UPDATE issues SET priority = 7 WHERE id = 'i1'",
        "UPDATE issues SET solved_at = now() WHERE id = 'i1'",  # solved without note
        "INSERT INTO scores (measurable_id, week_start, value) VALUES ('m1', '2026-11-10', 1)",  # not Monday
        "UPDATE users SET role = 'owner' WHERE id = 'u2'",
        "INSERT INTO issues (id, team_id, title, owner_id, created_at, source_measurable_id, source_week_start) "
        "VALUES ('dup', 'team_lead', 'dup', 'u2', now(), 'm1', '2026-11-02')",  # duplicate open source
        "INSERT INTO issues (id, team_id, title, owner_id, created_at, source_measurable_id, source_week_start) "
        "VALUES ('x', 'team_lead', 'x', 'u2', now(), 'm6', '2026-11-02')",  # measurable of another team
        "INSERT INTO meeting_ratings (meeting_id, user_id, rating) VALUES ('mt1', 'u4', 11)",
    ]:
        try:
            await session.execute(text(sql))
            await session.commit()
            raise AssertionError(f"accepted: {sql}")
        except IntegrityError:
            await session.rollback()
