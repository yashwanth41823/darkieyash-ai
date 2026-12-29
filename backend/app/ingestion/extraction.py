"""Checks an uploaded file and reads its text, page by page."""

import io
import zipfile
from dataclasses import dataclass

import pymupdf
from docx import Document as WordDocument

from backend.app.ingestion.validation import InvalidFile, validate_txt

MAX_PDF_PAGES = 500
MAX_DOCX_UNPACKED_BYTES = 50 * 1024 * 1024
DOCX_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


@dataclass
class ExtractedFile:
    content_type: str
    suffix: str
    # (page number, text). Only PDFs have page numbers.
    pages: list[tuple[int | None, str]]


def extract_file(filename: str, content: bytes, max_bytes: int) -> ExtractedFile:
    if len(content) > max_bytes:
        raise InvalidFile("The file is too large")

    name = filename.lower()
    if name.endswith(".txt"):
        validate_txt(filename, content, max_bytes)
        text = content.decode("utf-8-sig")
        return ExtractedFile("text/plain", ".txt", [(None, text)])
    if name.endswith(".pdf"):
        return ExtractedFile("application/pdf", ".pdf", _read_pdf(content))
    if name.endswith(".docx"):
        return ExtractedFile(DOCX_TYPE, ".docx", [(None, _read_docx(content))])

    raise InvalidFile("Only .txt, .pdf and .docx files are supported")


def _read_pdf(content: bytes) -> list[tuple[int | None, str]]:
    # The name can lie, so check how the file actually begins.
    if not content.startswith(b"%PDF-"):
        raise InvalidFile("This is not a real PDF file")

    try:
        with pymupdf.open(stream=content, filetype="pdf") as pdf:
            if pdf.needs_pass:
                raise InvalidFile("Password-protected PDFs are not supported")
            if pdf.page_count > MAX_PDF_PAGES:
                raise InvalidFile("The PDF has too many pages")
            pages = [
                (number, page.get_text().replace("\x00", ""))
                for number, page in enumerate(pdf, start=1)
            ]
    except InvalidFile:
        raise
    except Exception:
        raise InvalidFile("The PDF is damaged and cannot be read")

    if not any(text.strip() for _, text in pages):
        raise InvalidFile("No text found. Scanned PDFs are not supported yet")
    return pages


def _read_docx(content: bytes) -> str:
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            # A DOCX is a zip. A tiny one can unpack into something enormous.
            unpacked = sum(item.file_size for item in archive.infolist())
            if unpacked > MAX_DOCX_UNPACKED_BYTES:
                raise InvalidFile("The document is too large when unpacked")

        document = WordDocument(io.BytesIO(content))
        lines = [paragraph.text for paragraph in document.paragraphs]
        for table in document.tables:
            for row in table.rows:
                lines.append(" | ".join(cell.text for cell in row.cells))
    except InvalidFile:
        raise
    except Exception:
        raise InvalidFile("This is not a readable Word document")

    text = "\n".join(lines).replace("\x00", "")
    if not text.strip():
        raise InvalidFile("No text found in the document")
    return text