"""Check the separate quorum study, its fixtures and the fixed-trip experiment."""
import itertools
import json
import math
from pathlib import Path
from statistics import median
import struct
import subprocess
import tempfile
import unittest

from . import run, unroll


def report(name):
    return json.loads((run.HERE / (name + ".json")).read_text())


class Quorum(unittest.TestCase):
    def test_records(self):
        first = report("results")
        inputs = []
        for seed in range(run.SEED, run.SEED + 9):
            data, expected = run.fixture(seed)
            inputs.append(dict(seed=seed, input=run.sha(data), output=run.sha(expected)))
        self.assertEqual(first["inputs"], inputs)
        again = report("repeat")
        for key in ("inputs", "programs", "compilers", "builds", "artifacts", "cpu", "model", "columns"):
            self.assertEqual(first[key], again[key])
        source = run.SOURCES[0].read_text()
        schedule = [(b, run.SEED + b % 9, n) for b in range(-2, 18)
                    for n in (("unrolled", "loop") if b % 2 else ("loop", "unrolled"))]
        for name in ("expansion", "expansion-repeat"):
            exp = report(name)
            self.assertEqual(exp["inputs"], inputs)
            self.assertEqual(exp["cpu"], first["cpu"])
            self.assertEqual(exp["metal_sha256"], first["metal_sha256"])
            self.assertEqual(exp["timer"], first["artifacts"]["timer"])
            self.assertEqual(exp["programs"]["loop"]["artifact"], first["artifacts"]["metal"])
            self.assertEqual(exp["programs"]["loop"]["source"], run.sha(source.encode()))
            self.assertEqual(exp["programs"]["unrolled"]["source"], run.sha(unroll.expand(source).encode()))
            self.assertEqual([tuple(r[:3]) for r in exp["runs"]], schedule)
            self.assertTrue(all(len(r) == 6 and all(math.isfinite(x) and x > 0 for x in r[3:]) for r in exp["runs"]))
        self.assertEqual(report("expansion")["programs"], report("expansion-repeat")["programs"])
        self.assertNotEqual(report("expansion")["runs"], report("expansion-repeat")["runs"])

    def test_insertions(self):
        # All strict orderings, then ties, missing acknowledgements and uint32 limits.
        rows = list(itertools.permutations(range(1, 8)))
        rows.extend(itertools.product((0, 1, 0xffffffff), repeat=7))
        rows = list(itertools.islice(itertools.cycle(rows), 65536))
        data = b"".join(struct.pack("<7I", *row) for row in rows)
        expected = b"".join(struct.pack("<I", median(row)) for row in rows)
        source = run.SOURCES[0].read_text()
        with tempfile.TemporaryDirectory(dir="build") as temp:
            path = Path(temp) / "decisions.metl"
            exe = Path(temp) / "decisions"
            for text in (source, unroll.expand(source)):
                path.write_text(text)
                subprocess.run(["./kern", "build", path, "--io", "--opt", "-o", exe], check=True, timeout=30)
                self.assertEqual(subprocess.check_output([exe], input=data, timeout=10), expected)
                result = subprocess.run([exe], input=data[:-1], capture_output=True, timeout=10)
                self.assertEqual(result.returncode, 1)
                self.assertEqual(result.stdout, expected[:-8192])
