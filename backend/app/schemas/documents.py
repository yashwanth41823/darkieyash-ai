import uuid
from datetime import datetime

from pydantic import BaseModel


class DocumentResponse(BaseModel):
    id: uuid.UUID
    filename: str
    version: int
    visibility: str
    size_bytes: int
    uploaded_by: uuid.UUID
    created_at: datetime


class ChunkResponse(BaseModel):
    chunk_index: int
    content: str
    page_number: int | None