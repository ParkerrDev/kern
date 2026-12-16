"""Reconstruct the five-way trial schedule and source costs."""
from collections import Counter, defaultdict
from itertools import pairwise, permutations
from pathlib import Path
import tempfile
import unittest

import tiktoken

from .loop_summary import compare, load
from .loops import BLOCKS, HERE, NAMES, SIZES, digest, eligible, order, paths, trials


class Loops(unittest.TestCase):
    def test_sessions(self):
        first = load(1)
        pins = ("447fc45c2a4de0301820d88f0a9d59b60131ac1e2dff918c0a88967b894be690", "75f1fca23de036baf2159f68a3528687da941401cf5081624d1e39be894e9515")
        for session, pin in enumerate(pins, 1):
            self.assertEqual(digest(HERE/f"loops{session}.json.gz"), pin)
            data = load(session)
            self.assertEqual(data["session"], session)
            self.assertEqual(data["host"]["acceptance"], "NOT_RUN")
            for key in ("cpu", "programs", "prior", "metal", "timer"):
                self.assertEqual(data[key], first[key])
            groups = defaultdict(list)
            for row, expected in zip(data["rows"], trials(session), strict=True):
                task, size, k, args, y = expected
                self.assertEqual(row[:4], [task, size, k, y])
                self.assertEqual(len(args), size)
                self.assertEqual(len(row), 4 + len(NAMES))
                self.assertTrue(all(type(x) is int and x > 0 for x in row[4:]))
                if k >= 0:
                    groups[task, size].append(order(session, task, size, k))
            self.assertEqual(len(groups), 27*len(SIZES))
            for rows in groups.values():
                self.assertEqual(len(rows), BLOCKS)
                for column in zip(*rows, strict=True):
                    self.assertEqual(Counter(column), {n: BLOCKS//5 for n in NAMES})
                self.assertEqual(Counter(p for row in rows for p in pairwise(row)),
                                 {p: BLOCKS//5 for p in permutations(NAMES, 2)})
            self.assertEqual(len(compare(data)), 4*len(groups))

    def test_sources(self):
        enc = tiktoken.get_encoding("o200k_base")
        programs = load(1)["programs"]
        self.assertEqual(set(programs), {*eligible(), "column"})
        with tempfile.TemporaryDirectory(dir="build") as tmp:
            for task, records in programs.items():
                for name, path in zip(NAMES, paths(task, Path(tmp)), strict=True):
                    self.assertEqual(records[name][:2], [digest(path), len(enc.encode(path.read_text()))])
                self.assertEqual(records["prior"][:2], records["metal"][:2])
                self.assertNotEqual(records["prior"][2], records["metal"][2])
                self.assertLessEqual(records["metal"][1], records["gcc"][1])

    def test_native(self):
        from subprocess import check_output, run
        from evaluation.renewal.cases import fresh
        from .loops import pool
        from .bytes_eq import load as equality_run
        from evaluation.diagonal.shared.cost import load as edit_run

        data = load(1)
        changes = equality_run(1)["images"]
        with tempfile.TemporaryDirectory(dir="build") as tmp:
            folder = Path(tmp)
            for task, records in data["programs"].items():
                src = paths(task, folder)[1]
                rows = pool(task) + fresh("edit" if task == "column" else task)
                args, ys = zip(*rows, strict=True)
                for cc, target, runner in (("./metal", "x86_64", []),
                                           ("./metal-cross", "aarch64", ["qemu-aarch64-static"])):
                    exe = folder/"program"
                    cmd = [cc, "build", src, "--io", "--opt", "--target", target, "-o", exe]
                    run(cmd, check=True, timeout=15)
                    image = digest(exe)
                    if target == "x86_64":
                        expected = records["metal"][2]
                        if task == "column":
                            study = edit_run(1, "steps")["images"]
                            self.assertEqual(study["prior-metal"][1], expected)
                            expected = study["metal"][1]
                        form = "inline" if task == "column" else task
                        if form in changes:
                            self.assertEqual(changes[form]["prior"][2], expected)
                            expected = changes[form]["metal"][2]
                        self.assertEqual(image, expected)
                    run([*cmd, "--map"], check=True, timeout=15)
                    self.assertEqual(image, digest(exe))
                    for batch, total in (([], 0), (args, sum(ys)), (args[::-1], sum(ys))):
                        self.assertEqual(check_output([*runner, exe, *batch], timeout=15),
                                         f"{total}\n".encode())
                    fail = run([*runner, exe, args[0], "x"*257], capture_output=True, timeout=15)
                    self.assertEqual((fail.returncode, fail.stdout), (2, b""))
