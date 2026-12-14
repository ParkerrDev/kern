"""Give byte counters the same linear memory without changing any instructions."""
from hashlib import sha256

from build import SRC, run

# The normalized drivers have exactly two functions and memory index zero.
# Parse only their five sections and reject any drift in the driver layout.
MAGIC = b"\0asm\1\0\0\0"
MEMORY = b"\x01\x00\x12"  # one memory, no maximum, 18 pages
IMPORT = b"\x01\x05bench\x05input\x02" + MEMORY[1:]


def sections(raw, expected):
    if not raw.startswith(MAGIC):
        raise ValueError("Expected a Wasm v1 driver")
    pos = len(MAGIC)
    result = {}
    for kind in expected:
        if pos >= len(raw) or raw[pos] != kind:
            raise ValueError(f"Expected driver section {kind}")
        start = pos
        pos += 1
        size = 0
        for shift in range(0, 35, 7):
            if pos >= len(raw):
                raise ValueError("Short section length")
            byte = raw[pos]
            pos += 1
            size |= (byte & 127) << shift
            if byte < 128:
                break
        else:
            raise ValueError("Invalid section length")
        if size > len(raw) - pos:
            raise ValueError("Truncated driver")
        result[kind] = raw[start:pos+size]
        pos += size
    if pos != len(raw):
        raise ValueError("Unexpected trailing section")
    return result


def imported(raw):
    parts = sections(raw, (1, 3, 5, 7, 10))
    if parts[5] != bytes([5, len(MEMORY)]) + MEMORY:
        raise ValueError("Expected one unbounded 18-page input")
    return MAGIC + parts[1] + bytes([2, len(IMPORT)]) + IMPORT + parts[3] + parts[7] + parts[10]


def identity(raw):
    return dict(bytes=len(raw), sha256=sha256(raw).hexdigest())


def verify_pair(private, common):
    left = sections(private, (1, 3, 5, 7, 10))
    right = sections(common, (1, 2, 3, 7, 10))
    if any(left[i] != right[i] for i in (1, 3, 7, 10)) or imported(private) != common:
        raise ValueError("Only the input memory may differ")
    return dict(**identity(common), code=identity(right[10]))


def prepare(path):
    raw = path.read_bytes()
    target = path.with_suffix(".input.wasm")
    target.write_bytes(imported(raw))
    run("wasm-validate", target)
    common = target.read_bytes()
    return common, verify_pair(raw, common)


def sources():
    return {f: sha256((SRC / f).read_bytes()).hexdigest()
            for f in ("count.js", "count.py", "counter_memory.py", "allocation.py", "bench.py")}
