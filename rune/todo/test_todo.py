"""Exercise the exact specification, both CPUs and the GTK application."""
import math
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from native.desktop.build import CPUS, ROOT, build
from rune.todo.kits import SOURCE, SPEC, prepare

ERROR = -(1 << 63)


def bezier(t):
    """Invert x for cubic-bezier(0, 0, 0.58, 1) numerically."""
    left, right = 0., 1.
    for _ in range(52):
        u = (left + right) / 2
        if 1.74 * (1 - u) * u**2 + u**3 < t:
            left = u
        else:
            right = u
    return round(10000 * (3 * u**2 - 2 * u**3))


class Todo(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def call(self, *args):
        padded = args + (0,) * (7 - len(args))
        return int(subprocess.check_output([*self.cmd, *map(str, padded)], timeout=5))

    def replay(self):
        rng = random.Random(64921)
        rows, serial, timed = [(0, 1), (1, 0), (2, 0)], 3, 0
        for step in range(80):
            n = len(rows)
            slot = rng.randrange(2*n + 2) if step % 4 else 2*n
            i = slot // 2
            mark = rows[i][1] if i < n else 0
            before = (n, sum(x for _, x in rows), serial, timed, slot, mark)
            updated = 0
            if i == n:
                if slot % 2:
                    timed ^= 1
                else:
                    rows.append((serial, 0))
                    serial += 1
            elif slot % 2:
                rows.pop(i)
            else:
                updated = 1 - mark
                rows[i] = (rows[i][0], updated)
            done = sum(x for _, x in rows)
            self.assertEqual([self.call(field, *before) for field in range(5)],
                             [len(rows), done, serial, timed, updated])
            self.assertEqual(self.call(5, len(rows), done), 312000*done//max(1, len(rows)))

    def geometry(self):
        for n in (0, 1, 2, 3, 4, 5, 65535):
            limit = max(0, 40*n-153)
            bottom = self.call(6, n, limit, n+1, 0)
            self.assertEqual(bottom, max(0, 40*(n+1)-153))
            self.assertEqual(self.call(6, n+1, bottom, n, 0), limit)
            self.assertEqual(self.call(6, n, limit, n, -3000000), 0)
            if limit:
                self.assertEqual(self.call(6, n, limit-1, n+1, 0), limit-1)
            self.assertEqual(self.call(8, n, -1, -1), 2*n+1)
            self.assertEqual(self.call(8, n, 2*n+1, 1), 0)
            expected = 52 + min(149, max(0, n*40-4))
            self.assertEqual(self.call(11, n), expected)
            self.assertEqual(self.call(7, n, limit, 44, expected+5), 2*n)
            self.assertEqual(self.call(7, n, limit, 290, expected+5), 2*n+1)
            if n:
                self.assertEqual(self.call(9, n, 0, 2*n-1), limit)
                self.assertEqual(self.call(9, n, limit, 0), 0)
                y = self.call(10, n, limit, n-1)
                for x, dy, which in ((44, 18, 0), (36, 10, 0), (35, 10, -1), (52, 18, -1),
                                     (300, 18, 1), (300, 30, -1)):
                    hit = -1 if which < 0 else 2*(n-1)+which
                    self.assertEqual(self.call(7, n, limit, x, y+dy), hit)

    def animation(self):
        omega = 2*math.pi/.4
        frequency, damping = .6*omega, .8*omega
        p = v = 0
        for i in range(1, 67):
            p, v = self.call(12, p, v, 312000), self.call(13, p, v, 312000)
            t = i / 60
            free = math.cos(frequency*t) + damping/frequency*math.sin(frequency*t)
            expected = 312 * (1 - math.exp(-damping*t) * free)
            self.assertAlmostEqual(p/1000, expected, delta=.01)
        self.assertEqual((p, v), (312000, 0))
        for op, duration in enumerate((.24, .20, .18, .10, .14), 14):
            for frame in range(16):
                rate = bezier(min(1, frame/(60*duration)))
                self.assertEqual(self.call(op, frame, 0, 10000), rate)
                self.assertEqual(self.call(op, frame, 10000, 0), 10000-rate)

    def invalid(self):
        for args in [(0, 1, 0, 1, 0, 0, 1), (1, 1, 1, 1, 0, 0, 0),
                     (2, 0, 0, 4294967295, 0, 0, 0), (0, 65536, 0, 65536, 0, 131072, 0),
                     (0, 1, 0, 1, 0, 4, 0), (7, 3, 0, ERROR, ERROR), (7, 3, 1, 44, 59),
                     (8, 0, -1, 0), (9, 0, 0, 2), (19, 0, 0, 0, 1), (19, 0, 1, 1, 1),
                     (19, -1, -1, -1, -1), (21,)]:
            self.assertEqual(self.call(*args), -1, args)
        self.assertEqual(self.call(19, 6, 3, 4, 3), 4)
        for args in [(10, 0, 0, 0), (12, 0, 0, -1), (13, 1, 12000001, 0), (14, 16, 0, 1)]:
            self.assertEqual(self.call(*args), ERROR)

    def test_targets(self):
        for cpu in CPUS:
            with self.subTest(cpu=cpu):
                binary = self.root / cpu
                build(SOURCE, SPEC, binary, cpu+"-linux")
                self.cmd = [binary] if cpu == "x86_64" else ["qemu-aarch64-static", binary]
                self.replay()
                self.geometry()
                self.animation()
                self.invalid()

    def test_mutations(self):
        for correct, wrong in (("next+int(add),clock", "next,clock"), ("312000*done", "311999*done"),
                               ("0<=x<360", "0<=x<300"), ("key==current", "key!=current"),
                               ("970219338", "930219338"), ("1131 2194", "1131 2195")):
            with self.subTest(correct=correct):
                source = self.root / "candidate.kn"
                self.assertIn(correct, SOURCE.read_text())
                source.write_text(SOURCE.read_text().replace(correct, wrong))
                result = subprocess.run([ROOT / "kern-cross", "check", source, "--spec", SPEC],
                                        capture_output=True, timeout=15, check=False)
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertIn(b"E34", result.stderr)

    def test_gtk(self):
        folder = self.root / "native"
        prepare(folder, "x86_64", "linux")
        subprocess.run([sys.executable, "-B", folder / "replay.py"], check=True, timeout=60)
        files = []
        for mode in ("default", "timed"):
            output = self.root / f"{mode}.png"
            subprocess.run([folder / "todo", "--snap", output, "--scene", mode], check=True, timeout=5)
            files.append(output.read_bytes())
            self.assertEqual(files[-1][16:24], bytes.fromhex("000002d0 000001e0"))
        self.assertNotEqual(*files)


if __name__ == "__main__":
    unittest.main()
