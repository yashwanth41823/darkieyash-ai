import uuid

from sqlalchemy import text
from sqlalchemy.orm import Session


def set_tenant(session: Session, organization_id: uuid.UUID) -> None:
    session.execute(
        text("SELECT set_config('app.current_organization_id', :id, true)"),
        {"id": str(organization_id)},
    )