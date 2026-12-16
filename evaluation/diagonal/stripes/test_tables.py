"""Replay every scheduled answer, paired order and byte-table image identity."""
from collections import Counter
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from evaluation.arithmetic.run import FILL_NAMES, trials
from evaluation.field.run import digest
from .study import HERE
from .tables import BLOCKS, SETS, SIZES, batches, samples


class Tables(unittest.TestCase):
    def test_inputs(self):
        groups = {group: {text for text, _ in samples(group)} for group in SETS}
        self.assertEqual(len(set.union(*groups.values())), 120)
        for group, strings in groups.items():
            self.assertEqual(len(strings), 40)
            for text in strings:
                self.assertLessEqual(len(text), 256)
                self.assertEqual(len(text)//2 > 64, group == "long")

    def test_sessions(self):
        prior = json.loads((HERE / "registers1.json").read_text())
        identity = {}
        for session, pin in enumerate((
            "3f5a91f13063e5b80dae099711a9db01f9dab0e57ccab461e7b9adbfdffa6e26",
            "63c7b8c7efcc3a107d48570469df711c66a3148194ab0711ac7ca7c3ff707182",
        ), 1):
            path = HERE / f"tables{session}.json"
            self.assertEqual(digest(path), pin)
            data = json.loads(path.read_text())
            self.assertEqual(data["session"], session)
            self.assertEqual(data["host_observation"]["acceptance"], "NOT_RUN")
            self.assertEqual(data["prior"], prior["metal"])
            self.assertNotEqual(data["prior"], data["metal"])
            for key in ("programs", "prior", "metal", "cpu", "nice", "timer", "go", "gcc",
                        "encoding", "tiktoken", "columns", "batch_columns"):
                self.assertEqual(data[key], identity.setdefault(key, data[key]))
            items = data["programs"]["edit"]
            old = prior["programs"]["edit"]
            self.assertEqual(items["prior.kn"], old["fast.kn"])
            self.assertEqual(items["fast.kn"]["bytes"], items["prior.kn"]["bytes"]-37)
            for name in FILL_NAMES.values():
                self.assertEqual(items[name]["source"], old[name]["source"])
                self.assertEqual(items[name]["tokens"], old[name]["tokens"])
            field = [(t, ph, k, name, y) for t, ph, k, name, _, y
                     in trials(session, fill=True, tasks=("edit",))]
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
        data = json.loads((HERE / "tables1.json").read_text())
        if digest(Path("metal")) != data["metal"]:
            self.skipTest("requires the measured compiler")
        with tempfile.TemporaryDirectory(dir="build") as tmp:
            exe = Path(tmp) / "stripe"
            for flags in ([], ["--map"]):
                subprocess.run(["./metal", "build", HERE / "stripe.kn", "--io", "--opt",
                                *flags, "-o", exe], check=True, timeout=20)
                self.assertEqual(digest(exe), data["programs"]["edit"]["fast.kn"]["artifact"])
