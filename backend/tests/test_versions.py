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


def upload(client, headers, content, **data):
    return client.post(
        f"{API}/documents",
        files={"file": ("policy.txt", content)},
        data=data,
        headers=headers,
    )


def listed(client, headers, path=""):
    documents = client.get(f"{API}/documents{path}", headers=headers).json()
    return [(d["id"], d["version"]) for d in documents]


def test_new_version_replaces_old_one_in_the_list(client, db):
    admin = new_admin(client)
    first = upload(client, admin, b"18 days").json()["id"]

    second = upload(client, admin, b"20 days", replaces=first).json()

    assert second["version"] == 2
    assert listed(client, admin) == [(second["id"], 2)]
    history = listed(client, admin, f"/{first}/versions")
    assert history == [(second["id"], 2), (first, 1)]


def test_only_the_latest_version_can_be_replaced(client, db):
    admin = new_admin(client)
    first = upload(client, admin, b"one").json()["id"]
    upload(client, admin, b"two", replaces=first)

    assert upload(client, admin, b"three", replaces=first).status_code == 409


def test_old_content_can_be_restored(client, db):
    admin = new_admin(client)
    first = upload(client, admin, b"one").json()["id"]
    second = upload(client, admin, b"two", replaces=first).json()["id"]

    response = upload(client, admin, b"one", replaces=second)

    assert response.json()["version"] == 3


def test_new_version_keeps_the_same_audience(client, db):
    admin = new_admin(client)
    employee = new_employee(client, admin)
    first = upload(client, admin, b"one", visibility="organization").json()["id"]

    second = upload(client, admin, b"two", replaces=first).json()

    assert second["visibility"] == "organization"
    assert listed(client, employee) == [(second["id"], 2)]


def test_others_cannot_replace_a_document(client, db):
    admin = new_admin(client)
    employee = new_employee(client, admin)
    shared = upload(client, admin, b"one", visibility="organization").json()["id"]
    private = upload(client, admin, b"two").json()["id"]

    assert upload(client, employee, b"x", replaces=shared).status_code == 403
    assert upload(client, employee, b"y", replaces=private).status_code == 404
    other = new_admin(client)
    assert upload(client, other, b"z", replaces=shared).status_code == 404