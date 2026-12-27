import uuid

import pytest
from sqlalchemy.exc import IntegrityError

from backend.app.database.session import SessionLocal
from backend.app.models import Department, Organization, User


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