"""Source closure for the Linux x86-64 utilities with an embedded runtime."""
from pathlib import Path
import struct

from . import read, sha

STATE = "cold_deps"
START = "source tree only, assemble compiler with runtime, link, check, compile, audit and validate"
PROGRAMS = ("lgrep", "lls", "lfind")
PHASES = [
    ["compiler_assemble", ["as", "--64", "--MD", "build/kern.d", "src/kern.s", "-o", "build/kern.o"]],
    ["compiler_link", ["ld", "-t", "-z", "noexecstack", "build/kern.o", "-o", "kern"]],
]
OUTPUTS = ("kern", "build/kern.d", "build/kern.o")


def inputs():
    selected = {}
    for line in read("packaging/manifest").decode().splitlines():
        if not line.startswith("source "):
            continue
        _, path = line.split()
        if (path.startswith("src/") or path in ("native/aarch64/ops.inc", "native/task/runtime.s")
                or (path.startswith("native/task/") and path.endswith("-x86_64.s"))):
            if path in selected or Path(path).suffix not in (".s", ".inc"):
                raise ValueError("duplicate or non-source bootstrap input")
            selected[path] = sha(read(path))
    if not {"src/kern.s", "native/task/runtime.s"} <= selected.keys():
        raise ValueError("missing compiler or embedded runtime")
    return selected


def check_dependencies(data, sources):
    fields = data.replace("\\\n", " ").split()
    if fields[:1] != ["build/kern.o:"] or sorted(fields[1:]) != sorted(sources):
        raise ValueError("bootstrap dependency list differs from pinned sources")


def static_types(image, kind):
    if (len(image) < 64 or image[:7] != b"\x7fELF\x02\x01\x01"
            or struct.unpack_from("<HH", image, 16) != (kind, 62)):
        raise ValueError("invalid x86-64 bootstrap or application ELF")
    offset, = struct.unpack_from("<Q", image, 32)
    size, count = struct.unpack_from("<HH", image, 54)
    if offset != 64 or size != 56 or not 1 <= count <= 64 or offset + count*size > len(image):
        raise ValueError("invalid ELF segment table")
    types = [struct.unpack_from("<I", image, offset + i*size)[0] for i in range(count)]
    check_types(types)
    return types


def check_types(types):
    # PT_LOAD is required. PT_INTERP and PT_DYNAMIC imply external inputs.
    if not 1 <= len(types) <= 64 or 1 not in types or 2 in types or 3 in types:
        raise ValueError("unexpected loader or dynamic dependency")
