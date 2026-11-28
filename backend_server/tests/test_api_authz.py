"""Security: roles and team boundaries are enforced by the server."""

import pytest

# Blake (u2) is a Team Member of Leadership + Sales, not Operations.
OTHER_TEAM_READS = [
    "/teams/team_ops",
    "/teams/team_ops/scorecard",
    "/teams/team_ops/issues",
    "/teams/team_ops/issues?state=solved",
    "/teams/team_ops/todos",
    "/teams/team_ops/rocks",
    "/teams/team_ops/meetings",
    "/teams/team_ops/meetings/active",
]


@pytest.mark.parametrize("path", OTHER_TEAM_READS)
async def test_team_member_cannot_read_another_team(api, path):
    blake = await api.as_user("blake")
    r = await blake.get(path)
    assert r.status_code == 403, r.text
    assert r.json()["error"] == "forbidden"


async def test_team_member_cannot_reach_other_team_entity_by_guessed_id(api):
    blake = await api.as_user("blake")
    # i9 belongs to Operations; through Blake's own team it simply doesn't exist.
    assert (await blake.post("/teams/team_lead/issues/i9/solve", json={"note": "x"})).status_code == 404
    assert (await blake.patch("/teams/team_lead/todos/t41", json={"done": True})).status_code == 404
    # ...and via the real team it's forbidden.
    assert (await blake.post("/teams/team_ops/issues/i9/solve", json={"note": "x"})).status_code == 403


async def test_unknown_team_is_not_found(api):
    blake = await api.as_user("blake")
    assert (await blake.get("/teams/team_nope/scorecard")).status_code == 404


async def test_admin_reads_every_team(api):
    avery = await api.as_user("avery")
    me = (await avery.get("/me")).json()
    assert {t["id"] for t in me["teams"]} == {"team_lead", "team_sales", "team_ops"}
    assert (await avery.get("/teams/team_ops/scorecard")).status_code == 200


async def test_team_switcher_lists_only_own_teams(api):
    me = (await (await api.as_user("blake")).get("/me")).json()
    assert {t["id"] for t in me["teams"]} == {"team_lead", "team_sales"}


async def test_unauthenticated_is_rejected(api):
    anon = await api.anonymous()
    assert (await anon.get("/teams/team_lead/scorecard")).status_code == 401
    anon.headers["authorization"] = "Bearer not-a-token"
    assert (await anon.get("/me")).status_code == 401
    await anon.aclose()


OBSERVER_WRITES = [
    ("put", "/teams/team_lead/scorecard/m1/weeks/2026-11-09", {"value": 5}),
    ("delete", "/teams/team_lead/scorecard/m1/weeks/2026-11-02", None),
    ("post", "/teams/team_lead/scorecard/m1/weeks/2026-10-26/issue", None),
    ("post", "/teams/team_lead/issues", {"title": "Observer issue"}),
    ("patch", "/teams/team_lead/issues/i1", {"priority": 1}),
    ("post", "/teams/team_lead/issues/i1/solve", {"note": "done"}),
    ("post", "/teams/team_lead/issues/i1/todos", {"title": "x", "owner_id": "u2"}),
    ("patch", "/teams/team_lead/todos/t12", {"done": True}),
    ("post", "/teams/team_lead/meetings", None),
]


@pytest.mark.parametrize(("method", "path", "body"), OBSERVER_WRITES)
async def test_observer_writes_are_refused(api, method, path, body):
    ellis = await api.as_user("ellis")  # Observer on Leadership
    kwargs = {"json": body} if body is not None else {}
    r = await getattr(ellis, method)(path, **kwargs)
    assert r.status_code == 403, r.text


async def test_observer_write_changes_nothing(api):
    ellis = await api.as_user("ellis")
    await ellis.patch("/teams/team_lead/todos/t12", json={"done": True})
    todos = (await ellis.get("/teams/team_lead/todos")).json()["todos"]
    assert next(t for t in todos if t["id"] == "t12")["done_at"] is None


async def test_observer_can_read_own_team(api):
    ellis = await api.as_user("ellis")
    assert (await ellis.get("/teams/team_lead/scorecard")).status_code == 200
    assert (await ellis.get("/teams/team_sales/scorecard")).status_code == 403
