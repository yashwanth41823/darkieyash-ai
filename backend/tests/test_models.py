import uuid

import pytest
from sqlalchemy.exc import IntegrityError

from backend.app.database.session import SessionLocal
from backend.app.models import Department, Organization, User
from backend.app.database.base import Base


def test_user_cannot_join_another_organizations_department():
    with SessionLocal() as session:
        first = Organization(name=f"test-{uuid.uuid4()}")
        second = Organization(name=f"test-{uuid.uuid4()}")
        session.add_all([first, second])
        session.flush()

        department = Department(organization_id=second.id, name="Finance")
        session.add(department)
        session.flush()

        session.add(
            User(
                organization_id=first.id,
                department_id=department.id,
                role_id=4,
                email=f"{uuid.uuid4()}@example.com",
                password_hash="not-a-real-hash",
            )
        )

        with pytest.raises(IntegrityError, match="fk_users_organization_id_department_id"):
            session.flush()

def test_relationships_link_user_to_organization_department_and_role():
    with SessionLocal() as session:
        organization = Organization(name=f"test-{uuid.uuid4()}")
        department = Department(organization=organization, name="Finance")
        user = User(
            organization=organization,
            department=department,
            role_id=4,
            email=f"{uuid.uuid4()}@example.com",
            password_hash="not-a-real-hash",
        )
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