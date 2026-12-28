import uuid
from datetime import datetime, timedelta, timezone

import jwt

from backend.app.core.config import settings

ALGORITHM = "HS256"
ACCESS_TOKEN_SECONDS = 15 * 60


def create_access_token(user_id: uuid.UUID, organization_id: uuid.UUID) -> str:
    now = datetime.now(timezone.utc)
    claims = {
        "sub": str(user_id),
        "org": str(organization_id),
        "iat": now,
        "exp": now + timedelta(seconds=ACCESS_TOKEN_SECONDS),
    }
    return jwt.encode(
        claims, settings.secret_key.get_secret_value(), algorithm=ALGORITHM
    )


def decode_access_token(token: str) -> dict:
    """Raises jwt.InvalidTokenError if the token is forged, altered or expired."""
    return jwt.decode(
        token,
        settings.secret_key.get_secret_value(),
        algorithms=[ALGORITHM],
        options={"require": ["sub", "org", "exp"]},
    )