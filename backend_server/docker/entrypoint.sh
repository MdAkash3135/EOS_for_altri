#!/bin/sh
set -e
# Migrations and seed are both idempotent, so every start is safe.
uv run --no-sync alembic upgrade head
uv run --no-sync python -m app.cli seed
exec "$@"
