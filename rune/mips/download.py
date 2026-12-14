"""Collect six tested native mip reducers into one offline archive."""

import argparse
import json
import re
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from native.stream.build import CPUS, HEADER, TARGETS
from rune.paint.replay import embedded

from .build import COMPACT, source
from .capture import HERE, REFERENCE, REVISION
from .kits import fixture
from .replay import digest, rejects


def shared():
    return {
        "mips.kn": source(COMPACT).encode(),
        "sources.rgba": fixture(),
        "LICENSE": (HERE.parent / "LICENSE").read_bytes(),
        "reference.json": REFERENCE.read_bytes(),
        "protocol.py": (HERE / "protocol.py").read_bytes(),
        "replay.py": (HERE / "replay.py").read_bytes(),
    }


def expected():
    cases = json.loads(REFERENCE.read_bytes())["cases"].values()
    levels = [level for case in cases for level in case["levels"]]
    return {
        "images": len(cases),
        "levels": len(levels),
        "pixels": sum(m["width"] * m["height"] for m in levels),
        "selections": sum(len(case["selections"]) for case in cases),
        "rejected": sum(1 for _ in rejects(COMPACT)),
    }


def verify(report, files):
    if (
        report["upstream"] != REVISION
        or not re.fullmatch("[0-9a-f]{40}", report["revision"])
        or not re.fullmatch(
            r"https://github\.com/ParkerrDev/kern/actions/runs/[0-9]+", report["url"]
        )
    ):
        raise ValueError("invalid workflow or revision")
    rows = {row["target"]: row for row in report["results"]}
    if rows.keys() != TARGETS.keys() or len(rows) != len(report["results"]):
        raise ValueError("expected one receipt per desktop target")
    common = shared()
    if any(files[name] != data for name, data in common.items()):
        raise ValueError("source, reference or input mismatch")
    names = set(common)
    hashes = {k: digest(v) for k, v in common.items()}
    modules = {}
    counts = expected()
    for target, (cpu, system) in TARGETS.items():
        row = rows[target]
        machine = row["machine"].lower()
        if {"arm64": "aarch64", "amd64": "x86_64"}.get(
            machine, machine
        ) != cpu or not row["system"]:
            raise ValueError(f"invalid native CPU for {target}")
        exe = "mips.exe" if system == "windows" else "mips"
        binary, metadata = f"{target}/{exe}", f"{target}/kit.json"
        names.update((binary, metadata))
        image = files[binary]
        module = embedded(image, row["module_sha256"])
        if (
            HEADER.unpack_from(module)[1] != CPUS[cpu]
            or modules.setdefault(cpu, module) != module
        ):
            raise ValueError(f"wrong module for {target}")
        kit = {
            "files": {**hashes, exe: digest(image)},
            "target": target,
            "module_sha256": digest(module),
        }
        if json.loads(files[metadata]) != kit:
            raise ValueError(f"kit differs from receipt for {target}")
        facts = dict(
            kit, **counts, execution="native", bytes=len(image), revision=REVISION
        )
        if any(row[k] != v or type(row[k]) is not type(v) for k, v in facts.items()):
            raise ValueError(f"receipt mismatch for {target}")
    if names != files.keys():
        raise ValueError("unexpected file in mip archive")


def package(folder, receipts, output):
    shared_files = shared()
    files = shared_files.copy()
    for target, (_, system) in TARGETS.items():
        kit = folder / target
        if any((kit / f).read_bytes() != v for f, v in shared_files.items()):
            raise ValueError(f"changed common files for {target}")
        for name in ("kit.json", "mips.exe" if system == "windows" else "mips"):
            files[f"{target}/{name}"] = (kit / name).read_bytes()
    verify(json.loads(receipts.read_bytes()), files)
    output.parent.mkdir(exist_ok=True, parents=True)
    with ZipFile(output, "x") as archive:
        for name, data in sorted(files.items()):
            info = ZipInfo(name)
            info.create_system = 3
            info.external_attr = (
                0o100755 if name.endswith("/mips") else 0o100644
            ) << 16
            archive.writestr(info, data, compress_type=ZIP_DEFLATED, compresslevel=9)
    output.with_suffix(".sha256").write_text(
        f"{digest(output.read_bytes())}  {output.name}\n"
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("kits", type=Path)
    cli.add_argument("receipts", type=Path)
    cli.add_argument("archive", type=Path)
    args = cli.parse_args()
    package(args.kits, args.receipts, args.archive)
