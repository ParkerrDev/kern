"""Rebuild the edge difference comparison and verify order, answers and proof."""
from collections import Counter
from itertools import pairwise, permutations
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import tiktoken

from evaluation.field.run import digest
from ..check import check, samples
from .delta import HERE, NAMES, SETS, SIZES, build, load, source, trials
from ..tables import BLOCKS


class Delta(unittest.TestCase):
    def test_proof(self):
        sys.path.insert(0, str(HERE.parents[3] / "tests"))
        try:
            from call_registers import replay_model
        finally:
            sys.path.pop(0)
        with tempfile.TemporaryDirectory() as tmp:
            replay_model(Path(tmp), "EdgeDelta", {
                "": "change limits",
                "propext, Quot.sound": "swap low projected",
            })

    def test_sessions(self):
        pins = (
            "1ec93cc11271c88f9f61df0bb2298866ca60bfbe8aa75c5298e7bed0d5f2b4d5",
            "84c44597eba18c376aab843745505042464d7f7ac53ed55c70871561cbdfc0c3",
        )
        for session, pin in enumerate(pins, 1):
            self.assertEqual(digest(HERE / f"delta{session}.json.gz"), pin)
            data = load(session)
            self.assertEqual(set(data), {g+str(n) for g in SETS for n in SIZES})
            for key, k, order, args, _ in trials(session):
                if k >= 0:
                    self.assertEqual(list(data[key][k]), order)
                    self.assertTrue(key.endswith(str(len(args))))
            for blocks in data.values():
                self.assertEqual(len(blocks), BLOCKS)
                self.assertTrue(all(type(v) is int and v > 0 for r in blocks for v in r.values()))
                for i in range(6):
                    self.assertEqual(Counter(list(r)[i] for r in blocks), {n: BLOCKS//6 for n in NAMES})
                neighbors = Counter(pair for r in blocks for pair in pairwise(r))
                self.assertEqual(neighbors, {pair: BLOCKS//6 for pair in permutations(NAMES, 2)})

    def test_images(self):
        pins = {
            "seed": ("c955dfdc8d3d8526a95ce1c709b73cbd6aa0a545e83b39a31ae1cbf54a250cfb", 449, 2001),
            "gcc": ("a61f3518386e5039c441ec61f4eedde39b73c02cb6b1fb0e96ea066f2b297594", 454, 16160),
            "go": ("7b9202c3f47c58e494d2147eb643a4521b09929efab29aa40a95647bd01f3cd8", 374, 2394565),
            "difference": ("b6677233dc8e651b7919d9853d42105396f8812bee4b02ad4f3939ff8a9a6b5d", 450, 1955),
            "delta": ("04d0a54be02e076605305254180e62510bcad54b269715d4a22a72a9a77a34ea", 449, 1955),
            "split": ("af951187e4cb1f95ffa8b2efdfd7dfb6ad7385be482aca558d0498f7e6a0660a", 454, 1949),
        }
        rows = samples()
        enc = tiktoken.get_encoding("o200k_base")
        with tempfile.TemporaryDirectory(dir="build") as tmp:
            folder = Path(tmp)
            build(folder)
            self.assertEqual(digest(folder/"timer"),
                             "8a1ecea31f9f99e32a80d33402dd99cede171ae0909236a33985452db70518a2")
            for name in NAMES:
                image = folder/name
                check(image, [], rows, False)
                sha, tokens, size = pins[name]
                self.assertEqual((digest(image), image.stat().st_size), (sha, size))
                self.assertEqual(len(enc.encode(source(name))), tokens)
                if name in ("gcc", "go"):
                    continue
                src = folder/(name+".kn")
                self.assertEqual(subprocess.check_output(["build/metalfmt", src]), src.read_bytes())
                text = source(name).replace("total += solve(arg(pos, data));", "say(solve(arg(pos, data)));")
                src.write_text(text.replace("  var total;", "").replace("    say(total);", ""))
                for tool, arch, runner in (("./metal", "x86_64", []),
                                           ("./metal-cross", "aarch64", ["qemu-aarch64-static"])):
                    for flags in ([], ["--opt"]):
                        executable = folder/"individual"
                        cmd = [tool, "build", src, "--target", arch, "--io", *flags, "-o", executable]
                        subprocess.run(cmd, check=True, timeout=20)
                        before = digest(executable)
                        subprocess.run([*cmd, "--map"], check=True, timeout=20)
                        self.assertEqual(before, digest(executable))
                        check(executable, runner, rows, True)
