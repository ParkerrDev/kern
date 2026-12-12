"""CPU-only regression tests for the proposed public GPU fixtures."""
from array import array
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import trial


class GPUFixtures(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        work = tempfile.TemporaryDirectory()
        cls.addClassCleanup(work.cleanup)
        cls.out = Path(work.name)
        cls.matrix = trial.build_oracle(cls.out)
        cls.rows = [trial.fixture(case, cls.out, cls.matrix) for case in trial.cases()]

    def test_inventory_and_digests(self):
        self.assertEqual([f["case_id"] for f in self.rows],
                         [f"BS-GPU-{i:04}" for i in range(1, 21)])
        self.assertEqual(sum(f["comparison"] == "cuda_cpp" for f in self.rows), 15)
        for f in self.rows:
            self.assertEqual(trial.digest(trial.canonical({k: v for k, v in f.items()
                                                          if k != "fixture_digest"})),
                             f["fixture_digest"])
            for suffix, field in [("in", "input_digest"), ("expected", "expected_digest")]:
                content = (self.out / f"{f['case_id']}.{suffix}").read_bytes()
                self.assertEqual(trial.digest(content), f[field])
        self.assertEqual(self.rows[0], trial.fixture(trial.cases()[0], self.out, self.matrix))

    def test_arithmetic(self):
        source = array("i", [3, -1, -4, 2, -2, 0, 1, 2])
        cases = [("vector_add", source, [1, -1, -3, 4]),
                 ("cumulative_change", source, [1, 0, -3, 1]),
                 ("bounded_reduction", source[:4], [0]),
                 ("prefix_scan", source[:4], [3, 2, -2, 0])]
        for op, values, expected in cases:
            self.assertEqual(trial.oracle(op, 4, values, self.matrix), array("i", expected).tobytes())

    def test_dense_reference(self):
        n = 32
        source = trial.inputs("independent", 1, n * n, 2)
        observed = trial.oracle("tiled_matmul", n * n, source, self.matrix)
        expected = array("i", (sum(source[i*n + k] * source[n*n + k*n + j] for k in range(n))
                               for i in range(n) for j in range(n)))
        self.assertEqual(observed, expected.tobytes())

    def test_invalid_inputs(self):
        for data in (b"", array("i", [20] * 2048).tobytes(), bytes(8193)):
            result = subprocess.run([self.matrix, "32"], input=data, capture_output=True, timeout=10)
            self.assertEqual((result.returncode, result.stdout), (65, b""))
        for n in (0, 1048577):
            with self.assertRaises(ValueError):
                trial.inputs("size", 1, n, 1)

    def test_trace_controls(self):
        for index, expected in [(15, ["BOUNDS", "OK"]), (16, ["LIFETIME", "OK"]),
                                (17, ["BARRIER", "RACE", "OK"])]:
            encoded = (self.out / f"BS-GPU-{index:04}.expected").read_bytes()
            self.assertEqual(json.loads(encoded), expected)

    def test_busy_device(self):
        ready = {"compute_cap": "8.9", "compute_mode": "Default", "compute_clients": 0,
                 "memory.free": "760", "utilization.gpu": "0"}
        trial.available(ready)
        for patch_data in [{"compute_mode": "Exclusive_Process", "compute_clients": 1},
                           {"compute_mode": "Prohibited"}, {"compute_cap": "9.0"},
                           {"memory.free": "64"}, {"utilization.gpu": "99"}]:
            with self.assertRaises(trial.DeviceBlocked):
                trial.available({**ready, **patch_data})

    def test_reject_wrong_device_output(self):
        (self.out / "comparator.cubin").write_bytes(b"test")
        for data in (b"other", b"test" + bytes(4096)):
            with patch.object(trial, "run", return_value=data), self.assertRaises(ValueError):
                trial.compare(self.out, self.rows[:1])


if __name__ == "__main__":
    unittest.main(verbosity=2)
