# Decision record

## 1. Data model and source links

- **Keep the seed IDs** (`u1`, `m1`, `t12`). New rows get a prefixed random ID (`i_3f9a…`, `t_…`, `mt_…`).
- **Weeks** are `DATE` values holding the Monday in company time, and `CHECK (ISODOW = 1)` enforces that. **Timestamps** are `timestamptz` in UTC. **Due dates** are plain `DATE`s. All the week math lives in `CompanyCalendar` (zoneinfo), so DST is handled in one place.
- **Scores** use the key `(measurable_id, week_start)`. Each score has a `version` for optional lost-update protection.
- **Issue → source** is two nullable columns, `source_measurable_id` and `source_week_start`.
  - A CHECK makes them both-or-neither.
  - A composite FK `(source_measurable_id, team_id) → measurables(id, team_id)` makes the source belong to the same team.
- **To-Do → Issue** is `source_issue_id`, with the same composite FK trick.
  - *Tradeoff:* plain columns instead of a polymorphic "source" table. That keeps it simple and keeps referential integrity. Supporting Rock or To-Do sources later means adding columns, not a generic join.
- **Computed values are never stored.** Measurable status, To-Do completion, Rock status and progress, and Issue order are all derived by the pure functions in `app/domain/rules.py`. The API, the meeting summary and the rules report all share those functions.
- **Database integrity** is enforced with constraints:
  - CHECK constraints on enums, ranges, the goal shape and solved ⇔ note.
  - A partial unique index for open Issues per source.
  - A partial unique index for one active meeting per team.
  - Ratings carry a FK to attendees, so only attendees can rate.

## 2. API design

- **REST, resource-oriented, team-scoped.** Everything a team owns lives under `/api/teams/{team_id}/…`.
  - Authorization happens once per request in `TeamPolicy`: Admins see every team in the company, everyone else sees only their own teams, and writes require a non-Observer role.
  - Entities are always looked up *within* the team, so a guessed ID from another team is a 404 (or a 403 at the team level).
  - Services hold the rules; routers stay thin; the policy and the clock are injected.
- **Commands are explicit sub-resources:** `POST …/issues/{id}/solve`, `…/meetings/{id}/advance`, and `POST …/scorecard/{m}/weeks/{w}/issue` for Make it an Issue. The last returns 201 when it creates an Issue and 200 when it returns the existing one.
- **Validation** happens with Pydantic at the edge (`extra="forbid"`, ranges, non-blank text). Errors share one shape: `{error, message, details}`.
- **Documentation:** FastAPI generates OpenAPI at `/api/docs`.

## 3. Real-time transport and meeting state

- **Postgres is the source of truth:** `meetings.current_section`, `section_started_at` and `version`.
  - Every control action is a REST call that locks the meeting row (`SELECT … FOR UPDATE`), checks that the caller is the facilitator, writes, and then broadcasts the new state.
  - `advance` accepts `from_section`, so a double click can't skip a section.
- **The WebSocket only pushes** (`/api/teams/{id}/events`). It sends `hello` (full state on connect), `meeting` (new state), `invalidate` (which TanStack Query caches to refetch), and `presence`.
  - Writes never go over the socket, so authorization and validation have exactly one code path.
- **The timer is owned by the server.** Clients receive `section_started_at` and `server_now`, compute their offset from the server, and tick locally, so every browser shows the same time. When a section runs past its limit, the client shows "+mm:ss over time", and the section changes only when the facilitator advances it.
- **Recovery is free.** A refresh, late join or reconnect (the facilitator's included) just reads the row again through `hello` or `GET /active`. The client reconnects with exponential backoff and ignores out-of-order frames by `version`.
- *Tradeoffs:* WebSockets instead of SSE, because one socket per team carries both presence and pushes. The hub is in-process, so scaling to several replicas means replacing `InMemoryHub` with `LISTEN/NOTIFY` or Redis behind the same `EventPublisher` interface.

## 4. Make it an Issue without duplicates

A **partial unique index** on `issues(source_measurable_id, source_week_start) WHERE solved_at IS NULL` backs the operation, which runs `INSERT … ON CONFLICT DO NOTHING RETURNING id`.

- When two requests race, Postgres lets exactly one insert win. The loser's insert returns nothing, and it then re-selects the winner's committed row (READ COMMITTED), so both callers get the same Issue.
- Once the Issue is solved it drops out of the index, so a new Issue can be raised for that week.
- No application locks or retries are needed. The test fires 20 concurrent requests from 4 users and asserts exactly one row.
- Starting a meeting uses the same approach: a partial unique index on `meetings(team_id) WHERE ended_at IS NULL`.

## 5. Keeping past summaries unchanged (implemented)

- When a meeting ends, the server computes its summary (week statuses, Issues solved, To-Dos created, attendees, rating) **in the same transaction** and stores it in `meetings.summary_snapshot` (JSONB).
- `GET …/summary` returns the snapshot with `frozen: true`, so editing a score or reopening a To-Do later doesn't rewrite history. There is a test for this.
- The two seeded meetings have no snapshot, so their summaries are computed live from the time-window rules.
- *Alternatives considered:*
  - Event sourcing or temporal tables: exact, but heavy.
  - Recomputing as-of the meeting's `ended_at`: impossible without score history.
- The append-only `audit_events` table (every write: actor, entity, data) lets a summary be reconstructed or audited later.

**Scaling to 1,000 companies** (bonus note):
- Every row is already company → team scoped, and the hot queries are indexed by team.
- The next steps are row-level security on `company_id`, a shared hub (Redis or `LISTEN/NOTIFY`), and stateless API replicas behind a load balancer.
- Meeting state is already in the DB, so any replica can serve any client.
