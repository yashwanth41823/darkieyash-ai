import uuid

import pytest

from backend.app.core.config import settings

API = "/api/v1"
PASSWORD = "example-password-123"


@pytest.fixture(autouse=True)
def temporary_storage(tmp_path, monkeypatch):
    """Keeps test files out of the real storage folder."""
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


def upload(client, headers, name="notes.txt", content=b"Hello", visibility="private"):
    return client.post(
        f"{API}/documents",
        files={"file": (name, content)},
        data={"visibility": visibility},
        headers=headers,
    )


def filenames(client, headers):
    documents = client.get(f"{API}/documents", headers=headers).json()
    return [document["filename"] for document in documents]


def test_upload_saves_and_lists_the_file(client, db, temporary_storage):
    admin = new_admin(client)

    response = upload(client, admin)

    assert response.status_code == 201
    assert filenames(client, admin) == ["notes.txt"]
    saved = list(temporary_storage.rglob("*.txt"))
    assert [path.stem for path in saved] == [response.json()["id"]]
    assert saved[0].read_bytes() == b"Hello"


@pytest.mark.parametrize(
    ("name", "content"),
    [
        ("virus.exe", b"Hello"),
        ("binary.txt", b"MZ\x00\x01"),
        ("latin.txt", b"\xff\xfe\xfa"),
        ("empty.txt", b"   "),
    ],
)
def test_unsafe_files_are_rejected(client, db, temporary_storage, name, content):
    admin = new_admin(client)

    assert upload(client, admin, name, content).status_code == 400
    assert filenames(client, admin) == []
    assert list(temporary_storage.rglob("*.*")) == []


def test_large_file_is_rejected(client, db, monkeypatch):
    monkeypatch.setattr(settings, "max_upload_bytes", 10)
    admin = new_admin(client)

    assert upload(client, admin, content=b"x" * 11).status_code == 400


def test_folders_in_the_filename_are_removed(client, db, temporary_storage):
    admin = new_admin(client)

    response = upload(client, admin, name="../../secret.txt")

    assert response.json()["filename"] == "secret.txt"
    assert all(temporary_storage in p.parents for p in temporary_storage.rglob("*"))


def test_private_documents_are_hidden_from_other_employees(client, db):
    admin = new_admin(client)
    owner = new_employee(client, admin)
    colleague = new_employee(client, admin)

    upload(client, owner, name="mine.txt")
    upload(client, admin, name="for-all.txt", visibility="organization")

    assert filenames(client, colleague) == ["for-all.txt"]
    assert sorted(filenames(client, owner)) == ["for-all.txt", "mine.txt"]


def test_employee_cannot_share_with_the_whole_organization(client, db):
    employee = new_employee(client, new_admin(client))

    response = upload(client, employee, visibility="organization")

    assert response.status_code == 403


def test_other_organizations_see_nothing(client, db):
    first = new_admin(client)
    upload(client, first, visibility="organization")

    assert filenames(client, new_admin(client)) == []