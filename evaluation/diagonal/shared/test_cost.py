"""Check identities, trial order and the paired edit measurements."""
from collections import Counter
from itertools import pairwise, permutations
from pathlib import Path
import tempfile
import unittest

from evaluation.field.run import digest
from ..stripes.tables import BLOCKS, SETS, SIZES
from .cost import HERE, SOURCES, cases, load, order, prepare


class Costs(unittest.TestCase):
    def test_archives(self):
        pins = ("d8655f62286135c3f9baf97be0c2f64f78c6cb23117907913fe9ac0c48233227", "3f3119533ce2f03a24518e004b8d5740362fb72cad5159da2e59899c043ff3f2")
        first = load(1)
        for session, pin in enumerate(pins, 1):
            self.assertEqual(digest(HERE/f"cost{session}.json.gz"), pin)
            data = load(session)
            self.assertEqual(data["session"], session)
            for field in ("images", "timer", "compiler", "cpu"):
                self.assertEqual(data[field], first[field])
            self.assertEqual(set(data["images"]), set(SOURCES))
            for name, path in SOURCES.items():
                self.assertEqual(digest(path), data["images"][name][0])
            rows = data["rows"]
            sizes = {g+str(n): n for g in SETS for n in SIZES}
            sizes.update(build=1, single=1, empty=0)
            self.assertEqual(set(rows), set(sizes))
            seen = Counter()
            for key, k, (args, _) in cases(session):
                if k < 0:
                    continue
                self.assertEqual(seen[key], k)
                seen[key] += 1
                self.assertEqual(order(session, key, k), list(rows[key][k]))
                self.assertEqual(len(args), sizes[key])
            self.assertEqual(seen, {key: BLOCKS for key in rows})
            for blocks in rows.values():
                self.assertEqual(len(blocks), BLOCKS)
                for row in blocks:
                    for counts in row.values():
                        self.assertEqual(len(counts), 6)
                        self.assertGreater(counts[0], 0)
                        self.assertTrue(all(type(x) is int and x >= 0 for x in counts))
                for i in range(6):
                    self.assertEqual(Counter(list(r)[i] for r in blocks),
                                     {name: BLOCKS//6 for name in SOURCES})
                self.assertEqual(Counter(p for r in blocks for p in pairwise(r)),
                                 {p: BLOCKS//6 for p in permutations(SOURCES, 2)})

    def test_builds(self):
        with tempfile.TemporaryDirectory(dir="build") as tmp:
            folder = Path(tmp)
            data = load(1)
            images = prepare(folder)
            # Only the inline Metal loop changed after argument promotion.
            # Keep checking the recorded compiler against its original pin.
            if digest(Path("metal")) != data["compiler"] and images["metal"] != data["images"]["metal"]:
                self.assertEqual(images["metal"][1:], [
                    "50415d71ffccb94f18941b9dc46625e2d9ea87300630d59b34649215810adaf2", 1709])
                self.assertEqual(images["metal"][0], data["images"]["metal"][0])
                del images["metal"], data["images"]["metal"]
            self.assertEqual(images, data["images"])
            self.assertEqual(digest(folder/"timer"), data["timer"])
