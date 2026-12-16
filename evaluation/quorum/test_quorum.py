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

from . import paired, run, unroll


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
            for text in (source, unroll.expand(source), (run.HERE / "middle.metl").read_text()):
                path.write_text(text)
                subprocess.run(["./kern", "build", path, "--io", "--opt", "-o", exe], check=True, timeout=30)
                self.assertEqual(subprocess.check_output([exe], input=data, timeout=10), expected)
                result = subprocess.run([exe], input=data[:-1], capture_output=True, timeout=10)
                self.assertEqual(result.returncode, 1)
                self.assertEqual(result.stdout, expected[:-8192])

    def test_shift_edge(self):
        # Separate source and destination extents. The comparison can
        # succeed at the last source slot while the store is out of range.
        program = """task {
  words a[4];
  words b[4];
  proc shift(k) {
    var j = k;
    let x = 1;
    while j > 0 && a[j-1] > x {
      b[j] = a[j-1];
      j = j-1;
    }
    return j;
  }
  proc main() {
    a[0]=2; a[1]=3; a[2]=4; a[3]=5;
    number(1,shift(3)); number(1,b[1]); number(1,b[2]); number(1,b[3]);
    return 0;
  }
}"""
        with tempfile.TemporaryDirectory(dir="build") as temp:
            path = Path(temp) / "shift.metl"
            exe = path.with_suffix("")

            def check(source, answer, folded=True):
                path.write_text(source)
                outcomes = []
                for flags in ([], ["--opt"]):
                    subprocess.run(["./kern", "build", path, "--io", *flags, "--map", "-o", exe],
                                   check=True, timeout=10)
                    result = subprocess.run([exe], capture_output=True, timeout=5)
                    outcomes.append((result.returncode, result.stdout, result.stderr))
                self.assertEqual(*outcomes)
                self.assertEqual(outcomes[0][:2], (2, b"") if answer is None else (0, answer))
                code = exe.read_bytes()
                rows = struct.iter_unpack("<QQ", path.with_suffix(".kmap").read_bytes()[48:-8])
                lines = {line: offset for offset, line in rows}
                guard = lines[7]
                self.assertEqual(code[guard+3:guard+5] == bytes.fromhex("7e 34"), folded)
                if folded:
                    self.assertEqual((lines[8], lines[9], lines[11]), (guard+31, guard+52, guard+57))
                    self.assertEqual(code[guard+18:guard+21], bytes.fromhex("4b 8b 84"))
                    self.assertEqual(code[guard+44:guard+47], bytes.fromhex("4b 89 84"))

            check(program, b"0234")
            check(program.replace("shift(3)", "shift(0)"), b"0000")
            check(program.replace("shift(3)", "shift(-9223372036854775808)"), b"-9223372036854775808000")
            check(program.replace("shift(3)", "shift(9223372036854775807)"), None)
            check(program.replace("shift(3)", "shift(4)"), None)
            check(program.replace("shift(3)", "shift(4)").replace("x = 1", "x = 5"), b"4000")
            check(program.replace("b[4]", "b[3]"), None)
            check(program.replace("b[j] = a", "b[j] = b"), b"0000", False)
            check(program.replace("b[j] = a[j-1]", "b[j] = a[j]"), b"0345", False)
            check(program.replace("b[j] =", "a[j-1]=0; b[j] ="), b"0000", False)
            check(program.replace("b[j] =", "if j == 2 {a[1]=9;} b[j] ="), b"0294", False)
            check(program.replace("b[j] =", "j=j-1; b[j] ="), None, False)
            call = program.replace("  proc shift", "  proc reset() {a[1]=8; return 0;} proc shift")
            check(call.replace("b[j] =", "reset(); b[j] ="), b"0284", False)

    def test_paired(self):
        baseline = report("results")
        first = report("paired")
        for reverse, name in enumerate(("paired", "paired-repeat")):
            data = report(name)
            self.assertEqual(data["inputs"], baseline["inputs"])
            self.assertEqual(data["timer"], baseline["artifacts"]["timer"])
            self.assertEqual(data["host_observation"]["acceptance"], "NOT_RUN")
            self.assertEqual(data["reverse"], bool(reverse))
            programs = data["programs"]
            self.assertEqual(programs, first["programs"])
            for case, filename in zip(paired.CASES, ("decisions.metl", "decisions.metl", "decisions.pmr",
                                                     "middle.metl", "middle.pmr"), strict=True):
                self.assertEqual(programs[case]["source"], run.sha((run.HERE / filename).read_bytes()))
            for case, key in (("prior", "metal"), ("pomar", "pomar")):
                self.assertEqual(programs[case]["artifact"], baseline["artifacts"][key])
            self.assertEqual([tuple(r[:3]) for r in data["runs"]], list(paired.schedule(reverse)))
            self.assertTrue(all(len(r) == 6 and all(math.isfinite(v) and v > 0 for v in r[3:])
                                for r in data["runs"]))
            for fixture in data["inputs"]:
                rows = [c for block, seed, c, *_ in data["runs"] if block >= 0 and seed == fixture["seed"]]
                blocks = [rows[i:i+5] for i in range(0, len(rows), 5)]
                self.assertEqual(len(blocks), 10)
                for column in zip(*blocks, strict=True):
                    self.assertCountEqual(column, paired.CASES * 2)
                neighbours = [pair for block in blocks for pair in itertools.pairwise(block)]
                self.assertCountEqual(neighbours, list(itertools.permutations(paired.CASES, 2)) * 2)

    def test_operand_runs(self):
        self.check_selection("paired", "operands", "instructions")

    def test_field_runs(self):
        self.check_selection("operands", "fields", "field-counts")

    def test_row_runs(self):
        self.check_selection("fields", "rows", "row-counts")

    def check_selection(self, previous, study, counters):
        original = report(previous)
        candidate = report(study)["programs"]
        self.assertEqual(candidate["baseline"], original["programs"]["middle"])
        self.assertEqual(candidate["peer"], original["programs"]["peer"])
        self.assertEqual(candidate["middle"]["source"], candidate["baseline"]["source"])
        self.assertNotEqual(candidate["middle"]["artifact"], candidate["baseline"]["artifact"])
        for reverse, name in enumerate((study, study + "-repeat")):
            data = report(name)
            self.assertEqual(data["reverse"], bool(reverse))
            self.assertEqual(data["inputs"], original["inputs"])
            self.assertEqual(data["timer"], original["timer"])
            self.assertEqual(data["programs"], candidate)
            self.assertEqual(data["host_observation"]["acceptance"], "NOT_RUN")
            self.assertEqual([tuple(r[:3]) for r in data["runs"]], list(paired.schedule(reverse, True)))
            self.assertTrue(all(len(r) == 6 and all(math.isfinite(v) and v > 0 for v in r[3:])
                                for r in data["runs"]))
            for fixture in data["inputs"]:
                cases = [c for block, seed, c, *_ in data["runs"] if block >= 0 and seed == fixture["seed"]]
                orders = [tuple(cases[i:i+3]) for i in range(0, len(cases), 3)]
                self.assertCountEqual(orders, list(itertools.permutations(candidate)) * 3)
        counts = report(counters)
        self.assertEqual(counts["programs"], candidate)
        self.assertEqual(counts["event"], "cpu_core/instructions/u")
        self.assertCountEqual([(seed, case) for seed, case, _ in counts["runs"]],
                              [(r["seed"], case) for r in original["inputs"] for case in candidate])
        self.assertTrue(all(type(n) is int and n > 0 for _, _, n in counts["runs"]))
