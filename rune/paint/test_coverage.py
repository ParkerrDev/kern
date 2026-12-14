"""Compare Rune CPU frames, coverage words and channel quantization on both ISAs."""

import hashlib
import json
import struct
import subprocess
import sys
from itertools import chain
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from forms import icon
from rune.harness import TARGETS
from rune.paint import srgb
from rune.paint.build import build, unit
from rune.paint.capture import HEIGHT, REVISION, WIDTH
from rune.paint.capture_coverage import scenes
from rune.paint.capture_outlines import outlines


def record(t):
    vertices = list(chain.from_iterable(t["points"]))
    opacity = t["opacity"]
    return struct.pack(
        "<28f4I",
        *t.get("rect", [0, 0, WIDTH, HEIGHT]),
        *vertices[:4],
        *t.get("rgb", [opacity] * 3),
        opacity,
        0,
        0,
        0,
        0,
        t["mask"],
        6,
        0,
        0,
        *vertices[4:],
        0,
        0,
        *t.get("clip", [0, 0, WIDTH, HEIGHT]),
        0,
        0,
        0,
        0,
    )


def execute(cmd, data, expected, label, status=0, *, timeout=10):
    result = subprocess.run(
        cmd, input=data, capture_output=True, check=False, timeout=timeout
    )
    if result.returncode != status or result.stderr:
        raise AssertionError((cmd, label, result.returncode, result.stderr))
    if result.stdout != expected:
        diff = next(
            (i for i, (a, b) in enumerate(zip(result.stdout, expected)) if a != b),
            min(len(result.stdout), len(expected)),
        )
        raise AssertionError(
            (
                cmd,
                label,
                diff,
                result.stdout[diff : diff + 8],
                expected[diff : diff + 8],
            )
        )


def bad_inputs(packet):
    for n in (0, 1, 11, 12, 13, len(packet) - 1):
        yield packet[:n]
    yield packet + b"x"
    for width, height, count in [
        (0, 5, 0),
        (9, 4097, 0),
        (1, 1, 65537),
        (4096, 4096, 5),
    ]:
        yield struct.pack("<III", width, height, count)
    for word, bits in [(28, 0x7C00), (29, 0xFC000000), (30, 0x80)]:
        damaged = bytearray(packet)
        struct.pack_into("<I", damaged, 12 + 4 * word, bits)
        yield damaged
    # An invalid second instance must never publish the valid first frame.
    for field, invalid in [
        (0, float("inf")),
        (2, -1),
        (4, float("nan")),
        (21, 1000001),
        (8, -0.25),
        (11, 0.5),
        (12, 0.5),
        (15, 1.25),
        (18, -1),
        (16, 2.5),
        (16, 8),
        (17, 7),
        (28, 1),
        (31, 1),
        (28, float("inf")),
        (31, 16777216),
    ]:
        second = bytearray(packet[12:])
        struct.pack_into("<f", second, 4 * field, invalid)
        yield struct.pack("<III", WIDTH, HEIGHT, 2) + packet[12:] + second


def frames(cmd, cases):
    for case in cases:
        layers = case["triangles"]
        payload = struct.pack("<III", WIDTH, HEIGHT, len(layers)) + b"".join(
            map(record, layers)
        )
        execute(cmd, payload, bytes.fromhex(case["rgba"]), case["name"])
    execute(cmd, struct.pack("<III", 2, 3, 0), bytes(24), "transparent")
    sample = struct.pack("<III", WIDTH, HEIGHT, 1) + record(cases[0]["triangles"][0])
    for i, bad in enumerate(bad_inputs(sample)):
        execute(cmd, bad, b"", f"invalid {i}", 64)


def probe(body, size, statements):
    return f"""
task {{
  buf src[{size}];
  buf dst[4];
  {body}
  proc value(i):f32 {{return from_bits32(u64(load32(src,i)));}}
  proc main(){{
    while 1==1 {{
      var n=0;
      while n<len(src) {{
        let got=read(0,src,n,len(src)-n);
        if got==0 {{if n>0 {{return 64;}} return 0;}}
        n=n+got;
      }}
      {statements}
      write(1,dst,0,4);
    }}
    return 0;
  }}
}}"""


