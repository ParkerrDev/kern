"""Check prefix forms, complete programs, control costs and the two search invariants."""
from itertools import batched, product
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import tiktoken

from evaluation.centers.test_centers import check_reports
from evaluation.field.cases import answer
from evaluation.tails.summary import compare
from .check import cases
from .prefix import HERE, NAMES, TASKS, order, sources


class Prefix(unittest.TestCase):
    def test_cli(self):
        for task in TASKS:
            rows = [(s.encode("latin1"), answer(task, s)) for s in cases(task)]
            rows.extend([(b"", 0), (b"abcabcabc", 3 if task == "period" else 6)])
            self.assertEqual(len(rows), 4694)
            for cpu, flags in product(("x86_64", "aarch64"), ((), ("--opt",))):
                with self.subTest(task=task, cpu=cpu, flags=flags), tempfile.TemporaryDirectory(dir="build") as tmp:
                    self.check_program(Path(tmp), task, rows, cpu, flags)

    def check_program(self, work, task, rows, cpu, flags):
        src = HERE / task / "prefix.kn"
        text = src.read_text()
        self.assertEqual(subprocess.check_output(["build/metalfmt", src]), text.encode())
        full = text.replace("cmpbytes.prefix(a, i,", "cmpbytes(a, i, a, 0,")
        full = full.replace("findbytes.prefix(a, i, n - i,", "findbytes(a, i, n - i, a, 0,")
        self.assertNotIn(".prefix", full)
        self.assertEqual(full.count("bytes("), 2)
        exe = work / "app"
        cmd = [exe] if cpu == "x86_64" else ["qemu-aarch64-static", exe]

        def build(code):
            path = work / "test.kn"
            path.write_text(code)
            subprocess.run(["./metal-cross", "build", path, "--target", cpu, "--io", *flags,
                            "-o", exe], check=True, timeout=20)
            return exe.read_bytes()

        def run(inputs, expected):
            p = subprocess.run([*cmd, *inputs], capture_output=True, check=True, timeout=15)
            self.assertEqual((p.stdout, p.stderr), (expected, b""))

        self.assertTrue(build(full) == build(text))
        run([], b"0\n")
        for group in batched(rows, 256):
            run([raw for raw, _ in group], f"{sum(y for _, y in group)}\n".encode())
        for args in (["x"*257], ["abc", "x"*257, "abc"]):
            p = subprocess.run([*cmd, *args], capture_output=True, timeout=10)
            self.assertEqual((p.returncode, p.stdout), (2, b""))
            self.assertTrue(p.stderr)
        # The complete programs sum in descending argument order. Reverse
        # each packet here so the individual outputs follow reference order.
        trace = text.replace("  var total;", "").replace("    say(total);", "")
        trace = trace.replace("total += i;", "say(i);").replace("total += n - i;", "say(n - i);")
        build(trace)
        for group in batched(rows, 256):
            run([raw for raw, _ in reversed(group)], "".join(f"{y}\n" for _, y in group).encode())

    def test_tokens(self):
        for task in TASKS:
            with tempfile.TemporaryDirectory() as tmp:
                folder = Path(tmp)
                sources(task, folder)
                for key in ("o200k_base", "cl100k_base", "p50k_base"):
                    enc = tiktoken.get_encoding(key)
                    counts = {name: len(enc.encode((folder/name).read_text())) for name in NAMES}
                    self.assertLessEqual(counts["prefix.kn"], min(counts["four.c"], counts["scan.c"]))
                    self.assertLess(counts["prefix.kn"], counts["four.kn"])
                    print(task, key, counts)

    def test_sessions(self):
        for task in TASKS:
            with tempfile.TemporaryDirectory() as tmp:
                folder = Path(tmp)
                sources(task, folder)
                for i in (1, 2):
                    name = f"prefix{i}.json"
                    (folder / name).symlink_to((HERE / task / name).resolve())
                check_reports(self, folder, NAMES, task, order(task), "prefix")

    def test_published_ratios(self):
        report = (HERE / "prefix.md").read_text().splitlines()
        for task in TASKS:
            sessions = [json.loads((HERE / task / f"prefix{i}.json").read_text()) for i in (1, 2)]
            for size in (256, 4096):
                cells = [task.title(), f"{size:,}"]
                for control in NAMES[1:]:
                    ratios = [compare(r, size, NAMES[0], control)[0] for r in sessions]
                    cells.append(" / ".join(f"{v:.4f}".removeprefix("0") for v in ratios))
                self.assertIn("| " + " | ".join(cells) + " |", report)

    def test_lean(self):
        sys.path.insert(0, str(HERE.parents[1] / "tests"))
        try:
            from call_registers import replay_model
        finally:
            sys.path.pop(0)
        with tempfile.TemporaryDirectory() as tmp:
            replay_model(Path(tmp), "PrefixShift", {
                "propext, Quot.sound": "preserve repeats",
                "propext, Classical.choice, Quot.sound": "bounds least answers period empty",
            })
