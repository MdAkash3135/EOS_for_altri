# Level 10: EOS weekly meetings

A team workspace for the weekly **Measure → Commit → Resolve** loop. It has a 13-week Scorecard, quarterly Rocks, To-Dos and Issues, plus a live Level 10 Meeting that several browsers share in real time.

| Folder | Stack |
|---|---|
| `backend_server/` | FastAPI · SQLAlchemy 2 (async) · Alembic · Postgres 17 · managed with **uv** |
| `client_frontend/` | Next.js 15 (App Router) · TypeScript · Tailwind v4 · shadcn/ui · TanStack Query |

The decision record is in [`docs/DECISIONS.md`](docs/DECISIONS.md).

## Run it

```bash
docker compose up --build        # or: make up
```

| | |
|---|---|
| Web app | http://localhost:3100. Pick a seeded user; there is no password. |
| API + OpenAPI docs | http://localhost:8100/api/docs |
| Postgres | `localhost:5544` (eos/eos) |

On every start the backend runs `alembic upgrade head` and then the seed loader. Both are idempotent: the seed uses `INSERT … ON CONFLICT DO NOTHING`, so rerunning never duplicates rows or overwrites edits. `make reset` restores the exact seed. "Now" comes from `APP_NOW`, which defaults to `2026-11-11T15:00:00Z`.

**Two users in one browser:** the session token is stored per tab (`sessionStorage`), so you can sign in as Blake in one tab and Casey in another. A second browser or a private window also works.

## Tests (one command, unattended)

```bash
make test   # docker compose up --wait → backend pytest in the container → Playwright on the host (needs Node 20+)
```

- **Rule tests** (`tests/test_rules.py`): every rule in 2.6 with boundary cases. Examples: exactly 90% meets the target, 89.66% (which rounds to 90) does not; Sunday 23:59 vs Monday 00:01 in Chicago, across the Nov 1 DST change; a milestone due today; 12.5 → 13 and 8.25 → 8.3.
- **API and security tests:**
  - A Team Member reading another team is refused (8 endpoints, plus guessed IDs).
  - Every Observer write is refused (403), and the refused write leaves the data unchanged.
  - Unauthenticated requests get 401.
  - DB constraints reject bad rows directly in SQL.
- **Concurrency tests:**
  - 20 simultaneous *Make it an Issue* requests from 4 users produce exactly one Issue.
  - 4 simultaneous *Start meeting* requests give one 201 and three 409s.
- **Meeting and realtime tests:**
  - Lifecycle, facilitator-only control, rating rules and the frozen summary.
  - A server-timer overrun shows as over time and does not advance the section.
  - The WebSocket refuses non-members, fans out state, and sends the current state on reconnect.
  - The rules report matches the committed file, and gives correct results at 3 other dates.
- **E2E** (`client_frontend/e2e/meeting-sync.spec.ts`): two independent browser contexts.
  - The facilitator starts the meeting and the teammate joins.
  - Each *advance* must reach the second browser within 1.5 s.
  - A reload recovers the current state.
  - Both users rate, then the meeting ends and both browsers land on the summary.

**Fixture and clock strategy.**
- Tests use a separate `eos_test` database. It is migrated once per session with Alembic, then TRUNCATEd and reseeded from `seed.json` before every test.
- The app is built through `create_app(settings, clock)` with a `FixedClock(APP_NOW)`, and tests move time explicitly (`clock.advance(minutes=5)`).
- HTTP goes through httpx's ASGI transport. Each request still gets its own DB transaction, so the concurrency tests race for real.
- Playwright runs against the real compose stack. It first ends any meeting a previous run left active, so it can be rerun.

**Failure artifact:** [`docs/artifacts/e2e-failure-trace.zip`](docs/artifacts/e2e-failure-trace.zip). Open it with `npx playwright show-trace <zip>`. It was produced with `E2E_DEMO_FAILURE=1 npx playwright test`, which expects the wrong section on purpose.

## Rules report

```bash
make rules-report                              # fresh seed in a scratch DB, APP_NOW
make rules-report NOW=2026-11-18T15:00:00Z     # any other date
docker compose exec backend uv run --no-sync python -m app.cli rules-report   # against the live DB
```

The output for the default `APP_NOW` is committed as [`rules_report.json`](rules_report.json). A test fails if the code and the file ever disagree.

## Assumptions

- **Running vs. frozen clock.** The app starts at `APP_NOW` and then advances with a monotonic timer (`CLOCK_MODE=running`), so meeting timers tick without reading the wall clock. Tests and the rules report use a frozen clock.
- **As-of semantics.** The rules report ignores rows created after "now", and treats To-Dos done (or Issues solved) after "now" as not done (not solved) yet. Rocks are only those of the current quarter (empty in 2027-Q1).
- **What a meeting contains.** A meeting's Issues solved and To-Dos created are those of its team whose timestamps fall between its start and end. Its scorecard week is the week before the week it started. This reproduces both seeded summaries.
- **To-Do owners.** Possible owners are the team's Admins and Team Members, plus company Admins (who can act in any team). Observers can join meetings but never rate.
- **Make it an Issue** is allowed only on off-track cells (pending and on-track cells return 422). A *closed* week with no score counts as off track.
- **Score edits.** Scores can be edited only for the 13 weeks shown. Last save wins by default. A client may send `expected_version` to opt into lost-update protection (409 on conflict), and Issue priority supports the same.

## Known limitations

- The real-time hub is in-process, which is fine for one API replica. For more replicas, swap `InMemoryHub` for Postgres `LISTEN/NOTIFY` or Redis; the `EventPublisher` interface is already in place.
- Sign-in is a user switcher with signed JWTs, no passwords (as the spec allows). The token is passed to the WebSocket in its query string.
- There is no UI for the audit trail. Every write is recorded in `audit_events`.
- E2E runs Playwright on the host (Node 20+). Backend tests run inside the backend container.

## AI tools used

Claude Code (Claude Opus 5.5) was used across the whole project: scaffolding, models and migrations, services, tests, React components and these docs. The rules report was checked by hand against the seed (DST edges, rounding, the past-due milestone), and the meeting flow was exercised manually in two browsers.

> TODO (author): describe your own role and review here before submitting.
