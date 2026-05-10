from __future__ import annotations

import os
import uuid
from datetime import datetime, timedelta, timezone

import jwt
import structlog

logger = structlog.get_logger()

_SECRET = os.environ.get("JWT_SECRET", "")
_ALGORITHM = os.environ.get("JWT_ALGORITHM", "HS256")
_EXPIRY_MINUTES = int(os.environ.get("JWT_EXPIRY_MINUTES", "60"))


def issue_token(user_id: uuid.UUID, username: str, groups: list[str], is_admin: bool = False) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "username": username,
        "groups": groups,
        "is_admin": is_admin,
        "iat": now,
        "exp": now + timedelta(minutes=_EXPIRY_MINUTES),
        "jti": str(uuid.uuid4()),
    }
    return jwt.encode(payload, _SECRET, algorithm=_ALGORITHM)


def verify_token(token: str) -> dict:
    return jwt.decode(token, _SECRET, algorithms=[_ALGORITHM])


def decode_unverified(token: str) -> dict:
    return jwt.decode(token, options={"verify_signature": False})
