import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.database.session import get_db
from backend.app.ingestion.storage import delete_file
from backend.app.models import Document, User
from backend.app.security.audit import record
from backend.app.security.dependencies import get_current_user
from backend.app.security.documents import readable_documents

router = APIRouter(prefix="/documents", tags=["documents"])


@router.delete("/{document_id}", status_code=204)
def delete_document(
    document_id: uuid.UUID,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
):
    """Deletes a document together with all of its versions."""
    document = db.scalars(
        readable_documents(user).where(Document.id == document_id)
    ).first()
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")

    is_admin = user.role.name == "organization_admin"
    if document.uploaded_by != user.id and not is_admin:
        raise HTTPException(
            status_code=403, detail="Not allowed to delete this document"
        )

    organization_id = user.organization_id
    versions = db.scalars(
        select(Document).where(
            Document.organization_id == organization_id,
            Document.family_id == document.family_id,
        )
    ).all()
    deleted_ids = [version.id for version in versions]

    # The database also removes each version's chunks and permissions.
    for version in versions:
        db.delete(version)
    record(db, organization_id, user.id, "document_deleted", document_id)
    db.commit()

    # Files go last: if the commit fails, nothing has been lost.
    for deleted_id in deleted_ids:
        delete_file(organization_id, deleted_id)