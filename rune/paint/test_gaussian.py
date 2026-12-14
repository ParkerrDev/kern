"""Check the paired weights at radius transitions and on both sides of underflow."""

import math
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
from rune.paint.compare_blur import f32, uniforms
from rune.paint.srgb import bits


def probe():
    scalars = (HERE / "scalars.kn").read_text()
    parts = scalars.split("  proc ")[1:]
    helpers = "".join(
        "  proc " + part
        for part in parts
        if part.partition("(")[0] in {"field", "word", "fabs", "floor32"}
    )
    return "\n".join(
        (
            "task { buf packet[4]; buf taps[1028];",
            (HERE / "blur_storage.kn").read_text(),
            helpers,
            (HERE / "gaussian.kn").read_text(),
            """
  proc main() {
    var runs = 0;
    while runs < 20000 {
      var used = 0;
      while used < 4 {
        let size = read(0, packet, used, 4 - used);
        if size == 0 {
          if used == 0 { return 0; }
          return 64;
        }
        used = used + size;
      }
      let n = gaussian(field(0));
      store32(taps, 0, n);
      var i = 0;
      while i < n {
        store32(taps, 4 + i * 8, i64(to_bits(blur_offset[i])));
        store32(taps, 8 + i * 8, i64(to_bits(blur_weight[i])));
        i = i + 1;
      }
      write(1, taps, 0, 4 + n * 8);
      runs = runs + 1;
    }
    return 64;
  }
}
""",
        )
    )


def widths():
    special = [
        0.001,
        0.034,
        0.065,
        0.068,
        0.069,
        0.0693,
        0.0695,
        0.07,
        0.071,
        0.08,
        0.09,
        0.1,
        0.2,
        0.25,
        0.35,
        0.5,
        1,
        1.25,
        1.5,
        2,
        3,
        3.01,
        4,
        8,
        12,
        16,
        20,
        32,
        64,
    ]
    near = [
        struct.unpack("<f", struct.pack("<I", bits(x) + i))[0]
        for x in special + [i / 3 for i in range(1, 193)]
        for i in range(-2, 3)
    ]
    rng = random.Random(12477)
    near.extend(f32(2 ** rng.uniform(-9.96578, 6)) for _ in range(4096))
    near.extend(f32(rng.uniform(0.001, 64)) for _ in range(4096))
    return list(dict.fromkeys(near + [0, -1, 1e-6, math.inf, -math.inf, math.nan]))


def check(values, data):
    offset = total = rejected = 0
    for sigma in values:
        (count,) = struct.unpack_from("<I", data, offset)
        offset += 4
        if not f32(0.001) <= sigma <= 64:
            if count:
                raise AssertionError(("invalid sigma accepted", sigma))
            rejected += 1
            continue
        block = uniforms((1, 1), 0, (1, 1), sigma)
        (expected,) = struct.unpack_from("<f", block, 12)
        if count != expected or not 1 <= count <= 97:
            raise AssertionError(("tap count", sigma, count, expected))
        mass = 0.0
        for i in range(count):
            pair = struct.unpack_from("<ff", data, offset)
            ref = struct.unpack_from("<ff", block, 32 + 16 * i)
            if pair != ref or not 0 <= pair[0] <= 192 or not pair[1] > 0:
                raise AssertionError(("tap", sigma, i, pair, ref))
            mass += pair[1] * (1 if i == 0 else 2)
            offset += 8
        if abs(mass - 1) > 2e-6:
            raise AssertionError(("mass", sigma, mass))
        total += count
    if offset != len(data):
        raise AssertionError("unexpected trailing taps")
    return len(values) - rejected, rejected, total


def test_gaussian():
    values = widths()
    data = struct.pack(f"<{len(values)}f", *values)
    with TemporaryDirectory() as tmp:
        exe = Path(tmp) / "kernel"
        baseline = None
        for arch, runner in TARGETS:
            build(probe(), arch, exe)
            result = subprocess.check_output([*runner, exe], input=data, timeout=50)
            if baseline is None:
                baseline = result
                good, bad, taps = check(values, result)
            elif result != baseline:
                raise AssertionError("Gaussian tap bytes differ across CPUs")
            print(f"{arch} {good} Gaussian kernels, {bad} rejections, {taps} taps")


if __name__ == "__main__":
    test_gaussian()
