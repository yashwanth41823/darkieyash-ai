import uuid

from sqlalchemy.orm import Session

from backend.app.models import AuditLog


def record(
    db: Session,
    organization_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    action: str,
    target_id: uuid.UUID | None = None,
) -> None:
    """Adds an audit entry. It is saved by the same commit as the action."""
    # Save the action first, so a new organization exists before it is referenced.
    db.flush()
    db.add(
        AuditLog(
            organization_id=organization_id,
            actor_user_id=actor_user_id,
            action=action,
            target_id=target_id,
        )
    )