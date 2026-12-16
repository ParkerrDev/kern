"""Replay the checked byte equality archives and all ten native programs."""
from collections import Counter, defaultdict
from itertools import pairwise, permutations
from pathlib import Path
import subprocess
import tempfile
import unittest

import tiktoken

from .bytes_eq import (FORMS, HERE, NAMES, PHASES, digest, fixtures, fresh, load,
                       sources, task, trials)
from .loop_summary import load as loop_run
from evaluation.diagonal.shared.cost import load as edit_run


class Equality(unittest.TestCase):
    def test_archives(self):
        pins = (
            "2c119c68e3e106b028347adaf111b859b42f707ee2b655ca56db4c9db99eea27",
            "de5635d591b46c8b609e5d0af9dac352a3d71720bd136ec3835484fe818d4145",
        )
        first = load(1)
        for session, pin in enumerate(pins, 1):
            self.assertEqual(digest(HERE/f"bytes_eq{session}.json.gz"), pin)
            data = load(session)
            self.assertEqual(data["session"], session)
            self.assertEqual(data["host"]["acceptance"], "NOT_RUN")
            for key in ("images", "timer", "prior", "metal", "cpu"):
                self.assertEqual(data[key], first[key])
            groups = defaultdict(list)
            for row, trial in zip(data["rows"], trials(session), strict=True):
                form, phase, k, names, args, y = trial
                self.assertEqual(row[:4], [form, phase, k, y])
                self.assertEqual(list(row[4]), names)
                for values in row[4].values():
                    self.assertEqual(len(values), 6)
                    self.assertGreater(values[0], 0)
                    self.assertTrue(all(type(x) is int and x >= 0 for x in values))
                if k >= 0:
                    groups[form, phase].append(names)
            self.assertEqual(len(groups), len(FORMS)*len(PHASES))
            for (_, phase), orders in groups.items():
                self.assertEqual(len(orders), PHASES[phase])
                count = len(orders)//4
                for column in zip(*orders, strict=True):
                    self.assertEqual(Counter(column), {t: count for t in NAMES})
                self.assertEqual(Counter(p for names in orders for p in pairwise(names)),
                                 {p: count for p in permutations(NAMES, 2)})

    def test_programs(self):
        data = load(1)
        self.assertEqual(set(data["images"]), set(FORMS))
        enc = tiktoken.get_encoding("o200k_base")
        with tempfile.TemporaryDirectory(dir="build") as tmp:
            folder = Path(tmp)
            for form, records in data["images"].items():
                kn, c, go = sources(form, folder)
                for name, path in zip(NAMES, (kn, kn, c, go), strict=True):
                    self.assertEqual(records[name][:2], [digest(path), len(enc.encode(path.read_text()))])
                self.assertLessEqual(records["metal"][1], records["gcc"][1])
                self.assertEqual(records["prior"][3]-records["metal"][3], 10 if form == "runs" else 5)
                self.assertEqual(subprocess.check_output(["build/metalfmt", kn]), kn.read_bytes())
                rows = fixtures(task(form)) + fresh(task(form))
                args, ys = zip(*rows, strict=True)
                exe = folder/"program"
                for cc, arch, runner in (("./metal", "x86_64", []),
                                         ("./metal-cross", "aarch64", ["qemu-aarch64-static"])):
                    for flags in ([], ["--opt"]):
                        cmd = [cc, "build", kn, "--io", "--target", arch, *flags, "-o", exe]
                        subprocess.run(cmd, check=True, timeout=20)
                        image = digest(exe)
                        if flags and arch == "x86_64":
                            self.assertEqual(image, records["metal"][2])
                        subprocess.run([*cmd, "--map"], check=True, timeout=20)
                        self.assertEqual(digest(exe), image)
                        for group, total in (([], 0), (args, sum(ys)), (args[::-1], sum(ys)), *[([x], y) for x, y in rows]):
                            self.assertEqual(subprocess.check_output([*runner, exe, *group], timeout=10),
                                             f"{total}\n".encode())
                        fail = subprocess.run([*runner, exe, args[0], "x"*257], capture_output=True, timeout=10)
                        self.assertEqual((fail.returncode, fail.stdout), (2, b""))

    def test_history(self):
        data = load(1)
        loops = loop_run(1)["programs"]
        steps = edit_run(1, "steps")
        self.assertEqual(data["prior"], steps["compiler"])
        for name in ("run_length", "bigrams", "palindromes"):
            self.assertEqual(data["images"][name]["prior"], loops[name]["metal"])
            self.assertEqual(data["images"][name+"_proc"]["prior"], loops[name]["procedure"])
        for form, name in (("slots", "slots"), ("inline", "metal"), ("half", "half")):
            src, _, image, size = data["images"][form]["prior"]
            self.assertEqual([src, image, size], steps["images"][name])
