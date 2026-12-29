import io
import uuid

import pymupdf
import pytest
from docx import Document as WordDocument

from backend.app.core.config import settings

API = "/api/v1"
PASSWORD = "example-password-123"


@pytest.fixture(autouse=True)
def temporary_storage(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "storage_dir", tmp_path)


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
    return {"Authorization": f"Bearer {token}"}


def upload(client, headers, name, content):
    return client.post(
        f"{API}/documents", files={"file": (name, content)}, headers=headers
    )


def chunks(client, headers, document_id):
    url = f"{API}/documents/{document_id}/chunks"
    return client.get(url, headers=headers).json()


def make_pdf(*page_texts):
    pdf = pymupdf.open()
    for text in page_texts:
        page = pdf.new_page()
        if text:
            page.insert_text((72, 72), text)
    return pdf.tobytes()


def make_docx():
    document = WordDocument()
    document.add_paragraph("Leave policy")
    table = document.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "Paid leave"
    table.cell(0, 1).text = "18 days"
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def test_pdf_chunks_keep_their_page_numbers(client, db):
    admin = new_admin(client)

    response = upload(client, admin, "a.pdf", make_pdf("First page", "Second page"))

    assert response.status_code == 201
    result = chunks(client, admin, response.json()["id"])
    assert [(c["page_number"], c["content"]) for c in result] == [
        (1, "First page"),
        (2, "Second page"),
    ]


def test_word_text_and_tables_are_read(client, db):
    admin = new_admin(client)

    response = upload(client, admin, "a.docx", make_docx())

    assert response.status_code == 201
    content = chunks(client, admin, response.json()["id"])[0]["content"]
    assert "Leave policy" in content
    assert "Paid leave | 18 days" in content


@pytest.mark.parametrize(
    ("name", "content"),
    [
        ("fake.pdf", b"just some text"),
        ("broken.pdf", b"%PDF-1.7 broken"),
        ("scanned.pdf", make_pdf("")),
        ("fake.docx", b"just some text"),
        ("image.png", b"\x89PNG"),
    ],
)
def test_bad_files_are_rejected(client, db, name, content):
    admin = new_admin(client)

    assert upload(client, admin, name, content).status_code == 400