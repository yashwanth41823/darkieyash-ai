import uuid
from datetime import datetime, timedelta, timezone

import jwt
from sqlalchemy import text

from backend.app.core.config import settings
from backend.app.database.base import Base
from backend.app.database.session import SessionLocal
from backend.app.database.tenant import set_tenant
from backend.app.main import app
from backend.app.models import User

API = "/api/v1"
PASSWORD = "example-password-123"
PUBLIC_PATHS = {
    f"{API}/health",
    f"{API}/auth/register",
    f"{API}/auth/login",
    f"{API}/auth/refresh",
    f"{API}/auth/logout",
}


def new_admin(client):
    unique = uuid.uuid4().hex
    email = f"admin-{unique}@example.com"
    user = client.post(
        f"{API}/auth/register",
        json={
            "organization_name": f"test-{unique}",
            "email": email,
            "password": PASSWORD,
        },
    ).json()
    token = client.post(
        f"{API}/auth/login", json={"email": email, "password": PASSWORD}
    ).json()["access_token"]
    return user, {"Authorization": f"Bearer {token}"}


def forged_status(client, user, key, algorithm="HS256", minutes=15):
    claims = {
        "sub": user["user_id"],
        "org": user["organization_id"],
        "exp": datetime.now(timezone.utc) + timedelta(minutes=minutes),
    }
    token = jwt.encode(claims, key, algorithm=algorithm)
    headers = {"Authorization": f"Bearer {token}"}
    return client.get(f"{API}/auth/me", headers=headers).status_code


def test_expired_token_is_rejected(client, db):
    user, _ = new_admin(client)
    key = settings.secret_key.get_secret_value()

    assert forged_status(client, user, key, minutes=-1) == 401


def test_token_signed_with_another_key_is_rejected(client, db):
    user, _ = new_admin(client)

    assert forged_status(client, user, "attacker-key-" * 4) == 401


def test_unsigned_token_is_rejected(client, db):
    user, _ = new_admin(client)

    assert forged_status(client, user, None, algorithm="none") == 401


def test_every_private_route_requires_login(client, db):
    checked = 0

    for path, methods in app.openapi()["paths"].items():
        if not path.startswith(API) or path in PUBLIC_PATHS:
            continue
        for method in methods:
            response = client.request(method.upper(), path, json={})
            assert response.status_code == 401, f"{method} {path}"
            checked += 1

    assert checked > 0


def test_role_change_takes_effect_immediately(client, db):
    user, headers = new_admin(client)
    set_tenant(db, uuid.UUID(user["organization_id"]))
    db.get(User, uuid.UUID(user["user_id"])).role_id = 4  # employee
    db.commit()

    response = client.get(f"{API}/audit-logs", headers=headers)

    assert response.status_code == 403


def test_sql_injection_attempt_cannot_log_in(client, db):
    new_admin(client)

    response = client.post(
        f"{API}/auth/login",
        json={"email": "x@example.com' OR '1'='1", "password": "' OR '1'='1"},
    )

    assert response.status_code in (401, 422)
    assert "access_token" not in response.text


def test_every_tenant_table_has_row_level_security():
    expected = set(Base.metadata.tables) - {"roles"}
    query = text(
        "SELECT relname FROM pg_class WHERE relrowsecurity "
        "AND relnamespace = 'public'::regnamespace"
    )

    with SessionLocal() as session:
        protected = set(session.scalars(query))

    assert expected <= protected, expected - protected