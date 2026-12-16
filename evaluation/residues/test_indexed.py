"""Check the published observations, call schedule and table against the archived suite."""
import contextlib
from hashlib import sha256
import io
import json
from pathlib import Path
from statistics import median, quantiles
import unittest

from .indexed import NAMES, WORK, verify

HERE = Path(__file__).parent
DATA = HERE / "indexed.json"


def table(data):
    lines = ["| Task | Inputs | Implementation | Elapsed ms | CPU ms | Peak KiB | CPU ratio |",
             "| --- | ---: | --- | ---: | ---: | ---: | ---: |"]
    for task, count in WORK:
        n = count * 40
        rows = {(r[0], r[3], r[4]): r for r in data["rows"]
                if r[1:3] == [task, n] and r[3] >= 0}
        for name in NAMES:
            own = [rows[session, block, name] for session in (1, 2) for block in range(12)]
            paired = [rows[r[0], r[3], "after"][7] / r[7] for r in own]
            elapsed = median(r[6] for r in own) / 1e6
            cpu = median(r[7] for r in own) / 1e3
            peak = median(r[8] for r in own)
            lower, ratio, upper = quantiles(paired, n=4, method="inclusive")
            label = {"before": "Previous Metal", "after": "New Metal"}.get(name, name)
            lines.append(f"| {task} | {n} | {label} | {elapsed:.4f} | {cpu:.4f} | {peak:g} | "
                         f"{ratio:.3f} ({lower:.3f}, {upper:.3f}) |")
    return "\n".join(lines)


class Indexed(unittest.TestCase):
    def test_replay(self):
        raw = DATA.read_bytes()
        self.assertEqual(sha256(raw).hexdigest(),
                         "d35c9b3afeb377a3a208683ccf63d428c2767d6b5d9b623051a2c36a0cc803c3")
        data = json.loads(raw)
        with contextlib.redirect_stdout(io.StringIO()):
            verify(data)
        self.assertEqual(len(data["rows"]), 624)
        self.assertEqual(sum(r[2] for r in data["rows"] if r[3] >= 0), 253440)
        self.assertEqual(data["sizes"], {"before": 27543, "after": 27504})
        self.assertIn(table(data), (HERE / "indexed.md").read_text())

    def test_controls(self):
        data = json.loads(DATA.read_bytes())
        for k in (3, 5, 6):
            with self.subTest(column=k):
                changed = json.loads(DATA.read_bytes())
                changed["rows"][-1][k] = 0
                with self.assertRaises(ValueError):
                    verify(changed)
        data["tools"]["ZeroLang"] = "0" * 64
        with self.assertRaises(ValueError):
            verify(data)
