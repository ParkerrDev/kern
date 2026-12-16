"""Check paired register runs against the archived inputs and source programs."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from evaluation.arithmetic.run import trials
from evaluation.field.run import digest
from .registers import BOARD, DRIVERS, HERE, VERSIONS, schedule


class Registers(unittest.TestCase):
    def test_sessions(self):
        old = json.loads((HERE / "run1.json").read_text())
        inputs = json.loads((BOARD / "results.json").read_text())["inputs"]
        reference = {}
        for session, pin in enumerate((
            "a815872b0ab54386f60966db3a5c6bd1918409703161ad755f45dab93fba82f8",
            "11f467b25dccab8df170e23041c7077dd7586633ddbadf28528f489ea48c4396",
        ), 1):
            path = HERE / f"registers{session}.json"
            self.assertEqual(digest(path), pin)
            data = json.loads(path.read_text())
            self.assertEqual(data["session"], session)
            self.assertEqual(data["host_observation"]["acceptance"], "NOT_RUN")
            self.assertEqual(data["prior"], old["metal"])
            self.assertNotEqual(data["prior"], data["metal"])
            for key in ("programs", "prior", "metal", "cpu", "nice", "timer", "go", "gcc",
                        "encoding", "tiktoken", "columns"):
                self.assertEqual(data[key], reference.setdefault(key, data[key]))
            programs = data["programs"]["edit"]
            self.assertEqual(programs["prior.kn"], old["programs"]["edit"]["stripe.kn"])
            for name, record in programs.items():
                stripe = old["programs"]["edit"]["stripe"+Path(name).suffix]
                for key in ("tokens", "source"):
                    self.assertEqual(record[key], stripe[key])
            expected = [(t, ph, k, name, y) for t, ph, k, name, _, y
                        in trials(session, fill=True, tasks=("edit",))]
            self.assertEqual(len(expected), 292)
            self.assertEqual([(*r[:4], r[-1]) for r in data["runs"]], expected)
            self.assertTrue(all(len(r) == 11 and r[4] > 0 for r in data["runs"]))
            drivers = data["drivers"]
            self.assertEqual(drivers["inputs"], inputs)
            for key in ("images", "timer", "columns"):
                self.assertEqual(drivers[key], reference.setdefault("driver"+key, drivers[key]))
            expected = [(k, name, mode, seed, version, inputs[str(seed)]["expected"][mode])
                        for k, name, mode, seed, version in schedule(session)]
            self.assertEqual(len(expected), 380)
            self.assertEqual([(*r[:5], r[-1]) for r in drivers["runs"]], expected)
            self.assertTrue(all(len(r) == 9 and r[5] > 0 for r in drivers["runs"]))
            for name in DRIVERS:
                image = drivers["images"][name]
                self.assertEqual(image["source"], digest(BOARD / (name+".kn")))
                self.assertLess(image["current"]["bytes"], image["prior"]["bytes"])
                for mode in range(5):
                    rows = [v for k, d, m, _, v, _ in expected if k >= 0 and (d, m) == (name, mode)]
                    for version in VERSIONS:
                        self.assertEqual(rows[::2].count(version), 9)

    def test_current_images(self):
        data = json.loads((HERE / "registers1.json").read_text())
        if digest(Path("metal")) != data["metal"]:
            self.skipTest("requires the measured compiler")
        sources = {BOARD / (name+".kn"): data["drivers"]["images"][name]["current"]
                   for name in DRIVERS}
        sources[HERE / "stripe.kn"] = data["programs"]["edit"]["fast.kn"]
        with tempfile.TemporaryDirectory(dir="build") as tmp:
            exe = Path(tmp) / "out"
            for src, record in sources.items():
                for flags in ([], ["--map"]):
                    subprocess.run(["./metal", "build", src, "--opt", "--io", *flags, "-o", exe],
                                   check=True, timeout=20)
                    self.assertEqual(digest(exe), record["artifact"])
