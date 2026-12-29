import re

CHUNK_SIZE = 1000
CHUNK_OVERLAP = 150


def clean_text(text: str) -> str:
    """Tidies line endings and removes extra blank lines."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def split_into_chunks(
    text: str, size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP
) -> list[str]:
    """Cuts text into overlapping pieces, preferably between words."""
    chunks = []
    start = 0

    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):
            middle = start + size // 2
            cut = max(text.rfind(" ", middle, end), text.rfind("\n", middle, end))
            if cut != -1:
                end = cut

        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= len(text):
            break

        # Step back a little so a sentence on the border is not lost.
        start = end - overlap
        space = text.find(" ", start, end)
        if space != -1:
            start = space + 1

    return chunks