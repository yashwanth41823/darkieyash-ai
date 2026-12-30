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
from backend.app.ingestion.storage import save_file
from backend.app.ingestion.validation import InvalidFile, clean_filename
from backend.app.models import Document, DocumentChunk, User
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
):
    if visibility == "organization" and user.role.name not in CAN_SHARE_WITH_EVERYONE:
        raise HTTPException(
            status_code=403, detail="Not allowed to share with everyone"
        )
    if visibility == "department" and user.department_id is None:
        raise HTTPException(status_code=400, detail="You are not in a department")

    filename = clean_filename(file.filename or "")
    # Read one byte past the limit, which is enough to know it is too big.
    content = file.file.read(settings.max_upload_bytes + 1)

    try:
        extracted = extract_file(filename, content, settings.max_upload_bytes)
    except InvalidFile as error:
        raise HTTPException(status_code=400, detail=str(error))

    fingerprint = hashlib.sha256(content).hexdigest()
    # Compare only with your own uploads and files shared with everyone, so the
    # answer never reveals that someone else has a private copy.
    duplicate = readable_documents(user).where(
        Document.sha256 == fingerprint,
        or_(Document.uploaded_by == user.id, Document.visibility == "organization"),
    )
    if db.scalars(duplicate.limit(1)).first() is not None:
        raise HTTPException(status_code=409, detail="This file is already uploaded")

    response = DocumentResponse(
        id=uuid.uuid4(),
        filename=filename,
        visibility=visibility,
        size_bytes=len(content),
        uploaded_by=user.id,
        created_at=datetime.now(timezone.utc),
    )
    db.add(
        Document(
            id=response.id,
            organization_id=user.organization_id,
            uploaded_by=user.id,
            department_id=user.department_id,
            visibility=visibility,
            filename=filename,
            content_type=extracted.content_type,
            size_bytes=response.size_bytes,
            sha256=fingerprint,
            created_at=response.created_at,
        )
    )
    db.flush()  # The document must exist before its chunks.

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
    query = readable_documents(user).order_by(Document.created_at.desc()).limit(100)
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