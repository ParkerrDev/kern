"""Measure direct Linux ELF segments and guest mmap requests, excluding RSS.

Run python3 -B -m rune.paint.measure_capacity after make cross. Both QEMU
user emulators supply guest syscall traces for the same small square scene.
"""

import json
import re
import subprocess
from hashlib import sha256
from pathlib import Path
from struct import Struct, unpack_from
from tempfile import TemporaryDirectory

from native.stream.build import COMPILER, CPUS
from rune.harness import TARGETS
from rune.paint.build import HERE, ROOT, build, renderer
from rune.paint.kits import packets
from rune.paint.replay import check

PROGRAM_HEADER = Struct("<IIQQQQQQ")


def digest(data):
    return sha256(data).hexdigest()


def load_bytes(raw, arch):
    if raw[:6] != b"\x7fELF\x02\x01" or unpack_from("<H", raw, 18)[0] != CPUS[arch]:
        raise ValueError(f"expected little-endian ELF64 for {arch}")
    offset, _, _, _, width, count = unpack_from("<QQIHHH", raw, 32)
    end = offset + width * count
    if width != PROGRAM_HEADER.size or end > len(raw):
        raise ValueError("invalid ELF program header table")
    memory = zero = previous_end = 0
    for kind, _, at, va, _, size, span, _ in PROGRAM_HEADER.iter_unpack(
        raw[offset:end]
    ):
        if kind != 1:
            continue
        if size > span or at + size > len(raw) or va < previous_end:
            raise ValueError("invalid or overlapping ELF load segments")
        memory += span
        zero += span - size
        previous_end = va + span
    if not memory:
        raise ValueError("no ELF load segments")
    return {"elf_load_bytes": memory, "elf_zero_fill_bytes": zero}


def allocation(arch, binary, square, expected):
    result = subprocess.run(
        [f"qemu-{arch}-static", "-strace", binary],
        input=square,
        capture_output=True,
        timeout=10,
        check=True,
    )
    if result.stdout != expected:
        raise ValueError(f"incorrect allocation probe output for {arch}")
    # Require the current single-arena model. A second allocation would
    # invalidate the comparison even if the first request stayed unchanged.
    calls = re.findall(
        rb"^\d+ ((?:mmap\d*|mremap|munmap|brk)\(.*)$", result.stderr, re.MULTILINE
    )
    if len(calls) != 1:
        raise ValueError(f"unexpected allocation count for {arch}")
    request = re.fullmatch(
        rb"mmap\(NULL,(\d+),PROT_READ\|PROT_WRITE,MAP_PRIVATE\|MAP_ANONYMOUS,-1,0\)"
        rb" = 0x[0-9a-fA-F]+",
        calls[0],
    )
    if not request:
        raise ValueError(f"unexpected guest mmap for {arch}")
    return int(request[1])


def measure():
    corpus = json.loads(packets())
    frames = json.loads((HERE / "frames.json").read_bytes())["cases"]
    square = bytes.fromhex(corpus["inputs"]["square"])
    expected = bytes.fromhex(frames["square"]["rgba"])
    hashes = {
        "paint": frames["mark"]["rgba_sha256"],
        "transforms": frames["transforms"]["rgba_sha256"],
        **{k: corpus[k]["demo"][1] for k in ("blur", "images", "backdrop")},
    }
    demos = {name: (ROOT / "docs" / f"{name}.krs").read_bytes() for name in hashes}
    compiler = digest(COMPILER.read_bytes())
    profiles = {}
    for name in ("standard", "compact"):
        source, capacity = renderer(compact=name == "compact")
        builds = {}
        with TemporaryDirectory() as tmp:
            for arch, prefix in TARGETS:
                binary = Path(tmp) / arch
                build(source, arch, binary)
                raw = binary.read_bytes()
                arena = allocation(arch, binary, square, expected)
                for demo, packet in demos.items():
                    rgba = check([*prefix, binary], demo, packet)
                    if digest(rgba) != hashes[demo]:
                        raise ValueError(f"incorrect {demo} pixels for {name} {arch}")
                builds[arch] = {
                    **load_bytes(raw, arch),
                    "elf_bytes": len(raw),
                    "elf_sha256": digest(raw),
                    "guest_mmap_request_bytes": arena,
                    "replay": "emulated" if prefix else "native",
                }
        profiles[name] = {
            "source_sha256": digest(source.encode()),
            "maximum_rgba_bytes": capacity,
            "builds": builds,
        }
    if compiler != digest(COMPILER.read_bytes()):
        raise ValueError("compiler changed during measurement")
    return {
        "scope": "Linux ELF PT_LOAD sizes and one guest mmap request before page rounding. RSS unmeasured.",
        "compiler_sha256": compiler,
        "probe": "square under QEMU user mode",
        "verified_rgba_sha256": hashes,
        "profiles": profiles,
    }


if __name__ == "__main__":
    print(json.dumps(measure(), indent=2))
