import uuid

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import ProgrammingError

from backend.app.database.session import SessionLocal
from backend.app.database.tenant import set_tenant
from backend.app.models import Department, Organization


@pytest.fixture
def two_organizations():
    """Creates two organizations inside a transaction that is never committed."""
    with SessionLocal() as session:
        ids = []
        for _ in range(2):
            organization_id = uuid.uuid4()
            set_tenant(session, organization_id)
            session.add(Organization(id=organization_id, name=f"test-{organization_id}"))
            session.add(Department(organization_id=organization_id, name="Finance"))
            session.flush()
            ids.append(organization_id)
        yield session, ids[0], ids[1]


def visible_organization_ids(session):
    return set(session.scalars(select(Department.organization_id)))


def test_each_organization_sees_only_its_own_rows(two_organizations):
    session, first, second = two_organizations

    set_tenant(session, first)
    assert visible_organization_ids(session) == {first}

    set_tenant(session, second)
    assert visible_organization_ids(session) == {second}


def test_cannot_write_into_another_organization(two_organizations):
    session, first, second = two_organizations

    set_tenant(session, first)
    session.add(Department(organization_id=second, name="Intruder"))

    with pytest.raises(ProgrammingError, match="row-level security"):
        session.flush()


def test_no_tenant_means_no_rows():
    with SessionLocal() as session:
        assert list(session.scalars(select(Department))) == []


def test_app_role_cannot_bypass_row_level_security():
    with SessionLocal() as session:
        row = session.execute(
            text(
                "SELECT rolsuper, rolbypassrls FROM pg_roles "
                "WHERE rolname = current_user"
            )
        ).one()

    assert row == (False, False)