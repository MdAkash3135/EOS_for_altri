"""Signed bearer tokens for the seeded-user login."""

from datetime import UTC, datetime, timedelta

import jwt

ALGORITHM = "HS256"


def issue_token(user_id: str, secret: str, ttl_hours: int) -> str:
    # Token expiry is a security concern, so it uses real time, not APP_NOW.
    exp = datetime.now(UTC) + timedelta(hours=ttl_hours)
    return jwt.encode({"sub": user_id, "exp": exp}, secret, algorithm=ALGORITHM)


def read_token(token: str, secret: str) -> str | None:
    try:
        payload = jwt.decode(token, secret, algorithms=[ALGORITHM])
    except jwt.PyJWTError:
        return None
    sub = payload.get("sub")
    return sub if isinstance(sub, str) else None
