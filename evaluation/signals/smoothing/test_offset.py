"""Replay every scheduled answer, paired order and smoothing image identity."""
from collections import Counter
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from evaluation.arithmetic.run import FILL_NAMES, trials
from evaluation.field.run import digest
from .run import HERE, TASK
from .summary import archive
from .offset import BLOCKS, SETS, SIZES, batches


class Offset(unittest.TestCase):
    def test_sessions(self):
        pins = ("44ad31a51a0f37e3eee4103f5e811406eb1f77a25e2bd76029a5a63f8987a9e6",
                "98f04a832867e5c692a1ccae46835dc61bb048f15befc49d95d00c0e7f0b95ce")
        prior = archive("run", 1)["programs"][TASK]
        identity = {}
        for session, pin in enumerate(pins, 1):
            path = HERE / f"offset{session}.json"
            self.assertEqual(digest(path), pin)
            data = json.loads(path.read_text())
            self.assertEqual(data["session"], session)
            self.assertEqual(data["host_observation"]["acceptance"], "NOT_RUN")
            self.assertEqual(data["prior"], "5ecf5b5584931deb2bc48e1d0b1e01285bff5c1b11d4db006a400747556cf3ff")
            self.assertNotEqual(data["prior"], data["metal"])
            for key in ("programs", "prior", "metal", "cpu", "nice", "timer", "go", "gcc",
                        "encoding", "tiktoken", "columns", "batch_columns"):
                self.assertEqual(data[key], identity.setdefault(key, data[key]))
            items = data["programs"][TASK]
            self.assertEqual(items["prior.kn"], prior["shared.kn"])
            self.assertEqual(items["fast.kn"]["bytes"], items["prior.kn"]["bytes"]-18)
            for name in FILL_NAMES.values():
                source = "shared." + name.split(".")[1]
                self.assertEqual(items[name]["source"], digest(HERE / source))
                self.assertEqual(items[name]["tokens"], prior[source]["tokens"])
            field = [(t, ph, k, name, y) for t, ph, k, name, _, y
                     in trials(session, fill=True, tasks=(TASK,))]
            extra = [(g, n, k, name, y) for g, n, k, name, _, y in batches(session)]
            for key, expected, count in (("runs", field, 292), ("batches", extra, 1176)):
                self.assertEqual(len(expected), count)
                self.assertEqual([(*r[:4], r[-1]) for r in data[key]], expected)
                self.assertTrue(all(len(r) == 11 and r[4] > 0 for r in data[key]))
            for group in SETS:
                for size in SIZES:
                    labels = [tool for g, n, k, tool, _ in extra if (g, n) == (group, size) and k >= 0]
                    for position in range(4):
                        self.assertEqual(Counter(labels[position::4]),
                                         {tool: BLOCKS//4 for tool in FILL_NAMES.values()})

    def test_image(self):
        data = archive("offset", 1)
        compilers = {data["metal"]: "fast.kn", data["prior"]: "prior.kn"}
        name = compilers.get(digest(Path("metal")))
        if not name:
            self.skipTest("requires either measured compiler")
        with tempfile.TemporaryDirectory(dir="build") as tmp:
            exe = Path(tmp) / "shared"
            for flags in ([], ["--map"]):
                subprocess.run(["./metal", "build", HERE / "shared.kn", "--io", "--opt",
                                *flags, "-o", exe], check=True, timeout=20)
                self.assertEqual(digest(exe), data["programs"][TASK][name]["artifact"])
