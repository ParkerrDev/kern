"""Replay a Rune paint kit without the compiler, a display or a source checkout."""

import argparse
import json
import platform
import struct
import subprocess
import sys
from hashlib import sha256
from pathlib import Path

COUNTS = (149, 138, 59)
BLUR_COUNTS = (15, 9)
IMAGE_COUNTS = (28, 34)
BACKDROP_COUNTS = (17, 23)


def embedded(image, expected):
    start = image.find(b"KSM1")
    while start >= 0:
        if start + 32 <= len(image):
            size = struct.unpack_from("<Q", image, start + 16)[0]
            if 40 < size <= len(image) - start:
                module = image[start : start + size]
                if sha256(module).hexdigest() == expected and image.count(module) == 1:
                    return module
        start = image.find(b"KSM1", start + 1)
    raise ValueError("missing or changed stream module")


def check(command, name, data, status=0):
    result = subprocess.run(
        command, input=data, capture_output=True, check=False, timeout=30
    )
    if result.returncode != status or result.stderr or (status and result.stdout):
        raise AssertionError(
            (command, name, result.returncode, len(result.stdout), result.stderr[:120])
        )
    return result.stdout


def replay_cases(command, kind, batch, tags, counts):
    checks, invalid = batch["checks"], batch["invalid"]
    if (len(checks), len(invalid)) != counts:
        raise ValueError(f"unexpected {kind} fixture counts")
    pixels = 0
    for name, (packet, expected) in checks.items():
        data = bytes.fromhex(packet)
        w, h = struct.unpack_from("<II", data, 4)
        pixels += w * h
        if data[:4] != tags[0]:
            raise ValueError(f"unexpected tag for {name}")
        if isinstance(expected, str):
            expected = [expected] * len(tags)
        for tag, digest in zip(tags, expected, strict=True):
            rgba = check(command, name, tag + data[4:])
            if len(rgba) != 4 * w * h or sha256(rgba).hexdigest() != digest:
                raise AssertionError(f"wrong {kind} pixels for {name} using {tag!r}")
    for i, packet in enumerate(invalid):
        check(command, f"invalid {kind} {i}", bytes.fromhex(packet), 64)
    packet, expected = batch["demo"]
    demo = check(command, f"{kind} demo", bytes.fromhex(packet))
    if len(demo) != 720 * 256 * 4 or sha256(demo).hexdigest() != expected:
        raise AssertionError(f"wrong {kind} demo pixels")
    return {
        f"{kind}_frames": len(checks),
        f"{kind}_pixels": pixels,
        f"{kind}_device_clips": len(checks),
        f"{kind}_rejections": len(invalid),
        f"{kind}_demo_sha256": expected,
    }


def replay_blur(command, blur):
    return replay_cases(command, "blur", blur, (b"KRS3", b"KRI2"), BLUR_COUNTS)


def replay_backdrop(command, backdrop):
    return replay_cases(
        command, "backdrop", backdrop, (b"KRS5", b"KRI4"), BACKDROP_COUNTS
    )


def replay_images(command, images):
    result = replay_cases(command, "image", images, (b"KRS4", b"KRI3"), IMAGE_COUNTS)
    # Expand a single-pixel case at replay time. Its source texel is the
    # last one in a full atlas and the packet exceeds the old 16 MiB limit.
    sample, expected = images["checks"]["image-last-texel"]
    frame = bytes.fromhex(sample)
    _, w, h, count, aw, ah = struct.unpack_from("<4s5I", frame)
    if (w, h, count) != (1, 1, 1):
        raise ValueError("expected a single-pixel image")
    offset = 40 + aw * ah
    record = bytearray(frame[-128:])
    struct.pack_into("<2f", record, 80, 2047, 2047)
    source = frame[-132:-128]
    header = frame[:offset] + struct.pack("<II", 2048, 2048)
    packet = header + bytes((1 << 24) - 4) + source + record
    last = check(command, "last atlas texel", packet)
    if len(last) != 4 or sha256(last).hexdigest() != expected:
        raise AssertionError("wrong last atlas texel")
    result["image_last_texel"] = last.hex()
    return result


