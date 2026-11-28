"""Command line entry points.

    uv run python -m app.cli seed [--reset]
    uv run python -m app.cli rules-report [--now 2026-11-11T15:00:00Z]
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys

from app.core.clock import FixedClock, parse_utc
from app.core.config import get_settings
from app.db.session import make_engine, make_sessionmaker


async def _seed(reset: bool) -> None:
    from app.seed import seed_database

    engine = make_engine(get_settings().database_url)
    async with make_sessionmaker(engine)() as session:
        await seed_database(session, reset=reset)
    await engine.dispose()
    print(f"seed loaded (reset={reset})", file=sys.stderr)


async def _rules_report(now: str) -> None:
    from app.services.report import RulesReportService

    engine = make_engine(get_settings().database_url)
    async with make_sessionmaker(engine)() as session:
        report = await RulesReportService(session, FixedClock(parse_utc(now))).build()
    await engine.dispose()
    print(json.dumps(report, indent=2))


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="app.cli")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_seed = sub.add_parser("seed", help="Load seed.json (idempotent)")
    p_seed.add_argument("--reset", action="store_true", help="Truncate all data first")
    p_rep = sub.add_parser("rules-report", help="Print every computed rule value as JSON")
    p_rep.add_argument("--now", default=None, help="Override APP_NOW (ISO 8601 UTC)")
    args = parser.parse_args(argv)

    if args.cmd == "seed":
        asyncio.run(_seed(args.reset))
    elif args.cmd == "rules-report":
        asyncio.run(_rules_report(args.now or get_settings().app_now))


if __name__ == "__main__":
    main()
