"""Check current pure Linux entry code and reconstruct its published x86 predecessor."""
from evaluation.builds.runner import crc32c
from tools import lean_replay


def earlier(image):
    current = bytes.fromhex(
        "b8ffffffff0fbae11473334819feeb10f2480f38f14437f1f2480f38f14437f9"
        "4883c61073ea4883ee0f740bf20f38f0043748ffc675f54889fef7d0eb23")
    recorded = bytes.fromhex(
        "0fbae1147333b8ffffffff4889f94829f148c1e903740ff2480f38f1064883c6"
        "0848ffc975f14839fe730af20f38f00648ffc6ebf1f7d0eb28b8ffffffff")
    start = int.from_bytes(image[24:32], "little") + 23
    end = start + len(current)
    if image.count(current) != 1 or image[start:end] != current or len(current) != len(recorded):
        raise AssertionError("unexpected x86 verification code")
    if crc32c(image[:-4]) != int.from_bytes(image[-4:], "little"):
        raise AssertionError("invalid seal in the current build")
    data = image[:start] + recorded + image[end:-4]
    return data + crc32c(data).to_bytes(4, "little")


def check_blocks(work, images):
    lean_replay.prepare(work, ("BridgeCRC", "StreamCRC", "Checksum", "LinuxEntry", "WordProof",
                               "WordReplay", "LinuxSeal"))
    lines = ["import LinuxSeal", "open LinuxSeal"]
    for version, image in (("x86", images["x86_64"]), ("oldX86", earlier(images["x86_64"])),
                           ("arm", images["aarch64"])):
        entry = int.from_bytes(image[24:32], "little")
        data, stored = image[:-4], int.from_bytes(image[-4:], "little")
        stub = data[entry:]
        block = stub[:88] + stub[340:352] if version == "arm" else stub[:136]
        lines.append(f"example : expected {entry} .{version} = {list(block)} := by decide +kernel")
        # Evaluate the complete payload including the variable addresses.
        # Encode short little-endian limbs to keep the syntax tree shallow.
        parts = ["0x" + data[i:i+64][::-1].hex() for i in range(0, len(data), 64)]
        lines.append(f"def bytes{version} : List Nat := "
                     f"([{', '.join(parts)}].flatMap (Kern.WordReplay.le 64)).take {len(data)}")
        lines.append(f"#guard linked .{version} {entry} bytes{version}")
        lines.append(f"#guard checksum bytes{version} == {stored}")
        # Change just the instruction computing the end pointer.
        bad = bytearray(block)
        bad[8 if version == "arm" else 10] ^= 0x20 if version == "arm" else 1
        lines.append(f"example : expected {entry} .{version} ≠ {list(bad)} := by decide +kernel")
    names = ["LinuxSeal." + name for name in ("startup", "sealed", "unique", "damaged")]
    lines.extend(f"#print axioms {name}" for name in names)
    lean_replay.verify(work, "\n".join(lines), names)
