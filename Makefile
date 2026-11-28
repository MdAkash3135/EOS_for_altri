# One-command entry points. Requires Docker; `test` also needs Node 20+ for Playwright.
COMPOSE = docker compose
TEST_DB = postgresql+psycopg://eos:eos@db:5432/eos_test

.PHONY: up down reset rules-report test test-backend test-e2e logs

up:            ## Start the whole stack (db + API + web) with seed data loaded
	$(COMPOSE) up -d --build --wait
	@echo "Web: http://localhost:3100   API docs: http://localhost:8100/api/docs"

down:
	$(COMPOSE) down

reset:         ## Restore the main database to the exact seed
	$(COMPOSE) exec -T backend uv run --no-sync python -m app.cli seed --reset

rules-report:  ## Print the rules report for a freshly seeded DB (scratch DB; your data is untouched)
	@$(COMPOSE) exec -T -e DATABASE_URL=$(TEST_DB) backend sh -c '\
	  uv run --no-sync alembic upgrade head >/dev/null 2>&1 && \
	  uv run --no-sync python -m app.cli seed --reset 2>/dev/null && \
	  uv run --no-sync python -m app.cli rules-report $(if $(NOW),--now $(NOW),)'

test: up test-backend test-e2e  ## Everything, unattended

test-backend:  ## Rule, API, authz, concurrency and WebSocket tests (fixed clock, eos_test DB)
	$(COMPOSE) exec -T backend uv run --no-sync pytest -q

test-e2e:      ## Two-browser Playwright test against the running stack
	cd client_frontend && npm ci --no-audit --no-fund && npx playwright install chromium && npx playwright test

logs:
	$(COMPOSE) logs -f backend frontend
