"""Cross-format invariants and behavior of the resulting native programs."""
import json
import subprocess
import sys
import unittest
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory

from forms import source

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "forms/examples/panel.kn"
SPEC = EXAMPLE.with_suffix(".spec.kn")


def run(*args, ok=True):
    reply = subprocess.run([sys.executable, "-B", "-m", "forms", *args], cwd=ROOT,
                           capture_output=True, timeout=30, check=False)
    if (reply.returncode == 0) != ok:
        raise AssertionError((args, reply.returncode, reply.stderr))
    return reply


class Forms(unittest.TestCase):
    def test_list_text(self):
        text = 'list msg{"á #//}" 0 # }\n "x\\" 34 -1} fn main()=msg[0]'
        cells, tail = source.parse(text)
        self.assertEqual(cells["msg"].value, (*"á #//}".encode(), 0, 120, 92, 34, -1))
        self.assertEqual(source.parse(source.lower(cells, tail))[0], cells)
        for bad in ('""', '"a""b"', '1"a"', '"a"1', '"a\nb"', '"'+'é'*129+'"'):
            with self.subTest(body=bad), self.assertRaises(ValueError):
                source.parse("list msg{" + bad + "}")

    def test_boundary(self):
        program = 'fn main() = { let n=2; n }'
        assets, rest = source.parse('// forms\ntable t{k\n"one}two\\"{"}\n' + program)
        self.assertEqual(assets["t"].value.rows, (('one}two"{',),))
        self.assertEqual(rest, "\n" + program)
        for text in ("list n{1} list n{2}", "table t{x\n1", "icon k{M0 1{}}",
                     "list x{9223372036854775808}", "list x{1.0}", "list x{}",
                     "list x{" + "0 " * 257 + "}", "solid s{extrude later 10}",
                     "icon i{O4 4 2} path p{follow i 5}", "query q{t *} table t{x\n1}"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                source.parse(text)

    def test_names(self):
        with self.assertRaisesRegex(ValueError, "duplicate generated function"):
            source.lower(*source.parse("list x{1} list x_count{2}"))
        with self.assertRaisesRegex(ValueError, "duplicate generated function t_x_count"):
            source.lower(*source.parse("table t{x x_count\n2 3}"))
        program = source.lower(*source.parse("table t{x y z\n42 word 1\n~ word 0}"))
        with TemporaryDirectory() as tmp:
            translated = Path(tmp) / "columns.kn"
            translated.write_text(program + "fn main()=t_z[0]")
            rows = subprocess.check_output([ROOT / "kern", "symbols", translated], timeout=10)
            names = {json.loads(row)["name"] for row in rows.splitlines()}
            self.assertEqual(names, {"t_rows", "t_z", "main"})

    def test_shared_contour(self):
        assets, _ = source.read(EXAMPLE)
        outline = assets["outline"].value.polygon
        solid = assets["panel"].value
        moves = assets["trace"].value.moves
        self.assertEqual(tuple((v.x, v.y) for v in moves), (*outline, outline[0]))
        self.assertEqual(tuple(v.mode for v in moves), (0,) + (1,)*len(outline))
        self.assertEqual(tuple((x, y) for x, y, _ in solid.vertices), outline*2)
        self.assertEqual(run("export", EXAMPLE, "total", "json").stdout, b'[{"sum_qty":10}]')
        self.assertEqual(run("export", EXAMPLE, "trace", "svg", ok=False).stdout, b"")

    def test_build(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp) / "panel"
            lowered = Path(tmp) / "lowered.kn"
            lowered.write_bytes(run("lower", EXAMPLE).stdout)
            module = Path(tmp) / "panel.kpm"
            for cpu, system in product(("x86_64", "aarch64"), ("linux", "windows", "macos")):
                target = f"{cpu}-{system}"
                with self.subTest(target=target):
                    run("build", EXAMPLE, "--spec", SPEC, "--target", target, "-o", out)
                    if system != "linux":
                        subprocess.run([ROOT / "kern-cross", "build", lowered, "--spec", SPEC,
                                        "--module", "--target", cpu, "-o", module], check=True, timeout=30)
                        self.assertEqual(out.read_bytes().count(module.read_bytes()), 1)
                        continue
                    runner = [] if cpu == "x86_64" else ["qemu-aarch64-static"]
                    for i, answer in [(-1, -1), (0, 80), (1, 120), (2, 140), (3, -1)]:
                        result = subprocess.check_output([*runner, out, str(i)], timeout=5)
                        self.assertEqual(result, f"{answer}\n".encode())

    def test_reject_before_publishing(self):
        with TemporaryDirectory() as tmp:
            src, out = Path(tmp) / "panel.kn", Path(tmp) / "previous"
            out.write_bytes(b"unchanged")
            for before, after in [("8 12 14", "8 12 15"), ("2 ^ 7", "2 ^ 6"),
                                  ("follow outline 600", "600 0 0,1 1,1 3,5 3,5 6,0 6,0 0")]:
                src.write_text(EXAMPLE.read_text().replace(before, after))
                reply = run("build", src, "--spec", SPEC, "--target", "x86_64-windows",
                            "-o", out, ok=False)
                self.assertRegex(reply.stderr, rb"E3[45]")
                self.assertEqual(out.read_bytes(), b"unchanged")
            original = src.read_bytes()
            run("build", src, "--spec", SPEC, "--target", "x86_64-linux", "-o", src, ok=False)
            self.assertEqual(src.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
