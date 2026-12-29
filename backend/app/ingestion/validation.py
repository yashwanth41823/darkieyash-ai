class InvalidFile(ValueError):
    """The upload failed a safety check. The message is safe to show."""


def clean_filename(filename: str) -> str:
    """Keeps only the name itself, without folders or control characters."""
    name = filename.replace("\\", "/").split("/")[-1]
    name = "".join(char for char in name if char.isprintable()).strip()
    return name[-255:]


def validate_txt(filename: str, content: bytes, max_bytes: int) -> None:
    if not filename.lower().endswith(".txt"):
        raise InvalidFile("Only .txt files are supported for now")
    if len(content) > max_bytes:
        raise InvalidFile("The file is too large")
    if b"\x00" in content:
        raise InvalidFile("The file is not plain text")

    try:
        decoded = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise InvalidFile("The file must be saved as UTF-8 text")

    if not decoded.strip():
        raise InvalidFile("The file is empty")