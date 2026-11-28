"""Level 10 Meeting lifecycle, control rules, timer and summary."""

BASE = "/teams/team_lead/meetings"


async def start(api, who="blake"):
    client = await api.as_user(who)
    r = await client.post(BASE)
    assert r.status_code == 201, r.text
    return client, r.json()


async def test_start_join_advance_rate_end(api, clock):
    blake, m = await start(api)
    mid = m["id"]
    assert m["facilitator"]["id"] == "u2" and m["section"] == "scorecard" and m["scorecard_week"] == "2026-11-02"

    casey, ellis = await api.as_user("casey"), await api.as_user("ellis")
    assert (await casey.post(f"{BASE}/{mid}/join")).status_code == 200
    assert (await ellis.post(f"{BASE}/{mid}/join")).status_code == 200  # Observers may join

    # Only the facilitator controls.
    assert (await casey.post(f"{BASE}/{mid}/advance")).status_code == 403
    assert (await ellis.post(f"{BASE}/{mid}/advance")).status_code == 403

    # Ratings only open in Conclude.
    assert (await casey.put(f"{BASE}/{mid}/rating", json={"rating": 8})).status_code == 422

    clock.advance(minutes=3)
    r = await blake.post(f"{BASE}/{mid}/advance", json={"from_section": "scorecard"})
    assert r.json()["section"] == "ids"
    # A stale double-click doesn't skip a section.
    assert (await blake.post(f"{BASE}/{mid}/advance", json={"from_section": "scorecard"})).status_code == 409

    # Work happens during IDS.
    assert (await blake.post("/teams/team_lead/issues/i3/solve", json={"note": "Rota agreed"})).status_code == 200
    todo = (await blake.post("/teams/team_lead/issues/i3/todos", json={"title": "Publish rota", "owner_id": "u4"})).json()

    clock.advance(minutes=30)
    assert (await blake.post(f"{BASE}/{mid}/advance")).json()["section"] == "conclude"
    assert (await blake.post(f"{BASE}/{mid}/advance")).status_code == 422  # no section after Conclude

    assert (await ellis.put(f"{BASE}/{mid}/rating", json={"rating": 9})).status_code == 403  # Observers can't rate
    assert (await casey.put(f"{BASE}/{mid}/rating", json={"rating": 11})).status_code == 422
    assert (await casey.put(f"{BASE}/{mid}/rating", json={"rating": 6})).status_code == 200
    assert (await casey.put(f"{BASE}/{mid}/rating", json={"rating": 7})).status_code == 200  # can change
    r = await blake.put(f"{BASE}/{mid}/rating", json={"rating": 8})
    assert r.json()["average_rating"] == 7.5

    dana = await api.as_user("dana")  # not an attendee
    assert (await dana.put(f"{BASE}/{mid}/rating", json={"rating": 5})).status_code == 403

    assert (await casey.post(f"{BASE}/{mid}/end")).status_code == 403
    clock.advance(minutes=5)
    ended = (await blake.post(f"{BASE}/{mid}/end")).json()
    assert ended["status"] == "ended"
    assert (await casey.put(f"{BASE}/{mid}/rating", json={"rating": 9})).status_code == 409

    summary = (await casey.get(f"{BASE}/{mid}/summary")).json()
    assert summary["issues_solved"] == ["i3"]
    assert summary["todos_created"] == [todo["id"]]
    assert summary["attendee_ids"] == ["u2", "u3", "u5"]
    assert summary["rating"] == 7.5
    assert summary["scorecard_week"] == "2026-11-02"
    assert summary["measurable_status"] == {"m1": "off_track", "m2": "on_track", "m3": "off_track", "m4": "on_track", "m5": "off_track"}
    assert summary["frozen"] is True

    # Later edits don't rewrite history.
    await blake.put("/teams/team_lead/scorecard/m1/weeks/2026-11-02", json={"value": 15})
    again = (await casey.get(f"{BASE}/{mid}/summary")).json()
    assert again["measurable_status"]["m1"] == "off_track"


async def test_one_active_meeting_per_team(api):
    _, m = await start(api)
    casey = await api.as_user("casey")
    r = await casey.post(BASE)
    assert r.status_code == 409 and r.json()["details"]["meeting_id"] == m["id"]


async def test_concurrent_start_creates_one_meeting(api):
    import asyncio

    clients = [await api.as_user(u) for u in ("blake", "casey", "dana", "avery")]
    rs = await asyncio.gather(*[c.post(BASE) for c in clients])
    assert sorted(r.status_code for r in rs) == [201, 409, 409, 409]


async def test_server_owned_timer_marks_overrun_without_advancing(api, clock):
    blake, m = await start(api)
    clock.advance(minutes=4, seconds=59)
    s = (await blake.get(f"{BASE}/{m['id']}")).json()
    assert s["section"] == "scorecard" and s["section_over_time"] is False
    clock.advance(seconds=2)
    s = (await blake.get(f"{BASE}/{m['id']}")).json()
    assert s["section"] == "scorecard" and s["section_over_time"] is True
    assert s["section_elapsed_seconds"] == 301


async def test_refresh_gets_current_state(api, clock):
    blake, m = await start(api)
    await blake.post(f"{BASE}/{m['id']}/advance")
    ellis = await api.as_user("ellis")
    active = (await ellis.get(f"{BASE}/active")).json()
    assert active["id"] == m["id"] and active["section"] == "ids"


async def test_seeded_meeting_summaries(api):
    blake = await api.as_user("blake")
    s1 = (await blake.get(f"{BASE}/mt1/summary")).json()
    assert (s1["scorecard_week"], s1["issues_solved"], s1["todos_created"], s1["rating"]) == ("2026-10-19", ["i7"], ["t20"], 8.0)
    s2 = (await blake.get(f"{BASE}/mt2/summary")).json()
    assert (s2["scorecard_week"], s2["issues_solved"], s2["todos_created"], s2["rating"]) == ("2026-10-26", ["i6"], ["t30"], 8.3)
    assert s2["attendee_ids"] == ["u1", "u2", "u3", "u4", "u5"]
    assert (await (await api.as_user("finley")).get(f"{BASE}/mt1/summary")).status_code == 403
