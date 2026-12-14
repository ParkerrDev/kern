"""Generate portable playback cases and pin observations from Rune's own scanner."""

import argparse
import json
import math
from base64 import b64encode
from hashlib import sha256
from pathlib import Path
from struct import pack as encode

from . import capture, gif_capture, protocol

HERE = Path(__file__).resolve().parent
REFERENCE = HERE / "timing.json"


def png_chunk(kind, body):
    # The timing scanner skips the CRC and the compressed image stream.
    return encode(">I", len(body)) + kind + body + bytes(4)


def durations():
    png = b"\x89PNG\r\n\x1a\n"
    for num, den in ((1, 0), (0, 1), (1, 100), (1, 99), (65535, 1), (333, 233)):
        png += png_chunk(b"fcTL", bytes(20) + encode(">HH", num, den) + bytes(2))
    yield "fractional", png + png_chunk(b"IEND", b"") + png_chunk(b"fcTL", bytes(26))
    webp = b"RIFF" + bytes(4) + b"WEBP"
    for i, ms in enumerate((0, 1, 10, 11, 256, 65536, 16777215)):
        body = bytes(12) + ms.to_bytes(3, "little") + b"\xff" + bytes(i)
        webp += b"ANMF" + encode("<I", len(body)) + body + bytes(i % 2)
    yield "odd-padding", webp + b"ANMF" + b"\xff" * 4
    gif = b"GIF87a" + bytes(7)
    for cs in (0, 1, 2, 65535):
        gif += (
            b"!\xf9\x04\0"
            + encode("<H", cs)
            + b"\0\0!\xfe\x01x\0,"
            + bytes(9)
            + b"\x02\0"
        )
    yield "delay-reset", gif + b"," + bytes(10) + b"\0;"


def files():
    yield from gif_capture.containers()
    for ext in ("png", "webp"):
        yield ext, (HERE / "fixtures" / f"three.{ext}").read_bytes()
    yield from durations()


def stamps(ends):
    period = ends[-1]
    points = [-1.0, 0.0, 2**52, 1.5e100]
    for start in (0.0, period):
        for end in ends:
            value = start + end
            points.extend(
                (math.nextafter(value, 0), value, math.nextafter(value, math.inf))
            )
    return tuple(points + list(reversed(points)))


def requests(boundaries):
    for name, data in files():
        for plays in (0, 1, 2, 2**32 - 1):
            yield f"{name}-{plays}", (data, plays, stamps(boundaries[name]))
    for name, data in durations():
        for i in range(0, len(data), 5):
            yield f"{name}-prefix-{i}", (data[:i], 0, ())


def expected(timeline):
    if timeline is None:
        return None
    ends, samples = timeline
    out = bytearray(encode("<4sII", b"KAR1", len(ends), len(samples)))
    for t in ends:
        out.extend(encode("<d", t))
    for index, deadline in samples:
        out.extend(encode("<IId", index, deadline is not None, deadline or 0.0))
    return sha256(out).hexdigest()


def regenerate(upstream):
    inputs = dict(files())
    observations = capture.capture(
        ((data, 0, ()) for data in inputs.values()), upstream
    )
    boundaries = {
        name: item[0] for name, item in zip(inputs, observations, strict=True)
    }
    cases = dict(requests(boundaries))
    results = capture.capture(cases.values(), upstream)
    digests = {
        name: [sha256(protocol.pack(*cases[name])).hexdigest(), expected(item)]
        for name, item in zip(cases, results, strict=True)
    }
    return {"rune": capture.REVISION, "boundaries": boundaries, "cases": digests}


def invalid():
    single = next(gif_capture.containers())[1]
    valid = protocol.pack(single, 0, (0.0,))
    for task in ("timing", "gif"):
        for packet in (
            b"",
            valid[:-1],
            valid + b"\0",
            b"BAD!" + valid[4:],
            valid[:4] + encode("<I", protocol.MAX_BYTES + 1) + valid[8:],
            valid[:12] + encode("<I", protocol.MAX_TIMES + 1) + valid[16:],
            valid[:-8] + encode("<d", math.nan),
            valid[:-8] + encode("<d", math.inf),
            protocol.pack(b"GIF89a" + bytes(7), 0, (0.0,)),
        ):
            yield task, packet
    for data in (
        single[:-3],
        single[:6] + b"\0\0" + single[8:],
        *dict(durations()).values(),
    ):
        yield "gif", protocol.pack(data, 0, (0.0,))
    yield "gif", protocol.pack(single, 0, ())
    yield "gif", protocol.pack(single, 0, (0.0, 0.1))


def cases():
    reference = json.loads(REFERENCE.read_bytes())
    items = dict(requests(reference["boundaries"]))
    if (
        reference["rune"] != capture.REVISION
        or items.keys() != reference["cases"].keys()
    ):
        raise ValueError("timing case set changed")
    for name, args in items.items():
        source, digest = reference["cases"][name]
        packet = protocol.pack(*args)
        if sha256(packet).hexdigest() != source:
            raise ValueError(f"changed timing request {name}")
        yield "timing", name, packet, digest
    for name, data, w, h, times, hashes in gif_capture.examples():
        ends = reference["boundaries"][name]
        for i, (t, digest) in enumerate(zip(times, hashes, strict=True)):
            yield (
                "gif",
                f"{name}-{i}",
                protocol.pack(data, 1, (t,)),
                [w, h, len(times), i, ends[i], digest],
            )
        yield (
            "gif",
            f"{name}-ended",
            protocol.pack(data, 1, (2 * ends[-1],)),
            [w, h, len(times), len(times) - 1, None, hashes[-1]],
        )
    for i, (task, packet) in enumerate(invalid()):
        yield task, f"invalid-{i}", packet, None


def write_cases(path):
    rows = [
        [task, name, b64encode(packet).decode(), check]
        for task, name, packet, check in cases()
    ]
    path.write_text(json.dumps(rows, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream", type=Path, default=Path(".research/rune"))
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    text = json.dumps(regenerate(args.upstream), indent=2) + "\n"
    if args.check:
        if REFERENCE.read_text() != text:
            raise SystemExit("Rune animation results differ")
    else:
        REFERENCE.write_text(text)
