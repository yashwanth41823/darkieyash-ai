import uuid

import pytest
from sqlalchemy import func, select

from backend.app.core.config import settings
from backend.app.models import DocumentChunk

API = "/api/v1"
PASSWORD = "example-password-123"


@pytest.fixture(autouse=True)
def temporary_storage(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "storage_dir", tmp_path)
    return tmp_path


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
    ).json()["id"]


def delete(client, headers, document_id):
    url = f"{API}/documents/{document_id}"
    return client.delete(url, headers=headers).status_code


def test_delete_removes_all_versions_chunks_and_files(client, db, temporary_storage):
    admin = new_admin(client)
    first = upload(client, admin, b"one")
    second = upload(client, admin, b"two", replaces=first)

    assert delete(client, admin, second) == 204

    assert client.get(f"{API}/documents", headers=admin).json() == []
    old = client.get(f"{API}/documents/{first}/chunks", headers=admin)
    assert old.status_code == 404
    count = select(func.count()).select_from(DocumentChunk)
    assert db.scalar(count.where(DocumentChunk.document_id.in_([first, second]))) == 0
    assert list(temporary_storage.rglob("*.txt")) == []


def test_admin_can_delete_an_employees_document(client, db):
    admin = new_admin(client)
    document_id = upload(client, new_employee(client, admin), b"one")

    assert delete(client, admin, document_id) == 204


def test_others_cannot_delete(client, db, temporary_storage):
    admin = new_admin(client)
    employee = new_employee(client, admin)
    shared = upload(client, admin, b"one", visibility="organization")
    private = upload(client, admin, b"two")

    assert delete(client, employee, shared) == 403
    assert delete(client, employee, private) == 404
    assert delete(client, new_admin(client), shared) == 404
    assert len(list(temporary_storage.rglob("*.txt"))) == 2