"""Run an offline Rune mip corpus against a single native executable."""

import argparse
import json
import platform
import subprocess
import sys
from hashlib import sha256
from pathlib import Path

if __package__:
    from .protocol import REQUEST, levels, pack
else:
    from protocol import REQUEST, levels, pack

HERE = Path(__file__).resolve().parent


def digest(data):
    return sha256(data).hexdigest()


def inputs(reference, sources):
    valid = set()
    for name, w, h, rgba in sources:
        spec = reference["cases"][name]
        if name in valid or (w, h, digest(rgba)) != (
            spec["width"],
            spec["height"],
            spec["input_sha256"],
        ):
            raise ValueError(f"changed source {name}")
        valid.add(name)
        yield name, pack(w, h, rgba), "all", spec["levels"], 0
        for i, choice in enumerate(spec["selections"]):
            mode = choice["filter"]
            packet = pack(w, h, rgba, mode, choice["drawn"], choice["limit"])
            index = choice["level"]
            mip = spec["levels"][index]
            if any(mip[k] != choice[k] for k in ("width", "height")):
                raise ValueError(f"invalid reference size for {name} at {index}")
            yield f"{name}/{i}", packet, mode, [mip], index
    if valid != reference["cases"].keys():
        raise ValueError("missing reference inputs")


def rejects(side):
    pixel = bytes([31, 0, 107, 128])
    good = pack(1, 1, pixel)
    yield "short header", good[: REQUEST.size - 1]
    yield "magic", b"KMP2" + good[4:]
    yield "short pixel", good[:-1]
    yield "trailing byte", good + bytes(1)
    for w, h in (
        (0, 1),
        (1, 0),
        (side + 1, 1),
        (1, side + 1),
        (0xFFFFFFFF, 0xFFFFFFFF),
    ):
        header = REQUEST.pack(b"KMP1", w, h, 0, 0, 0, 0)
        yield (
            f"dimensions {w}x{h}",
            header + pixel * (w * h if w * h <= side + 1 else 1),
        )
    for args in ((3, 0, 0, 0), (0, 1, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1)):
        yield f"selection {args}", REQUEST.pack(b"KMP1", 1, 1, *args) + pixel


def invoke(command, label, packet, status=0):
    run = subprocess.run(
        command, input=packet, capture_output=True, timeout=45, check=False
    )
    if run.returncode != status or run.stderr or (status and run.stdout):
        raise AssertionError((label, run.returncode, len(run.stdout), run.stderr[:160]))
    return run.stdout


def compare(command, reference, sources, side):
    stats = {"images": 0, "levels": 0, "pixels": 0, "selections": 0, "rejected": 0}
    for label, packet, mode, expected, first in inputs(reference, sources):
        _, w, h, *_ = REQUEST.unpack_from(packet)
        actual = levels(invoke(command, label, packet), w, h, mode)
        for i, (mip, row) in enumerate(zip(actual, expected, strict=True)):
            if (mip.index, mip.width, mip.height, digest(mip.pixels)) != (
                first + i,
                row["width"],
                row["height"],
                row["sha256"],
            ):
                raise AssertionError(
                    (
                        label,
                        i,
                        mip.index,
                        mip.width,
                        mip.height,
                        digest(mip.pixels),
                        row,
                    )
                )
        if mode == "all":
            stats["images"] += 1
            stats["levels"] += len(actual)
            stats["pixels"] += sum(m.width * m.height for m in actual)
        else:
            stats["selections"] += 1
    for label, packet in rejects(side):
        invoke(command, label, packet, 64)
        stats["rejected"] += 1
    return stats


def replay(root, qemu):
    machine = platform.machine().lower()
    cpu = {"amd64": "x86_64", "arm64": "aarch64"}.get(machine, machine)
    system = {"darwin": "macos", "win32": "windows", "linux": "linux"}[sys.platform]
    if qemu:
        if (cpu, system) != ("x86_64", "linux"):
            raise ValueError("QEMU replay requires x86-64 Linux")
        cpu = "aarch64"
    target = f"{cpu}-{system}"
    # The all-platform archive shares one copy of the reference inputs.
    folder = root if (root / "kit.json").is_file() else root / target
    meta = json.loads((folder / "kit.json").read_bytes())
    if meta["target"] != target:
        raise ValueError(f"expected {target}, got {meta['target']}")
    binary = folder / ("mips.exe" if system == "windows" else "mips")
    common = {
        "LICENSE",
        "mips.kn",
        "reference.json",
        "protocol.py",
        "replay.py",
        "sources.rgba",
    }
    files = {name: root / name for name in common}
    files[binary.name] = binary
    if {k: digest(v.read_bytes()) for k, v in files.items()} != meta["files"]:
        raise ValueError("changed mip kit")
    reference = json.loads((root / "reference.json").read_bytes())
    data = (root / "sources.rgba").read_bytes()
    pos = 0
    sources = []
    for name, spec in reference["cases"].items():
        w, h = spec["width"], spec["height"]
        end = pos + 4 * w * h
        sources.append((name, w, h, data[pos:end]))
        pos = end
    if pos != len(data):
        raise ValueError("changed mip sources")
    prefix = ["qemu-aarch64-static"] if qemu else []
    stats = compare([*prefix, binary], reference, sources, 1024)
    return dict(
        target=target,
        execution="qemu" if qemu else "native",
        machine=machine,
        system=platform.release(),
        revision=reference["revision"],
        files=meta["files"],
        module_sha256=meta["module_sha256"],
        bytes=binary.stat().st_size,
        **stats,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--qemu", action="store_true")
    parser.add_argument("--receipt", type=Path)
    args = parser.parse_args()
    row = json.dumps(replay(HERE, args.qemu), sort_keys=True)
    if args.receipt:
        args.receipt.write_text(row + "\n", encoding="utf-8")
    print(row)
