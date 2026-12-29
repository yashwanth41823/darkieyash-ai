import uuid
from pathlib import Path

from backend.app.core.config import settings


def save_file(
    organization_id: uuid.UUID,
    document_id: uuid.UUID,
    content: bytes,
    suffix: str,
) -> Path:
    """Stores a file under server-chosen names, never the uploaded name."""
    folder = settings.storage_dir / str(organization_id)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{document_id}{suffix}"
    path.write_bytes(content)
    return path