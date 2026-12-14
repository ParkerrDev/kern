"""Package the six native Rune paint replays for download."""

import argparse
import json
import re
from hashlib import sha256
from math import prod
from pathlib import Path
from struct import unpack_from
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from native.stream.build import CPUS, HEADER, TARGETS
from rune.paint.build import HERE, unit
from rune.paint.capture import REVISION
from rune.paint.kits import packets
from rune.paint.replay import COUNTS, embedded


def digest(data):
    return sha256(data).hexdigest()


def receipts(path):
    report = json.loads(path.read_bytes())
    if (
        report["upstream"] != REVISION
        or not re.fullmatch(r"[0-9a-f]{40}", report["revision"])
        or not re.fullmatch(
            r"https://github\.com/ParkerrDev/kern/actions/runs/[0-9]+", report["url"]
        )
    ):
        raise ValueError("unexpected paint replay revision or workflow")
    rows = {row["target"]: row for row in report["results"]}
    if rows.keys() != TARGETS.keys() or len(rows) != len(report["results"]):
        raise ValueError("expected one paint receipt per target")
    return report, rows


def verify(folder, row, common, pixels, modules):
    target = folder.name
    cpu, system = TARGETS[target]
    machine = row["machine"].lower()
    if (
        {"amd64": "x86_64", "arm64": "aarch64"}.get(machine, machine) != cpu
        or not row["system"]
        or row["execution"] != "native"
    ):
        raise ValueError(f"expected a native replay on {target}")

    suffix = ".exe" if system == "windows" else ""
    binary, control = "paint" + suffix, "paint-crc" + suffix
    image = (folder / binary).read_bytes()
    bad = (folder / control).read_bytes()
    metadata = (folder / "kit.json").read_bytes()
    kit = json.loads(metadata)
    for name, content in common.items():
        if (folder / name).read_bytes() != content:
            raise ValueError(f"{target} differs from checkout in {name}")
    hashes = {name: digest(data) for name, data in common.items()}
    hashes.update({binary: digest(image), control: digest(bad)})
    if (
        kit["target"] != target
        or kit["revision"] != REVISION
        or kit["inputs"] != hashes
    ):
        raise ValueError(f"changed paint kit for {target}")

    frames, clips, invalid = COUNTS
    corpus = json.loads(common["packets.json"])
    expected = {
        "image_last_texel": "e902e2d2",
        "revision": REVISION,
        "bytes": len(image),
        "image_sha256": hashes[binary],
        "control_sha256": hashes[control],
        "module_sha256": kit["module_sha256"],
        "kit_sha256": digest(metadata),
        "fixture_sha256": hashes["frames.json"],
        "source_sha256": hashes["paint.kn"],
        "packets_sha256": hashes["packets.json"],
        "frames": frames,
        "pixels": pixels,
        "device_clips": clips,
        "malformed": invalid,
        "crc_rejections": 1,
    }
    for prefix, batch in (
        ("blur", corpus["blur"]),
        ("image", corpus["images"]),
        ("backdrop", corpus["backdrop"]),
    ):
        expected[f"{prefix}_frames"] = len(batch["checks"])
        expected[f"{prefix}_pixels"] = sum(
            prod(unpack_from("<II", bytes.fromhex(data), 4))
            for data, _ in batch["checks"].values()
        )
        expected[f"{prefix}_device_clips"] = len(batch["checks"])
        expected[f"{prefix}_rejections"] = len(batch["invalid"])
        expected[f"{prefix}_demo_sha256"] = batch["demo"][1]
    for field, value in expected.items():
        if row[field] != value or type(row[field]) is not type(value):
            raise ValueError(f"{target} receipt mismatch in {field}")
    module = embedded(image, kit["module_sha256"])
    if HEADER.unpack_from(module)[1] != CPUS[cpu] or module != modules.setdefault(
        cpu, module
    ):
        raise ValueError(f"inconsistent {cpu} module for {target}")
    damaged = bytearray(module)
    damaged[8] ^= 1
    if bad.count(damaged) != 1:
        raise ValueError(f"changed CRC control for {target}")
    return binary, image


