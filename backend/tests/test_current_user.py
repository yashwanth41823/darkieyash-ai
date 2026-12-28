import uuid

import pytest
from sqlalchemy.orm import Session

from backend.app.database.session import engine, get_db
from backend.app.database.tenant import set_tenant
from backend.app.main import app
from backend.app.models import User
from backend.app.security.tokens import create_access_token

PASSWORD = "example-password-123"
ME_URL = "/api/v1/auth/me"


@pytest.fixture
def db():
    """Everything the test saves is rolled back afterwards."""
    with engine.connect() as connection:
        transaction = connection.begin()
        with Session(connection, join_transaction_mode="create_savepoint") as session:
            app.dependency_overrides[get_db] = lambda: session
            yield session
            app.dependency_overrides.clear()
        transaction.rollback()


def register_and_login(client):
    unique = uuid.uuid4().hex
    email = f"admin-{unique}@example.com"
    user = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": f"test-{unique}",
            "email": email,
            "password": PASSWORD,
        },
    ).json()
    token = client.post(
        "/api/v1/auth/login", json={"email": email, "password": PASSWORD}
    ).json()["access_token"]
    return user, {"Authorization": f"Bearer {token}"}


def test_valid_token_returns_own_profile(client, db):
    user, headers = register_and_login(client)

    response = client.get(ME_URL, headers=headers)

    assert response.status_code == 200
    assert response.json() == user


def test_missing_or_fake_token_is_rejected(client, db):
    fake = {"Authorization": "Bearer not-a-real-token"}

    assert client.get(ME_URL).status_code == 401
    assert client.get(ME_URL, headers=fake).status_code == 401


def test_token_cannot_point_at_another_organization(client, db):
    first, _ = register_and_login(client)
    second, _ = register_and_login(client)
    token = create_access_token(
        uuid.UUID(first["user_id"]), uuid.UUID(second["organization_id"])
    )

    response = client.get(ME_URL, headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 401


def test_deactivated_user_is_rejected(client, db):
    user, headers = register_and_login(client)
    set_tenant(db, uuid.UUID(user["organization_id"]))
    db.get(User, uuid.UUID(user["user_id"])).is_active = False
    db.commit()

    assert client.get(ME_URL, headers=headers).status_code == 401

REFRESH_URL = "/api/v1/auth/refresh"


def login_tokens(client):
    unique = uuid.uuid4().hex
    email = f"admin-{unique}@example.com"
    client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": f"test-{unique}",
            "email": email,
            "password": PASSWORD,
        },
    )
    return client.post(
        "/api/v1/auth/login", json={"email": email, "password": PASSWORD}
    ).json()


def refresh(client, token):
    return client.post(REFRESH_URL, json={"refresh_token": token})


def test_refresh_returns_new_tokens(client, db):
    old = login_tokens(client)["refresh_token"]

    response = refresh(client, old)

    assert response.status_code == 200
    assert response.json()["refresh_token"] != old


def test_reusing_an_old_refresh_token_revokes_the_session(client, db):
    old = login_tokens(client)["refresh_token"]
    new = refresh(client, old).json()["refresh_token"]

    assert refresh(client, old).status_code == 401
    assert refresh(client, new).status_code == 401


def test_logout_revokes_refresh_token(client, db):
    token = login_tokens(client)["refresh_token"]

    response = client.post("/api/v1/auth/logout", json={"refresh_token": token})

    assert response.status_code == 204
    assert refresh(client, token).status_code == 401


def test_fake_refresh_token_is_rejected(client, db):
    assert refresh(client, "not-a-token").status_code == 401
    assert refresh(client, f"{uuid.uuid4()}.made-up").status_code == 401