"""Check all binary16 encodings and both sides of every rounding boundary."""

import random
import struct
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from rune.harness import TARGETS
from rune.paint.build import build

HALF = struct.Struct("<e")
SHORT = struct.Struct("<H")
FLOAT = struct.Struct("<f")
WORD = struct.Struct("<I")
RESULT = struct.Struct("<III")


def widen(bits):
    if (bits & 0x7FFF) > 0x7C00:
        return 0x7FC00000
    value = HALF.unpack(SHORT.pack(bits))[0]
    return WORD.unpack(FLOAT.pack(value))[0]


def narrow(bits):
    if (bits & 0x7FFFFFFF) > 0x7F800000:
        return 0x7E00, 0x7E00
    x = FLOAT.unpack(WORD.pack(bits))[0]
    try:
        packed = HALF.pack(x)
    except OverflowError:
        sign = (bits >> 16) & 0x8000
        return sign | 0x7BFF, sign | 0x7C00
    nearest = SHORT.unpack(packed)[0]
    # Moving one representable half toward zero fixes an overshoot.
    truncate = nearest - int(abs(HALF.unpack(packed)[0]) > abs(x))
    return truncate, nearest


def samples():
    for bits in range(65536):
        yield widen(bits)
    for bits in range(0x7C00):
        lower = HALF.unpack(SHORT.pack(bits))[0]
        upper = HALF.unpack(SHORT.pack(bits + 1))[0] if bits < 0x7BFF else 65536
        midpoint = WORD.unpack(FLOAT.pack((lower + upper) / 2))[0]
        for value in (midpoint - 1, midpoint, midpoint + 1):
            yield value
            yield value | 0x80000000
    for value in (1, 0x007FFFFF, 0x00800000, 0x7F7FFFFF, 0x7F800001, 0x7FFFFFFF):
        yield value
        yield value | 0x80000000
    rng = random.Random(338)
    for _ in range(4096):
        yield rng.getrandbits(32)


def probe(n):
    word = (HERE / "scalars.kn").read_text().split("  proc field(")[0]
    clip_half = (HERE / "clip.kn").read_text().split("  proc clip_radius(")[0]
    return f"""task {{
  buf input[{n * 4}];
  buf output[{n * 12}];
{word}
{clip_half}
{(HERE / "half.kn").read_text()}
  proc main() {{
    var used = 0;
    while used < len(input) {{
      let got = read(0, input, used, len(input) - used);
      if got == 0 {{ return 64; }}
      used = used + got;
    }}
    var i = 0;
    while i < {n} {{
      let value = word(load32(input, i * 4));
      store32(output, i * 12, pack_half(value));
      store32(output, i * 12 + 4, rounded_half(value, 1));
      store32(output, i * 12 + 8, i64(to_bits(unpack_half(bit(i, 65535)))));
      i = i + 1;
    }}
    write(1, output, 0, len(output));
    return 0;
  }}
}}
"""


def test_half():
    values = list(samples())
    packet = struct.pack(f"<{len(values)}I", *values)
    expected = bytearray(len(values) * RESULT.size)
    for i, value in enumerate(values):
        RESULT.pack_into(expected, i * RESULT.size, *narrow(value), widen(i & 65535))
    with TemporaryDirectory() as tmp:
        for arch, runner in TARGETS:
            binary = Path(tmp) / arch
            build(probe(len(values)), arch, binary)
            result = subprocess.run(
                [*runner, binary],
                input=packet,
                capture_output=True,
                check=True,
                timeout=30,
            )
            if result.stderr or len(result.stdout) != len(expected):
                raise AssertionError((arch, result.stderr, len(result.stdout)))
            if result.stdout != expected:
                at = next(i for i, b in enumerate(expected) if result.stdout[i] != b)
                row = at // RESULT.size
                raise AssertionError(
                    (
                        arch,
                        hex(values[row]),
                        hex(row & 65535),
                        RESULT.unpack_from(result.stdout, row * RESULT.size),
                        RESULT.unpack_from(expected, row * RESULT.size),
                    )
                )
            print(
                arch, len(values), "pairs of rounding checks, all 65,536 half encodings"
            )


if __name__ == "__main__":
    test_half()
