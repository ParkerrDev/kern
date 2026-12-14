"""Check both implementations against their own controls and units."""
from copy import deepcopy
import json
import unittest

from radii import NAMES, PASSES
from radii_report import ARCHIVE, changes, controls


class DistanceTests(unittest.TestCase):
    def test_identities(self):
        scene = json.loads((ARCHIVE / "scene.json").read_text())
        hashes, entries = scene["sha256"], scene["entries"]
        controls(hashes, entries)
        for name in ("Slop distance", "Rust lookup", "Copy lookup", "Copy distance",
                     "Hoisted lookup", "Hoisted relaxed", "Slop relaxed"):
            broken = hashes.copy()
            broken[name] = hashes["Slop lookup" if name != "Copy lookup" else "Rust lookup"]
            with self.subTest(name=name), self.assertRaises(ValueError):
                controls(broken, entries)
        changed = deepcopy(entries)
        changed["Rust distance"] += "x"
        with self.assertRaises(ValueError):
            controls(hashes, changed)

    def test_per_language(self):
        n = PASSES["scene"]
        samples = {name:[n]*3 for name in NAMES}
        samples["Slop distance"] = [n/2, n/2, n]
        samples["C lookup"] = [n/4, n, n/2]
        samples["Hoisted relaxed"] = [2*n]*3
        times, pairs, relaxed = changes([("scene","node",samples,{})])
        self.assertIn("| -50.00% | +100.00% | equal |", times)
        self.assertIn("| 2/1/0 | 0/1/2 | 0/3/0 |", pairs)
        self.assertIn("| 1.000000 | 2.000000 | 3/0/0 | 2/1/0 |", relaxed)


if __name__ == "__main__":
    unittest.main()
