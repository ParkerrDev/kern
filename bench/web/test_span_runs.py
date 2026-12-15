"""Reject changed span measurements, control builds and replay inputs."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import span_report as report
from span_report import runs


class SpanTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.samples, cls.build, cls.versions = report.validate()

    def test_old_builds(self):
        for name in ("Prior","Base","Copy","C","Rust","AssemblyScript","Zig"):
            for key in ("modules","original"):
                with self.subTest(name=name, key=key):
                    data = deepcopy(self.build)
                    record = data[key][name]
                    if key == "modules":
                        record = record["driver"]
                    record["bytes"] += 1
                    with self.assertRaises(ValueError):
                        runs.controls(data)

    def test_replay(self):
        with TemporaryDirectory() as name, patch.object(runs,"HERE",Path(name)):
            (Path(name)/"builds.json").write_text(json.dumps(self.build))
            (Path(name)/"runs.json").write_text(json.dumps(self.samples["compiled"]))
            (Path(name)/"Slop.driver.wasm").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError,"Changed Slop driver"):
                runs.replay()

    def test_repeated_schedule(self):
        # Replace just one process. The rest of the repeat is still independent.
        repeat = deepcopy(self.samples["repeat"])
        trial = self.samples["compiled"]["engines"]["normal"]["node"]
        repeat["engines"]["normal"]["node"] = trial
        read = report.r.read
        with patch.object(report.r,"read",lambda p: repeat if p.parent.name=="repeat" else read(p)):
            with self.assertRaisesRegex(ValueError,"Duplicate run"):
                report.validate()

    def test_agreement(self):
        samples = {tag:deepcopy(self.samples[tag]) for tag in report.TESTS}
        for tag,data in samples.items():
            for side,trials in data["engines"].items():
                for engine,trial in trials.items():
                    for row in trial["results"].values():
                        for name,values in row["samples"].items():
                            time = 5
                            if name in ("Slop","Copy"):
                                time = 4 if engine != "firefox" else 6
                                if engine == "webkit" and name == "Copy":
                                    time = 3  # gap as large as the apparent lead
                                if engine == "chromium" and tag == "repeat" and side == "reversed":
                                    time = 7  # the pooled direction changes
                            values[:] = [time]*len(values)
        self.assertIn("| Total | 16 | 8 | 8 | 8 | 16 |", report.agreement(samples))

    def test_span_runs(self):
        for change in ("fields","version","trial","salt","source","checks","order","time"):
            with self.subTest(change=change):
                data = deepcopy(self.samples["compiled"])
                trial = data["engines"]["normal"]["node"]
                row = trial["results"]["block"]
                if change == "fields":
                    data["modes"]["block"][1] -= 1
                elif change == "version":
                    trial["version"] += "-unknown"
                elif change == "trial":
                    del data["engines"]["reversed"]["webkit"]
                elif change == "salt":
                    row["salts"][0] ^= 1
                elif change == "source":
                    data["sources"]["span_runs.py"]["bytes"] += 1
                elif change == "checks":
                    trial["checks"] -= 1
                elif change == "order":
                    row["order"][0].reverse()
                else:
                    row["samples"]["Base"][0] = float("inf")
                with self.assertRaises(ValueError):
                    report.r.check_run(data, self.versions.copy(), runs.NAMES,
                                       runs.MODES, runs.sources, runs.ROUNDS, False)


if __name__ == "__main__":
    unittest.main()
