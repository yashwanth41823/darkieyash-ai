import uuid
import jwt

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.database.session import engine, get_db
from backend.app.database.tenant import set_tenant
from backend.app.main import app
from backend.app.models import User
from backend.app.security.tokens import create_access_token, decode_access_token

URL = "/api/v1/auth/register"
PASSWORD = "example-password-123"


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


def new_registration():
    unique = uuid.uuid4().hex
    return {
        "organization_name": f"test-{unique}",
        "email": f"Admin-{unique}@Example.com",
        "password": PASSWORD,
    }


def test_register_creates_organization_admin(client, db):
    data = new_registration()

    response = client.post(URL, json=data)

    assert response.status_code == 201
    body = response.json()
    assert body["role"] == "organization_admin"
    assert body["email"] == data["email"].lower()
    assert "password" not in response.text

    set_tenant(db, uuid.UUID(body["organization_id"]))
    user = db.scalars(select(User).where(User.email == body["email"])).one()
    assert user.password_hash.startswith("$argon2id$")


def test_duplicate_email_is_rejected(client, db):
    data = new_registration()
    client.post(URL, json=data)
    data["organization_name"] += "-second"

    response = client.post(URL, json=data)

    assert response.status_code == 409


def test_invalid_input_is_not_echoed_back(client, db):
    data = new_registration() | {"password": "short-pw"}

    response = client.post(URL, json=data)

    assert response.status_code == 422
    assert "short-pw" not in response.text


def test_client_cannot_choose_its_own_role(client, db):
    data = new_registration() | {"role": "super_admin", "role_id": 1}

    response = client.post(URL, json=data)

    assert response.json()["role"] == "organization_admin"

LOGIN_URL = "/api/v1/auth/login"


def test_login_returns_token_for_the_right_user(client, db):
    data = new_registration()
    registered = client.post(URL, json=data).json()

    response = client.post(
        LOGIN_URL, json={"email": data["email"], "password": PASSWORD}
    )

    assert response.status_code == 200
    claims = decode_access_token(response.json()["access_token"])
    assert claims["sub"] == registered["user_id"]
    assert claims["org"] == registered["organization_id"]


def test_wrong_password_and_unknown_email_look_the_same(client, db):
    data = new_registration()
    client.post(URL, json=data)

    wrong_password = client.post(
        LOGIN_URL, json={"email": data["email"], "password": "wrong-password"}
    )
    unknown_email = client.post(
        LOGIN_URL, json={"email": "nobody@example.com", "password": PASSWORD}
    )

    assert wrong_password.status_code == unknown_email.status_code == 401
    assert wrong_password.json() == unknown_email.json()


def test_altered_token_is_rejected():
    token = create_access_token(uuid.uuid4(), uuid.uuid4())
    header, payload, signature = token.split(".")
    forged_signature = ("A" if signature[0] != "A" else "B") + signature[1:]

    with pytest.raises(jwt.InvalidTokenError):
        decode_access_token(f"{header}.{payload}.{forged_signature}")