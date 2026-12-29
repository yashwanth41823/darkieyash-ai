import uuid

import pytest

from backend.app.database.session import SessionLocal
from backend.app.database.tenant import set_tenant
from backend.app.models import (
    Department,
    Document,
    DocumentPermission,
    Organization,
    User,
)
from backend.app.security.documents import readable_documents

ADMIN, EMPLOYEE = 2, 4


def add(session, item):
    session.add(item)
    session.flush()
    return item


def add_user(session, organization, role_id=EMPLOYEE, department=None):
    return add(
        session,
        User(
            organization_id=organization.id,
            department_id=department.id if department else None,
            role_id=role_id,
            email=f"{uuid.uuid4()}@example.com",
            password_hash="not-a-real-hash",
        ),
    )


def add_organization(session):
    organization_id = uuid.uuid4()
    set_tenant(session, organization_id)
    return add(
        session, Organization(id=organization_id, name=f"test-{organization_id}")
    )


@pytest.fixture
def company():
    """Test data in a transaction that is never committed."""
    with SessionLocal() as session:
        organization = add_organization(session)
        finance = add(
            session, Department(organization_id=organization.id, name="Finance")
        )
        people = {
            "owner": add_user(session, organization, department=finance),
            "colleague": add_user(session, organization, department=finance),
            "outsider": add_user(session, organization),
            "admin": add_user(session, organization, role_id=ADMIN),
        }
        documents = {
            visibility: add(
                session,
                Document(
                    organization_id=organization.id,
                    uploaded_by=people["owner"].id,
                    department_id=finance.id,
                    visibility=visibility,
                    filename=f"{visibility}.txt",
                    content_type="text/plain",
                    size_bytes=1,
                    sha256="0" * 64,
                ),
            )
            for visibility in ("private", "department", "organization")
        }
        yield session, people, documents


def visible(session, user):
    return {d.visibility for d in session.scalars(readable_documents(user))}


def test_owner_and_admin_see_everything(company):
    session, people, _ = company
    everything = {"private", "department", "organization"}

    assert visible(session, people["owner"]) == everything
    assert visible(session, people["admin"]) == everything


def test_colleague_does_not_see_private_documents(company):
    session, people, _ = company

    assert visible(session, people["colleague"]) == {"department", "organization"}


def test_user_outside_the_department_sees_only_shared_documents(company):
    session, people, _ = company

    assert visible(session, people["outsider"]) == {"organization"}


def test_permission_grants_access_to_one_document(company):
    session, people, documents = company
    outsider = people["outsider"]
    add(
        session,
        DocumentPermission(
            organization_id=outsider.organization_id,
            document_id=documents["private"].id,
            user_id=outsider.id,
        ),
    )

    assert visible(session, outsider) == {"private", "organization"}


def test_another_organization_sees_nothing(company):
    session, _, _ = company
    other = add_organization(session)
    other_admin = add_user(session, other, role_id=ADMIN)

    assert visible(session, other_admin) == set()