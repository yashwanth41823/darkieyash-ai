import hashlib
import secrets
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from backend.app.database.tenant import set_tenant
from backend.app.models import RefreshToken

REFRESH_TOKEN_DAYS = 7


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def issue_refresh_token(
    db: Session,
    user_id: uuid.UUID,
    organization_id: uuid.UUID,
    family_id: uuid.UUID | None = None,
) -> str:
    """Adds a new token to the session. The caller commits."""
    token = f"{organization_id}.{secrets.token_urlsafe(48)}"
    set_tenant(db, organization_id)
    db.add(
        RefreshToken(
            organization_id=organization_id,
            user_id=user_id,
            family_id=family_id or uuid.uuid4(),
            token_hash=_hash(token),
            expires_at=datetime.now(timezone.utc)
            + timedelta(days=REFRESH_TOKEN_DAYS),
        )
    )
    return token


def find_refresh_token(db: Session, token: str) -> RefreshToken | None:
    """Sets the tenant from the token, then looks up its hash."""
    try:
        organization_id = uuid.UUID(token.split(".", 1)[0])
    except ValueError:
        return None

    set_tenant(db, organization_id)
    query = select(RefreshToken).where(RefreshToken.token_hash == _hash(token))
    # The row lock stops two requests from using one token at the same time.
    return db.scalars(query.with_for_update()).one_or_none()


def revoke_family(db: Session, family_id: uuid.UUID) -> None:
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=datetime.now(timezone.utc))
    )