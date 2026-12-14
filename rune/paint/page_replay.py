"""Verify full and compact paged Paint programs without a compiler or checkout."""

import argparse
import json
import platform
import struct
import sys
from hashlib import sha256
from pathlib import Path

if __package__:
    from .replay import check, embedded
else:
    from replay import check, embedded

HERE = Path(__file__).resolve().parent
PROGRAMS = ("paint", "paint-small")


def programs(system):
    if system == "linux":
        return (*PROGRAMS, "paint-direct", "paint-small-direct")
    return PROGRAMS


def digest(data):
    return sha256(data).hexdigest()


def sample(w, h, page):
    # One opaque image draw at the final texel. The packed clip has no offsets.
    values = [0] * 28
    values[2] = values[3] = values[11] = values[26] = values[27] = 1
    values[16:20] = [page, 7, 4, 0]
    values[20:24] = [w - 1, h - 1, 1, 1]
    return struct.pack("<28f4I", *values, 0, 0, 0, 0)


def packet(sizes, records):
    header = struct.pack(
        "<4s5I4fBI", b"KRS6", 1, 1, len(records), 1, 1, 0, 0, 0, 0, 0, len(sizes)
    )
    data = bytearray(header)
    for index, (w, h) in enumerate(sizes):
        data.extend(struct.pack("<II", w, h))
        data.extend(bytes(4 * w * h - 4))
        data.extend((31 + index, 7, 201, 255))
    data.extend(b"".join(records))
    return data


def invalid(compact):
    count, side = (4, 512) if compact else (10, 2048)
    base = packet([(2, 2), (1, 1)], [sample(1, 1, 1)])
    for end in (41, 44, 49, 65, 72, 79, 80, len(base) - 1):
        yield f"short {end}", base[:end]
    yield "trailing", base + b"\x00"
    yield "no pages", packet([], [])
    yield "too many", packet([(1, 1)] * (count + 1), [])
    for w, h in ((side + 1, 1), (1, side + 1)):
        yield f"outside {w}x{h}", packet([(w, h)], [])
    for dims in ((0, 0), (0, 1), (1, 0), (0xFFFFFFFF, 0xFFFFFFFF)):
        yield (
            f"dimensions {dims}",
            packet([(1, 1)], [])[:45] + struct.pack("<II", *dims),
        )
    for page in (-1, 0.5, 2, float("nan"), float("inf")):
        yield f"page {page}", packet([(2, 2), (1, 1)], [sample(1, 1, page)])
    for w, h in ((2, 1), (1, 2)):
        yield f"local slot {w}x{h}", packet([(2, 2), (1, 1)], [sample(w, h, 1)])
    yield "bad after valid", packet([(1, 1)], [sample(1, 1, 0), sample(1, 1, 1)])
    if not compact:
        yield (
            "one pixel beyond budget",
            packet([(2048, 2048)] * 2 + [(2048, 1024), (1, 1)], []),
        )


def limits(compact):
    count, side = (4, 512) if compact else (10, 2048)
    sizes = [(512, 512)] * 4 if compact else [(2048, 2048)] * 2 + [(1024, 2048)]
    for name, dims in (
        ("max pages", [(1, 1)] * count),
        ("max side", [(side, 1), (1, side)]),
        ("max bytes", sizes),
    ):
        index = len(dims) - 1
        yield (
            name,
            packet(dims, [sample(*dims[-1], index)]),
            bytes([31 + index, 7, 201, 255]),
        )


def run(command, corpus, compact):
    stats = {"frames": 0, "pixels": 0, "rejected": 0, "limits": 0}
    for name, row in corpus.items():
        for variant, tag in (("cpu", b"KRS6"), ("device", b"KRI5")):
            data = bytes.fromhex(row[variant])
            w, h = struct.unpack_from("<II", data, 4)
            rgba = check(command, name, data)
            if (
                data[:4] != tag
                or len(rgba) != 4 * w * h
                or digest(rgba) != row["sha256"]
            ):
                raise AssertionError((name, variant, "unexpected paged output"))
        stats["frames"] += 1
        stats["pixels"] += w * h
    for name, data, expected in limits(compact):
        if check(command, name, data) != expected:
            raise AssertionError((name, "wrong last texel"))
        stats["limits"] += 1
    for name, data in invalid(compact):
        check(command, name, data, 64)
        stats["rejected"] += 1
    return stats


def replay(root, qemu):
    machine = platform.machine().lower()
    cpu = {"amd64": "x86_64", "arm64": "aarch64"}.get(machine, machine)
    system = {"win32": "windows", "darwin": "macos", "linux": "linux"}[sys.platform]
    if qemu:
        if (cpu, system) != ("x86_64", "linux"):
            raise ValueError("expected x86-64 Linux for QEMU")
        cpu = "aarch64"
    target = f"{cpu}-{system}"
    folder = root / target
    meta = json.loads((folder / "kit.json").read_bytes())
    if meta["target"] != target:
        raise ValueError("incorrect kit target")
    suffix = ".exe" if system == "windows" else ""
    files = {
        name: root / name
        for name in (
            "page_replay.py",
            "replay.py",
            "pages.json",
            "LICENSE",
            "paint.kn",
            "paint-small.kn",
        )
    }
    for name in programs(system):
        files[name + suffix] = folder / (name + suffix)
    if {name: digest(file.read_bytes()) for name, file in files.items()} != meta[
        "files"
    ]:
        raise ValueError("changed Paint page kit")
    packets = json.loads(files["pages.json"].read_bytes())
    results = {}
    for name in programs(system):
        program = files[name + suffix]
        if name in PROGRAMS:
            module = embedded(program.read_bytes(), meta["modules"][name])
            if (
                struct.unpack_from("<I", module, 4)[0]
                != {"x86_64": 62, "aarch64": 183}[cpu]
            ):
                raise ValueError("unexpected module architecture")
        cmd = ["qemu-aarch64-static", program] if qemu else [program]
        results[name] = run(cmd, packets, name.startswith("paint-small"))
    return dict(
        meta,
        execution="qemu" if qemu else "native",
        machine=machine,
        system=platform.release(),
        results=results,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--qemu", action="store_true")
    parser.add_argument("--receipt", type=Path)
    args = parser.parse_args()
    output = json.dumps(replay(HERE, args.qemu), sort_keys=True)
    if args.receipt:
        args.receipt.write_text(output + "\n", encoding="utf-8")
    print(output)
