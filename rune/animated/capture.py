"""Run the original Rune timing scanners and eager frame selector, without Cargo."""

import subprocess
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from struct import Struct
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
REVISION = "6310d14246e7dc3955f74990ef5604388c18e086"
SOURCES = {
    "scan.rs": "8cce72eead857b1e1cf69d6cee17f7013ad36edd5e76315d69cb85fce377045b",
    "mod.rs": "bbe1aa916b822a5d95a1ea2da9f9cbb9343cc422a79a8cac5473776e3260b0d8",
}
WORD = Struct("<I")
REQUEST = Struct("<III")
TIME = Struct("<d")
SAMPLE = Struct("<I?d")


def compile_oracle(upstream, work):
    root = Path(upstream) / "crates/rune-image/src/animated"
    for name, expected in SOURCES.items():
        data = (root / name).read_bytes()
        if sha256(data).hexdigest() != expected:
            raise ValueError(f"expected Rune {REVISION} for {name}")
        if name == "mod.rs":
            start = data.index(b"pub(crate) fn at_ends(")
            data = data[start : data.index(b"\nimpl Motion {", start)]
            name = "motion.rs"
        (work / name).write_bytes(data)
    (work / "oracle.rs").write_bytes((HERE / "oracle.rs").read_bytes())
    executable = work / "oracle"
    subprocess.run(
        [
            "rustc",
            "--edition=2024",
            "-Dwarnings",
            "-Ccodegen-units=1",
            "-Coverflow-checks=yes",
            "oracle.rs",
            "-o",
            executable,
        ],
        cwd=work,
        check=True,
        timeout=60,
    )
    return executable


def result(stream, queries):
    (frames,) = WORD.unpack(stream.read(WORD.size))
    if frames == 0xFFFFFFFF:
        return None
    ends = tuple(TIME.unpack(stream.read(TIME.size))[0] for _ in range(frames))
    samples = []
    for _ in range(queries):
        index, present, deadline = SAMPLE.unpack(stream.read(SAMPLE.size))
        samples.append((index, deadline if present else None))
    return ends, tuple(samples)


def capture(cases, upstream):
    """Each case is (container bytes, play count or zero for looping, times in seconds)."""
    payload = BytesIO()
    payload.write(WORD.pack(0))
    counts = []
    for data, plays, times in cases:
        if len(counts) >= 65_536 or len(data) > 16_777_216 or len(times) > 1_048_576:
            raise ValueError("animation fixture limit exceeded")
        payload.write(REQUEST.pack(len(data), plays, len(times)))
        payload.write(data)
        for time in times:
            payload.write(TIME.pack(time))
        counts.append(len(times))
    payload.seek(0)
    payload.write(WORD.pack(len(counts)))
    with TemporaryDirectory() as tmp:
        oracle = compile_oracle(upstream, Path(tmp))
        stream = BytesIO(
            subprocess.check_output([oracle], input=payload.getvalue(), timeout=60)
        )
    results = [result(stream, count) for count in counts]
    if stream.read(1):
        raise ValueError("unexpected trailing bytes in Rune output")
    return results
