import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import ProgrammingError

from backend.app.database.session import SessionLocal

API = "/api/v1"
PASSWORD = "example-password-123"


def new_admin(client):
    unique = uuid.uuid4().hex
    email = f"admin-{unique}@example.com"
    client.post(
        f"{API}/auth/register",
        json={
            "organization_name": f"test-{unique}",
            "email": email,
            "password": PASSWORD,
        },
    )
    token = client.post(
        f"{API}/auth/login", json={"email": email, "password": PASSWORD}
    ).json()["access_token"]
    return email, {"Authorization": f"Bearer {token}"}


def actions(client, headers):
    entries = client.get(f"{API}/audit-logs", headers=headers).json()
    return [entry["action"] for entry in entries]


def test_important_actions_are_recorded(client, db):
    email, admin = new_admin(client)
    client.post(f"{API}/departments", json={"name": "Finance"}, headers=admin)
    client.post(f"{API}/auth/login", json={"email": email, "password": "wrong"})

    assert actions(client, admin) == [
        "login_failed",
        "department_created",
        "login_succeeded",
        "organization_registered",
    ]


def test_organizations_see_only_their_own_entries(client, db):
    _, first = new_admin(client)
    client.post(f"{API}/departments", json={"name": "Finance"}, headers=first)
    _, second = new_admin(client)

    assert "department_created" not in actions(client, second)


@pytest.mark.parametrize(
    "statement",
    ["UPDATE audit_logs SET action = 'changed'", "DELETE FROM audit_logs"],
)
def test_app_cannot_change_or_delete_entries(statement):
    with SessionLocal() as session:
        with pytest.raises(ProgrammingError, match="permission denied"):
            session.execute(text(statement))