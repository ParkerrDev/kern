"""Recover one KTB1 bit given the trusted SHA-256 of the intact file."""
import os
import re
from functools import cache
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import NamedTuple

from . import storage

# TableRecovery.lean proves that a single-bit search is unique in files
# up to this size. Larger stored files can be verified but not repaired.
MAX_FILE = 11276428
_POLY = 0xedb88320
_HIGH = 1 << 31
_BLOCK = 4096


class Recovery(NamedTuple):
    data: bytes
    bit: int | None  # Absolute bit from the start of the file, low bit first.


def _back(x):
    # The high bit records which feedback branch the reflected CRC took.
    return ((x ^ _POLY) << 1 | 1) if x & _HIGH else x << 1


@cache
def _index():
    # From the last file bit backwards, the first 32 states are the checksum
    # bits. One more forward step gives the last body bit's syndrome.
    offsets = {}
    x = _HIGH
    for i in range(_BLOCK):
        offsets[x] = i
        x = (x >> 1) ^ (_POLY if x & 1 else 0)

    # Build the inverse block jump on one-hot states. The inverse maps
    # 1 << i to 1 << (i+1) for i < 31 and distributes over XOR.
    basis = 1
    for _ in range(_BLOCK):
        basis = _back(basis)
    tables = []
    for _ in range(4):
        entries = [0]
        for _ in range(8):
            entries += [x ^ basis for x in entries]
            basis = _back(basis)
        tables.append(entries)
    return offsets, tables


def _locate(syndrome, bits):
    offsets, (a, b, c, d) = _index()
    for base in range(0, bits, _BLOCK):
        offset = offsets.get(syndrome)
        if offset is not None and base + offset < bits:
            return bits - 1 - base - offset
        syndrome = (a[syndrome & 255] ^ b[syndrome >> 8 & 255]
                    ^ c[syndrome >> 16 & 255] ^ d[syndrome >> 24])
    raise ValueError("no single-bit repair in this file")


def recover(data: bytes, expected_sha256: str) -> Recovery:
    """Return a validated original or fail. Never trust a CRC match alone."""
    if not isinstance(expected_sha256, str) or not re.fullmatch("[0-9a-fA-F]{64}", expected_sha256):
        raise ValueError("expected 64 hexadecimal digits for the original SHA-256")
    syndrome = storage._syndrome(data)
    bit = None
    if syndrome:
        if len(data) > MAX_FILE:
            raise ValueError(f"single-bit repair covers files up to {MAX_FILE} bytes")
        bit = _locate(syndrome, len(data) * 8)
        candidate = bytearray(data)
        candidate[bit // 8] ^= 1 << (bit % 8)
        data = bytes(candidate)
    if sha256(data).hexdigest() != expected_sha256.lower():
        raise ValueError("table does not match the original SHA-256")
    storage._scan(data, frozenset())
    return Recovery(data, bit)


def recover_to(data: bytes, expected_sha256: str, output: Path) -> int | None:
    """Publish a complete, private copy without replacing any existing path."""
    result = recover(data, expected_sha256)
    with TemporaryDirectory(dir=output.parent) as directory:
        staging = Path(directory) / "verified.ktb"
        with staging.open("xb") as stream:
            staging.chmod(0o600)
            stream.write(result.data)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(staging, output)
    return result.bit
