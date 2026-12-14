"""Replay Rune's hard-edge triangles and verify the compiled panel mask."""

import json
import subprocess
import sys
import tempfile
from itertools import chain, permutations
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from rune.harness import ROOT, TARGETS, Program, programs
from rune.paint.capture import CASES, HEIGHT, REVISION, WIDTH

LIBRARY = HERE / "triangle.kn"
ENTRY = b"\nfn main(x,y,a,b,c,d,e,f)=triangle(x,y,a,b,c,d,e,f)\n"


def replay(program, data):
    count = 0
    for name, expected in data.items():
        triangles = expected["triangles"]
        for y in range(HEIGHT):
            for x in range(WIDTH):
                owner = "."
                for index, (triangle, mask) in enumerate(
                    zip(triangles, expected["layers"], strict=True), 1
                ):
                    hit = program.value(x, y, *chain.from_iterable(triangle))
                    if hit != int(mask[y][x] == "1"):
                        raise AssertionError((program.arch, name, x, y, index, hit))
                    if hit:
                        owner = str(index)
                    count += 1
                if expected["owners"][y][x] != owner:
                    raise AssertionError((program.arch, name, x, y, owner))
    return count


def bounds():
    for triangle in permutations([(0, 0), (2048, 0), (2048, 2048)]):
        for x, y in [
            (0, 0),
            (1, 0),
            (1023, 1024),
            (2047, 2047),
            (2047, 2046),
            (0, 2047),
        ]:
            yield (x, y, *chain.from_iterable(triangle)), int(x > y)
    for i in range(8):
        for value in [-(1 << 63), -1, 2048 if i < 2 else 2049, (1 << 63) - 1]:
            args = [1, 1, 0, 0, 2, 0, 2, 2]
            args[i] = value
            yield tuple(args), -1


def panel(expected):
    spec = HERE / "panel.spec.kn"
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "panel.kn"
        src.write_bytes(LIBRARY.read_bytes() + (HERE / "panel.kn").read_bytes())
        for arch, runner in TARGETS:
            binary = src.with_suffix(f".{arch}")
            build = [
                ROOT / "kern-cross",
                "build",
                src,
                "--spec",
                spec,
                "--target",
                arch,
                "-o",
                binary,
            ]
            subprocess.run(build, check=True, timeout=30)
            subprocess.run(
                [ROOT / "kern-cross", "audit", binary], check=True, timeout=5
            )
            program = Program(arch, (*runner, binary))
            pixels = [
                ((x, y), int(hit != "."))
                for y, row in enumerate(expected)
                for x, hit in enumerate(row)
            ]
            program.check(
                "panel", pixels + [((2047, 2047), 0), ((2048, 0), -1), ((0, -1), -1)]
            )
            print(f"{arch} panel passed {len(pixels)} pixels and three limits")
            original = src.read_text()
            image = binary.read_bytes()
            src.write_text(original.replace("sample(7, x, y)", "sample(5, x, y)"))
            bad = subprocess.run(build, check=False, capture_output=True, timeout=30)
            if (
                bad.returncode != 1
                or b"E34" not in bad.stderr
                or binary.read_bytes() != image
            ):
                raise AssertionError(
                    ("duplicate top triangle", bad.returncode, bad.stderr)
                )
            src.write_text(original)


def test_triangle():
    data = json.loads((HERE / "triangles.json").read_text())
    if (data["revision"], data["width"], data["height"]) != (REVISION, WIDTH, HEIGHT):
        raise AssertionError("fixture provenance changed")
    cases = data["cases"]
    if {name: case["triangles"] for name, case in cases.items()} != json.loads(
        json.dumps(CASES)
    ):
        raise AssertionError("scene geometry changed")
    probes = list(bounds())
    for program in programs(LIBRARY, main=ENTRY):
        count = replay(program, cases)
        program.check("triangle", probes)
        print(
            f"{program.arch} passed {count} Rune triangle samples and {len(probes)} boundary checks"
        )
    panel(cases["panel"]["owners"])


if __name__ == "__main__":
    test_triangle()