def replay(root, qemu=False):
    machine = platform.machine().lower()
    cpu = {"amd64": "x86_64", "arm64": "aarch64"}.get(machine, machine)
    system = {"darwin": "macos", "linux": "linux", "win32": "windows"}[sys.platform]
    prefix = []
    if qemu:
        if (cpu, system) != ("x86_64", "linux"):
            raise ValueError("QEMU replay requires x86-64 Linux")
        prefix = ["qemu-aarch64-static"]
        cpu = "aarch64"
    metadata = (root / "kit.json").read_bytes()
    kit = json.loads(metadata)
    target = f"{cpu}-{system}"
    if kit["target"] != target:
        raise ValueError(f"expected {target}, found {kit['target']}")
    suffix = ".exe" if system == "windows" else ""
    binary = root / ("paint" + suffix)
    control = root / ("paint-crc" + suffix)
    hashes = kit["inputs"]
    files = [
        binary.name,
        control.name,
        "paint.kn",
        "frames.json",
        "packets.json",
        "replay.py",
        "LICENSE",
    ]
    if set(files) != hashes.keys():
        raise ValueError("unexpected kit contents")
    for name in files:
        if sha256((root / name).read_bytes()).hexdigest() != hashes[name]:
            raise ValueError(f"changed input {name}")
    image = binary.read_bytes()
    module = bytearray(embedded(image, kit["module_sha256"]))
    module[8] ^= 1
    if control.read_bytes().count(module) != 1:
        raise ValueError("CRC control is missing its one-bit change")

    fixture = json.loads((root / "frames.json").read_bytes())
    packets = json.loads((root / "packets.json").read_bytes())
    inputs, clips, invalid = packets["inputs"], packets["clips"], packets["invalid"]
    if (
        fixture["revision"] != kit["revision"]
        or inputs.keys() != fixture["cases"].keys()
    ):
        raise ValueError("fixture revision or case names changed")
    if (len(inputs), len(clips), len(invalid)) != COUNTS or len(
        set(clips) & inputs.keys()
    ) != len(clips):
        raise ValueError("unexpected case counts")
    command = [*prefix, binary]
    pixels = 0
    for name, expected in fixture["cases"].items():
        data = bytes.fromhex(inputs[name])
        if sha256(data).hexdigest() != expected["input_sha256"]:
            raise ValueError(f"changed packet {name}")
        width, height = struct.unpack_from("<II", data, 4)
        rgba = check(command, name, data)
        if len(rgba) != 4 * width * height:
            raise AssertionError(f"wrong output length for {name}")
        pixels += width * height
        if "rgba" in expected:
            if rgba != bytes.fromhex(expected["rgba"]):
                raise AssertionError(f"pixel mismatch in {name}")
        elif sha256(rgba).hexdigest() != expected["rgba_sha256"]:
            raise AssertionError(f"frame digest mismatch in {name}")
        if (
            name in clips
            and check(command, "device " + name, b"KRI1" + data[4:]) != rgba
        ):
            raise AssertionError(f"device clip mismatch in {name}")
    for i, packet in enumerate(invalid):
        check(command, f"malformed input {i}", bytes.fromhex(packet), 64)
    check([*prefix, control], "CRC", bytes.fromhex(inputs["square"]), 65)
    return {
        **replay_blur(command, packets["blur"]),
        **replay_images(command, packets["images"]),
        **replay_backdrop(command, packets["backdrop"]),
        "target": target,
        "execution": "qemu" if qemu else "native",
        "machine": machine,
        "system": platform.release(),
        "revision": kit["revision"],
        "bytes": len(image),
        "image_sha256": hashes[binary.name],
        "module_sha256": kit["module_sha256"],
        "control_sha256": hashes[control.name],
        "fixture_sha256": hashes["frames.json"],
        "source_sha256": hashes["paint.kn"],
        "packets_sha256": hashes["packets.json"],
        "kit_sha256": sha256(metadata).hexdigest(),
        "frames": len(inputs),
        "pixels": pixels,
        "device_clips": len(clips),
        "malformed": len(invalid),
        "crc_rejections": 1,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--qemu", action="store_true", help="run the ARM64 Linux kit on x86-64 Linux"
    )
    parser.add_argument(
        "--receipt", type=Path, help="also write the JSON receipt to this file"
    )
    args = parser.parse_args()
    receipt = json.dumps(
        replay(Path(__file__).resolve().parent, args.qemu), sort_keys=True
    )
    if args.receipt:
        args.receipt.write_text(receipt + "\n", encoding="utf-8")
    print(receipt)
