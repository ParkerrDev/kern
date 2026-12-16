"""Replay paired schedules and check source, artifact and compiler identities."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

import tiktoken

from evaluation.arithmetic.run import FILL_NAMES, trials
from evaluation.field.run import digest
from .bounded import HERE

PINS = {
    "bounded-column1.json": "6ecbcf4e7e19acf046c32abad8b8157484421f3ca0f1ab16dc406992cb4b77ae",
    "bounded-column2.json": "eefe66afad38d12e18995a4e7d0d8307ad4b7147972d9f1ef9b151a382caf7bc",
    "bounded-held1.json": "0e91cf35fee6d99e044f495d55648153e592a5e373382ddec78ed3b7586e4eb0",
    "bounded-held2.json": "72e5464dc211f349317e9732f477f93a1a55c825ffd059dcd2a6af2d43637ec6",
}


class Bounded(unittest.TestCase):
    def test_sessions(self):
        enc = tiktoken.get_encoding("o200k_base")
        reference = {}
        programs = {}
        for session in (1, 2):
            expected = [(t, ph, k, name, y) for t, ph, k, name, _, y
                        in trials(session, fill=True, tasks=("edit",))]
            self.assertEqual(len(expected), 292)
            for form in ("column", "held"):
                path = HERE / f"bounded-{form}{session}.json"
                self.assertEqual(digest(path), PINS[path.name])
                data = json.loads(path.read_text())
                self.assertEqual((data["session"], data["form"]), (session, form))
                self.assertEqual(data["host_observation"]["acceptance"], "NOT_RUN")
                self.assertEqual(data["encoding"], enc.name)
                self.assertNotEqual(data["metal"], data["prior"])
                for key in ("prior", "metal", "gcc", "go", "timer", "cpu", "nice", "tiktoken", "columns"):
                    self.assertEqual(data[key], reference.setdefault(key, data[key]))
                self.assertEqual([(*r[:4], r[-1]) for r in data["runs"]], expected)
                self.assertTrue(all(len(r) == 11 and r[4] > 0 for r in data["runs"]))
                items = data["programs"]["edit"]
                self.assertEqual(items, programs.setdefault(form, items))
                self.assertEqual(set(items), set(FILL_NAMES.values()))
                for name, record in items.items():
                    source = HERE / (form + Path(name).suffix)
                    self.assertEqual(record["source"], digest(source))
                    self.assertEqual(record["tokens"], len(enc.encode(source.read_text())))
                self.assertLess(items["fast.kn"]["tokens"], items["fast.c"]["tokens"])
                self.assertEqual(items["prior.kn"]["bytes"] - items["fast.kn"]["bytes"], 8)
                if session == 1 and digest(Path("metal")) == data["metal"]:
                    with tempfile.TemporaryDirectory(dir="build") as tmp:
                        exe = Path(tmp) / "edit"
                        subprocess.run(["./metal", "build", HERE / (form + ".kn"), "--opt", "--io",
                                        "-o", exe], check=True, timeout=20)
                        self.assertEqual(digest(exe), items["fast.kn"]["artifact"])
