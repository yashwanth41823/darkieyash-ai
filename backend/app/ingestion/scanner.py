"""Sends files to the ClamAV scanner (clamd) running on this computer."""

import socket
import struct

from backend.app.core.config import settings

BLOCK_SIZE = 64 * 1024


class MalwareFound(Exception):
    """ClamAV recognised something harmful."""


class ScannerUnavailable(Exception):
    """The file could not be scanned."""


def scan_for_malware(content: bytes) -> None:
    address = (settings.clamav_host, settings.clamav_port)
    try:
        with socket.create_connection(address, timeout=60) as connection:
            # INSTREAM: send the file in blocks, each preceded by its length.
            connection.sendall(b"zINSTREAM\0")
            for start in range(0, len(content), BLOCK_SIZE):
                block = content[start : start + BLOCK_SIZE]
                connection.sendall(struct.pack("!I", len(block)) + block)
            connection.sendall(struct.pack("!I", 0))

            reply = b""
            while not reply.endswith(b"\0"):
                part = connection.recv(4096)
                if not part:
                    break
                reply += part
    except OSError as error:
        raise ScannerUnavailable() from error

    result = reply.rstrip(b"\0").strip()
    if result.endswith(b"FOUND"):
        raise MalwareFound(result.decode(errors="replace"))
    # Anything except a clear OK counts as not scanned.
    if result != b"stream: OK":
        raise ScannerUnavailable()