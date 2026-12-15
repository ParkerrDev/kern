"""Guard the measured arithmetic changes, duplicate controls and repeat."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import sum_report as report
from sum_report import runs


class SumTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.samples, cls.build, _ = report.validate()

    def test_historical_sdk(self):
        from footprint import verify
        _, current = verify()
        previous = report.previous_sdk(current)
        for name in ("count.wasm","count-vector.wasm","linecount-chunks.wasm","linecount-chunks-vector.wasm"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                report.previous_sdk({**current,name:previous[name]})
        for name in ("columns-chunks.wasm","columns-chunks-vector.wasm",
                     "filters-batch.wasm","filters-batch-simd.wasm"):
            with self.subTest(missing=name), self.assertRaises(ValueError):
                report.previous_sdk({k:v for k,v in current.items() if k!=name})
        with self.assertRaises(ValueError):
            report.previous_sdk({**current,"extra.wasm":current["count.wasm"]})
        changed = deepcopy(current)
        changed["ripples.wasm"]["bytes"] -= 1
        with self.assertRaises(ValueError):
            report.previous_sdk(changed)

    def test_inputs(self):
        for change in ("probe","selected","duplicate","row","salt","lost","source","repeat","peer","native"):
            with self.subTest(change=change):
                data = deepcopy(self.samples)
                build = deepcopy(self.build)
                probe = data["probes"]["modules"]
                trial = data["compiled"]["engines"]["normal"]["node"]
                row = trial["results"]["aligned"]
                if change == "probe":
                    probe["Left"] = probe["Right"]
                elif change == "selected":
                    probe["Both"],probe["Together"] = probe["Together"],probe["Both"]
                elif change == "duplicate":
                    probe["Copy"] = probe["Left"]
                elif change == "row":
                    data["compiled"]["modes"]["two"][0] += 1
                elif change == "salt":
                    row["salts"][1] += 1
                elif change == "lost":
                    row["samples"]["Slop"].pop()
                elif change == "source":
                    data["probes"]["sources"]["sum_probes.py"]["bytes"] += 1
                elif change == "repeat":
                    data["repeat"]["engines"]["normal"]["node"] = trial
                elif change == "peer":
                    build["original"]["AssemblyScript"]["bytes"] += 1
                else:
                    build["native"]["Prior"]["driver"]["bytes"] += 1

                def read(path):
                    return build if path.name=="builds.json" else data[path.parent.name]

                with patch.object(report.r,"read",read), self.assertRaises(ValueError):
                    report.validate()

    def test_repeat_requires_identical_driver(self):
        with TemporaryDirectory() as name, patch.object(runs,"HERE",Path(name)):
            (runs.HERE/"builds.json").write_text(json.dumps(self.build))
            (runs.HERE/"runs.json").write_text(json.dumps(self.samples["compiled"]))
            (runs.HERE/"Slop.driver.wasm").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError,"Changed Slop driver"):
                runs.replay()


if __name__ == "__main__":
    unittest.main()
