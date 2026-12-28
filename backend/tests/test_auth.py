import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.database.session import engine, get_db
from backend.app.database.tenant import set_tenant
from backend.app.main import app
from backend.app.models import User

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