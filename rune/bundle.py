"""Bind desktop downloads to their native replay reports."""

import re
from hashlib import sha256
from struct import unpack_from
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from native.stream.build import CPUS, TARGETS


def digest(data):
    return sha256(data).hexdigest()


def receipts(report, revision):
    if (
        report["upstream"] != revision
        or not re.fullmatch("[0-9a-f]{40}", report["revision"])
        or not re.fullmatch(
            r"https://github\.com/ParkerrDev/kern/actions/runs/[0-9]+", report["url"]
        )
    ):
        raise ValueError("invalid workflow or revision")
    rows = {row["target"]: row for row in report["results"]}
    if rows.keys() != TARGETS.keys() or len(rows) != len(report["results"]):
        raise ValueError("expected one receipt per desktop target")
    for target, (cpu, _) in TARGETS.items():
        row = rows[target]
        machine = row["machine"].lower()
        if (
            {"arm64": "aarch64", "amd64": "x86_64"}.get(machine, machine) != cpu
            or not row["system"]
            or row["execution"] != "native"
            or row["revision"] != revision
        ):
            raise ValueError(f"expected a native replay for {target}")
    return rows


def check_target(image, target):
    cpu, system = TARGETS[target]
    if system == "linux":
        valid = (
            image[:6] == b"\x7fELF\x02\x01"
            and unpack_from("<H", image, 18)[0] == CPUS[cpu]
        )
    elif system == "windows":
        (offset,) = unpack_from("<I", image, 60)
        machine = 0x8664 if cpu == "x86_64" else 0xAA64
        valid = image[:2] == b"MZ" and unpack_from("<4sH", image, offset) == (
            b"PE\0\0",
            machine,
        )
    else:
        machine = 0x01000007 if cpu == "x86_64" else 0x0100000C
        valid = unpack_from("<II", image) == (0xFEEDFACF, machine)
    if not valid:
        raise ValueError(f"wrong executable format for {target}")


def write(output, files, programs):
    output.parent.mkdir(exist_ok=True, parents=True)
    with ZipFile(output, "x") as archive:
        for name, data in sorted(files.items()):
            info = ZipInfo(name)
            info.create_system = 3
            info.external_attr = (
                0o100755 if name.rsplit("/", 1)[-1] in programs else 0o100644
            ) << 16
            archive.writestr(info, data, compress_type=ZIP_DEFLATED, compresslevel=9)
    output.with_suffix(".sha256").write_text(
        f"{digest(output.read_bytes())}  {output.name}\n"
    )