def raw_coverage(cases):
    data, expected = bytearray(), bytearray()
    for case in cases:
        if "coverage" not in case:
            continue
        (t,) = case["triangles"]
        for n, bits in enumerate(case["coverage"]):
            y, x = divmod(n, WIDTH)
            data.extend(
                struct.pack(
                    "<8fI",
                    x + 0.5,
                    y + 0.5,
                    *chain.from_iterable(t["points"]),
                    t["mask"],
                )
            )
            expected.extend(struct.pack("<I", bits))
    text = probe(
        (HERE / "coverage.kn").read_text(),
        36,
        """
        let v=coverage(value(0),value(4),value(8),value(12),value(16),value(20),
                       value(24),value(28),load32(src,32));
        store32(dst,0,i64(to_bits(v)));""",
    )
    return text, data, expected


def channels():
    text = (HERE / "srgb.kn").read_text()
    if text != srgb.generate():
        raise AssertionError("sRGB table differs from generator")
    body = (HERE / "transfer.kn").read_text() + (HERE / "alpha.kn").read_text()
    text += probe(
        body,
        8,
        """
        if load32(src,4)==0 {
          store32(dst,0,i64(to_bits(decode(load32(src,0)))));
        } else {
          store32(dst,0,encode(value(0))+256*alpha_byte(value(0)));
        }""",
    )
    data, expected = bytearray(), bytearray()
    for channel in range(256):
        data.extend(struct.pack("<II", channel, 0))
        expected.extend(struct.pack("<f", srgb.decode(channel)))
    for channel in range(1, 256):
        for boundary in (srgb.threshold(channel), srgb.bits((channel - 0.5) / 255)):
            for delta in (-1, 0, 1):
                bits = boundary + delta
                v = srgb.value(bits)
                data.extend(struct.pack("<II", bits, 1))
                expected.extend(
                    bytes([srgb.encode(v), int(srgb.f(255 * v) + 0.5), 0, 0])
                )
    return text, data, expected


def silhouettes(arch, path, cmd):
    fixture = json.loads((HERE / "outlines.json").read_text())
    hashes = {}
    for name, shape in outlines():
        text = "icon outline {" + icon.encode(shape) + "}"
        build(unit(text), arch, path)
        result = subprocess.run(
            cmd, input=b"", capture_output=True, check=True, timeout=10
        )
        if result.stderr or len(result.stdout) != 4 * shape.width * shape.height:
            raise AssertionError((arch, name, result.stderr, len(result.stdout)))
        hashes[name] = hashlib.sha256(result.stdout).hexdigest()
    if fixture != {"revision": REVISION, "sha256": hashes}:
        raise AssertionError((arch, "outline mismatch", hashes))
    print(f"{arch} {len(hashes)} polygon silhouettes matched")


def test_coverage():
    for bad in (
        "icon outline{fO4 4 2}",
        "icon other{fP0 0 1 0 0 1}",
        (HERE / "arrow.kn").read_text() + "task {}",
    ):
        try:
            unit(bad)
        except ValueError:
            continue
        raise AssertionError(("invalid outline compiled", bad))
    fixture = json.loads((HERE / "coverage.json").read_text())
    if (fixture["revision"], fixture["width"], fixture["height"]) != (
        REVISION,
        WIDTH,
        HEIGHT,
    ):
        raise AssertionError("unexpected reference revision or dimensions")
    cases = fixture["cases"]
    inputs = [[c["name"], c["triangles"]] for c in cases]
    if inputs != json.loads(json.dumps(list(scenes()))):
        raise AssertionError("capture inputs changed")
    arrow = next(c for c in cases if c["name"] == "arrow")
    probes = {"coverage": raw_coverage(cases), "channel": channels()}
    for arch, runner in TARGETS:
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "render"
            cmd = [*runner, path]
            build(unit(), arch, path)
            frames(cmd, cases)
            build(unit((HERE / "arrow.kn").read_text()), arch, path)
            execute(cmd, b"", bytes.fromhex(arrow["rgba"]), "native outline")
            silhouettes(arch, path, cmd)
            for name, (text, data, expected) in probes.items():
                build(text, arch, path)
                execute(cmd, data, expected, name)
                print(f"{arch} {len(expected) // 4} {name} checks")
            print(f"{arch} {len(cases)} Rune frames and compiled outline matched")


if __name__ == "__main__":
    test_coverage()
