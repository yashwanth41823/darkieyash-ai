import uuid

import pytest

from backend.app.core.config import settings

API = "/api/v1"
PASSWORD = "example-password-123"


@pytest.fixture(autouse=True)
def temporary_storage(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "storage_dir", tmp_path)


def login(client, email):
    token = client.post(
        f"{API}/auth/login", json={"email": email, "password": PASSWORD}
    ).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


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
    return login(client, email)


def new_employee(client, admin):
    email = f"user-{uuid.uuid4().hex}@example.com"
    client.post(
        f"{API}/users",
        json={"email": email, "password": PASSWORD, "role": "employee"},
        headers=admin,
    )
    return login(client, email)


def upload(client, headers, name="a.txt", visibility="private"):
    return client.post(
        f"{API}/documents",
        files={"file": (name, b"Same content")},
        data={"visibility": visibility},
        headers=headers,
    ).status_code


def test_same_file_cannot_be_uploaded_twice(client, db):
    admin = new_admin(client)

    assert upload(client, admin) == 201
    assert upload(client, admin, name="renamed.txt") == 409


def test_private_copy_of_someone_else_is_not_revealed(client, db):
    admin = new_admin(client)
    first = new_employee(client, admin)
    second = new_employee(client, admin)

    assert upload(client, first) == 201
    assert upload(client, second) == 201


def test_file_already_shared_with_everyone_is_a_duplicate(client, db):
    admin = new_admin(client)
    employee = new_employee(client, admin)

    assert upload(client, admin, visibility="organization") == 201
    assert upload(client, employee) == 409


def test_other_organizations_do_not_count(client, db):
    assert upload(client, new_admin(client)) == 201
    assert upload(client, new_admin(client)) == 201