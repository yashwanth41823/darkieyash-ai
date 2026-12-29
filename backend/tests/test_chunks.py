import uuid

import pytest

from backend.app.core.config import settings
from backend.app.ingestion.chunking import clean_text, split_into_chunks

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


def upload(client, headers, content):
    return client.post(
        f"{API}/documents",
        files={"file": ("notes.txt", content)},
        headers=headers,
    ).json()["id"]


def test_short_text_is_one_chunk():
    assert split_into_chunks("Hello world") == ["Hello world"]


def test_long_text_is_split_without_losing_words():
    words = [f"word{number}" for number in range(600)]

    chunks = split_into_chunks(" ".join(words))

    assert len(chunks) > 1
    assert all(len(chunk) <= 1000 for chunk in chunks)
    assert set(" ".join(chunks).split()) == set(words)


def test_text_without_spaces_is_still_split():
    chunks = split_into_chunks("x" * 2500)

    assert len(chunks) == 3


def test_clean_text_removes_extra_blank_lines():
    assert clean_text("a  \r\n\r\n\r\n\r\nb\r\n") == "a\n\nb"


def test_upload_creates_chunks(client, db):
    admin = new_admin(client)
    document_id = upload(client, admin, b"Employees get 18 days of paid leave.")

    response = client.get(f"{API}/documents/{document_id}/chunks", headers=admin)
   
    assert response.json() == [
        {
            "chunk_index": 0,
            "content": "Employees get 18 days of paid leave.",
            "page_number": None,
        }
    ]


def test_chunks_are_hidden_from_people_without_access(client, db):
    admin = new_admin(client)
    document_id = upload(client, admin, b"Secret salary table")
    email = f"user-{uuid.uuid4().hex}@example.com"
    client.post(
        f"{API}/users",
        json={"email": email, "password": PASSWORD, "role": "employee"},
        headers=admin,
    )
    url = f"{API}/documents/{document_id}/chunks"

    for headers in (login(client, email), new_admin(client)):
        response = client.get(url, headers=headers)
        assert response.status_code == 404
        assert "salary" not in response.text