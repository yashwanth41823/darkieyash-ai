import hashlib
import uuid
from datetime import datetime, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.database.session import get_db
from backend.app.ingestion.chunking import clean_text, split_into_chunks
from backend.app.ingestion.extraction import extract_file
from backend.app.ingestion.scanner import (
    MalwareFound,
    ScannerUnavailable,
    scan_for_malware,
)
from backend.app.ingestion.storage import save_file
from backend.app.ingestion.validation import InvalidFile, clean_filename
from backend.app.models import Document, DocumentChunk, DocumentPermission, User
from backend.app.schemas.documents import ChunkResponse, DocumentResponse
from backend.app.security.audit import record
from backend.app.security.dependencies import get_current_user
from backend.app.security.documents import readable_documents

router = APIRouter(prefix="/documents", tags=["documents"])

CAN_SHARE_WITH_EVERYONE = {"organization_admin", "department_manager"}


@router.post("", response_model=DocumentResponse, status_code=201)
def upload_document(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    file: Annotated[UploadFile, File()],
    visibility: Annotated[
        Literal["private", "department", "organization"], Form()
    ] = "private",
    replaces: Annotated[uuid.UUID | None, Form()] = None,
):
    previous = None
    if replaces is not None:
        query = readable_documents(user).where(Document.id == replaces)
        # The lock stops two people creating the same next version at once.
        previous = db.scalars(query.with_for_update()).first()
        if previous is None:
            raise HTTPException(status_code=404, detail="Document not found")
        if previous.uploaded_by != user.id:
            raise HTTPException(
                status_code=403, detail="Only the uploader can add a new version"
            )
        if not previous.is_latest:
            raise HTTPException(
                status_code=409, detail="A newer version already exists"
            )
        # A new version keeps the same audience as the one it replaces.
        visibility = previous.visibility

    if visibility == "organization" and user.role.name not in CAN_SHARE_WITH_EVERYONE:
        raise HTTPException(
            status_code=403, detail="Not allowed to share with everyone"
        )
    if previous is None and visibility == "department" and not user.department_id:
        raise HTTPException(status_code=400, detail="You are not in a department")

    filename = clean_filename(file.filename or "")
    # Read one byte past the limit, which is enough to know it is too big.
    content = file.file.read(settings.max_upload_bytes + 1)

    # Scan before any other code opens the file.
    try:
        scan_for_malware(content)
    except MalwareFound:
        record(db, user.organization_id, user.id, "malware_blocked")
        db.commit()
        raise HTTPException(status_code=400, detail="The file failed the virus scan")
    except ScannerUnavailable:
        # Refuse the file rather than accept it without scanning.
        raise HTTPException(status_code=503, detail="Virus scanner is not available")

    try:
        extracted = extract_file(filename, content, settings.max_upload_bytes)
    except InvalidFile as error:
        raise HTTPException(status_code=400, detail=str(error))

    fingerprint = hashlib.sha256(content).hexdigest()
    # Compare only with your own uploads and files shared with everyone, so the
    # answer never reveals that someone else has a private copy.
    duplicate = readable_documents(user).where(
        Document.sha256 == fingerprint,
        Document.is_latest,
        or_(Document.uploaded_by == user.id, Document.visibility == "organization"),
    )
    if db.scalars(duplicate.limit(1)).first() is not None:
        raise HTTPException(status_code=409, detail="This file is already uploaded")

    response = DocumentResponse(
        id=uuid.uuid4(),
        filename=filename,
        version=previous.version + 1 if previous else 1,
        visibility=visibility,
        size_bytes=len(content),
        uploaded_by=user.id,
        created_at=datetime.now(timezone.utc),
    )
    if previous is not None:
        previous.is_latest = False
        db.flush()  # Free the "latest" place before adding the new version.

    db.add(
        Document(
            id=response.id,
            organization_id=user.organization_id,
            uploaded_by=user.id,
            department_id=(
                previous.department_id if previous else user.department_id
            ),
            family_id=previous.family_id if previous else response.id,
            version=response.version,
            visibility=visibility,
            filename=filename,
            content_type=extracted.content_type,
            size_bytes=response.size_bytes,
            sha256=fingerprint,
            created_at=response.created_at,
        )
    )
    db.flush()  # The document must exist before its chunks.

    if previous is not None:
        # People who were given access to the old version keep it.
        grants = select(DocumentPermission.user_id).where(
            DocumentPermission.document_id == previous.id
        )
        for user_id in db.scalars(grants).all():
            db.add(
                DocumentPermission(
                    organization_id=user.organization_id,
                    document_id=response.id,
                    user_id=user_id,
                )
            )

    pieces = [
        (page_number, chunk)
        for page_number, text in extracted.pages
        for chunk in split_into_chunks(clean_text(text))
    ]
    for index, (page_number, chunk) in enumerate(pieces):
        db.add(
            DocumentChunk(
                organization_id=user.organization_id,
                document_id=response.id,
                chunk_index=index,
                content=chunk,
                page_number=page_number,
            )
        )
    record(db, user.organization_id, user.id, "document_uploaded", response.id)

    path = save_file(user.organization_id, response.id, content, extracted.suffix)
    try:
        db.commit()
    except Exception:
        # Do not leave a file behind that the database does not know about.
        path.unlink(missing_ok=True)
        raise

    return response


@router.get("", response_model=list[DocumentResponse])
def list_documents(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
):
    query = (
        readable_documents(user)
        .where(Document.is_latest)
        .order_by(Document.created_at.desc())
        .limit(100)
    )
    return [
        DocumentResponse.model_validate(document, from_attributes=True)
        for document in db.scalars(query)
    ]


@router.get("/{document_id}/chunks", response_model=list[ChunkResponse])
def list_chunks(
    document_id: uuid.UUID,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
):
    # Check access to the document before returning any of its text.
    allowed = readable_documents(user).where(Document.id == document_id)
    if db.scalar(allowed) is None:
        raise HTTPException(status_code=404, detail="Document not found")

    query = (
        select(DocumentChunk)
        .where(DocumentChunk.document_id == document_id)
        .order_by(DocumentChunk.chunk_index)
    )
    return [
        ChunkResponse.model_validate(chunk, from_attributes=True)
        for chunk in db.scalars(query)
    ]


@router.get("/{document_id}/versions", response_model=list[DocumentResponse])
def list_versions(
    document_id: uuid.UUID,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
):
    document = db.scalars(
        readable_documents(user).where(Document.id == document_id)
    ).first()
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")

    # Access is checked for every version, not only the one asked about.
    query = (
        readable_documents(user)
        .where(Document.family_id == document.family_id)
        .order_by(Document.version.desc())
    )
    return [
        DocumentResponse.model_validate(item, from_attributes=True)
        for item in db.scalars(query)
    ]