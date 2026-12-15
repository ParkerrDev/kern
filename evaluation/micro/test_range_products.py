"""Local paired compiler observations and archive controls."""
from unittest import TestCase

from evaluation.micro import range_products as study


class RangeProducts(TestCase):
    def test_replay(self):
        data = study.load()
        result = study.analyze(data)
        self.assertEqual(sum(len(row) for b in data["blocks"] for row in b.values()), 924)
        self.assertEqual(result["family_size"], 42)
        self.assertEqual(result["draws"], 10000)
        for key, (body, count) in data["inputs"].items():
            self.assertEqual(study.source(body, count).count("fn "), count)
            for value in study.SAMPLES:
                self.assertTrue(study.MIN <= study.expected(key, value) <= study.MAX)
            for unit in ("wall_ms", "cpu_ms", "peak_kib"):
                cell = result["cells"][key+"/"+unit]
                self.assertEqual(cell["candidate"]["n"], 31)
                self.assertEqual(cell["baseline"]["n"], 31)

    def test_malformed(self):
        data = study.load()
        first, *others = data["blocks"]
        wrong = {k: dict(reversed(list(pair.items()))) for k, pair in first.items()}
        for bad in ({"acceptance": "PASS"}, {"seed": 0}, {"blocks": others},
                    {"blocks": [wrong, *others]}, {"outputs": {}}):
            with self.assertRaises(ValueError):
                study.analyze({**data, **bad})
