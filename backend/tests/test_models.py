import uuid

import pytest
from sqlalchemy.exc import IntegrityError

from backend.app.database.base import Base
from backend.app.database.session import SessionLocal
from backend.app.database.tenant import set_tenant
from backend.app.models import Department, Organization, User


def make_organization(session):
    organization = Organization(id=uuid.uuid4(), name=f"test-{uuid.uuid4()}")
    set_tenant(session, organization.id)
    session.add(organization)
    session.flush()
    return organization


def make_user(**values):
    return User(
        role_id=4,
        email=f"{uuid.uuid4()}@example.com",
        password_hash="not-a-real-hash",
        **values,
    )


def test_user_cannot_join_another_organizations_department():
    with SessionLocal() as session:
        first = make_organization(session)
        second = make_organization(session)
        department = Department(organization=second, name="Finance")
        session.add(department)
        session.flush()

        set_tenant(session, first.id)
        session.add(make_user(organization_id=first.id, department_id=department.id))

        with pytest.raises(IntegrityError, match="fk_users_organization_id_department_id"):
            session.flush()


def test_relationships_link_user_to_organization_department_and_role():
    with SessionLocal() as session:
        organization = make_organization(session)
        department = Department(organization=organization, name="Finance")
        user = make_user(organization=organization, department=department)
        session.add(user)
        session.flush()

        assert user in organization.users
        assert user in department.users
        assert user.role.name == "employee"


def test_tenant_tables_require_organization_id():
    shared_tables = {"organizations", "roles"}

    for table in Base.metadata.tables.values():
        if table.name not in shared_tables:
            assert "organization_id" in table.columns, table.name
            assert not table.columns["organization_id"].nullable, table.name