def readme(target, report, frames):
    system = TARGETS[target][1]
    shell = "Command Prompt" if system == "windows" else "a terminal"
    command = "paint.exe" if system == "windows" else "./paint"
    names = " ".join(f"{name}.rgba" for name in frames)
    check = {
        "linux": f"sha256sum {names}",
        "macos": f"shasum -a 256 {names}",
        "windows": "\n".join(
            f"certutil -hashfile {name}.rgba SHA256" for name in frames
        ),
    }[system]
    commands = "\n".join(f"{command} < {name}.krs > {name}.rgba" for name in frames)
    checksums = "\n".join(f"{value}  {name}.rgba" for name, value in frames.items())
    return f"""Rune paint for {target}

Open {shell} in this folder and render all {len(frames)} scenes.

{commands}
{check}

Each file contains 720 by 256 raw RGBA8 pixels in row order (737280 bytes).
Compare the SHA-256 hashes with these expected values.

{checksums}

Kern {report["revision"]}
Rune {REVISION}
{report["url"]}
""".encode("ascii")


def archive(path, files, binary):
    with ZipFile(path, "w") as output:
        for name, data in sorted(files.items()):
            entry = ZipInfo(f"{path.stem}/{name}")
            entry.create_system = 3
            entry.external_attr = (0o100755 if name == binary else 0o100644) << 16
            output.writestr(entry, data, compress_type=ZIP_DEFLATED, compresslevel=9)
    return f"{digest(path.read_bytes())}  {path.name}\n"


def publish(kits, receipt, output):
    report, rows = receipts(receipt)
    common = {
        "paint.kn": unit().encode(),
        "LICENSE": (HERE.parent / "LICENSE").read_bytes(),
        "frames.json": (HERE / "frames.json").read_bytes(),
        "replay.py": (HERE / "replay.py").read_bytes(),
        "packets.json": packets().encode(),
    }
    cases = json.loads(common["frames.json"])["cases"]
    corpus = json.loads(common["packets.json"])
    inputs = corpus["inputs"]
    frames = {
        "paint": cases["mark"]["rgba_sha256"],
        "transforms": cases["transforms"]["rgba_sha256"],
        "blur": corpus["blur"]["demo"][1],
        "images": corpus["images"]["demo"][1],
        "backdrop": corpus["backdrop"]["demo"][1],
    }
    pixels = sum(
        prod(unpack_from("<II", bytes.fromhex(data), 4)) for data in inputs.values()
    )
    files = {
        "paint.kn": common["paint.kn"],
        "LICENSE": common["LICENSE"],
        "paint.krs": bytes.fromhex(inputs["mark"]),
        "transforms.krs": bytes.fromhex(inputs["transforms"]),
        "blur.krs": bytes.fromhex(corpus["blur"]["demo"][0]),
        "images.krs": bytes.fromhex(corpus["images"]["demo"][0]),
        "backdrop.krs": bytes.fromhex(corpus["backdrop"]["demo"][0]),
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as tmp:
        stage = Path(tmp) / "downloads"
        stage.mkdir()
        modules = {}
        sums = []
        for target in sorted(rows):
            binary, image = verify(kits / target, rows[target], common, pixels, modules)
            contents = {
                **files,
                binary: image,
                "README.txt": readme(target, report, frames),
            }
            sums.append(archive(stage / f"paint-{target}.zip", contents, binary))
        (stage / "SHA256SUMS").write_bytes("".join(sums).encode("ascii"))
        stage.rename(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kits", type=Path)
    parser.add_argument("receipts", type=Path)
    parser.add_argument("-o", "--output", required=True, type=Path)
    args = parser.parse_args()
    publish(args.kits, args.receipts, args.output)
