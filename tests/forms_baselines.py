"""Check the table pilot's independently decoded values and failure cases."""
import csv
import io
import json
import unittest
from unittest.mock import patch

from bench import form_tables
from forms.table import Table, parse


class TableBaselines(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = dict(form_tables.samples())

    def test_interchange(self):
        self.assertGreaterEqual(len(self.cases), 10)
        for name, versions in self.cases.items():
            with self.subTest(name=name):
                self.assertEqual(set(versions), {"Kern", "CSV", "JSON", "JSON rows", "JSONL", "TOON"})
                columns, *rows = json.loads(versions["JSON rows"])
                records = [dict(zip(columns, row, strict=True)) for row in rows]
                self.assertEqual(json.loads(versions["JSON"]), records)
                self.assertEqual([json.loads(line) for line in versions["JSONL"].split("\n")], records)
                self.assertEqual(parse(versions["Kern"]).rows, tuple(map(tuple, rows)))
                csv_rows = list(csv.reader(io.StringIO(versions["CSV"], newline="")))
                self.assertEqual(csv_rows[0], columns)
                self.assertEqual(csv_rows[1:], [["" if cell is None else str(cell) for cell in row]
                                               for row in rows])

    def test_order_is_the_only_difference(self):
        grouped = parse(self.cases["grouped"]["Kern"])
        alternating = parse(self.cases["alternating"]["Kern"])
        self.assertEqual(grouped.columns, alternating.columns)
        self.assertNotEqual(grouped.rows, alternating.rows)
        self.assertCountEqual(grouped.rows, alternating.rows)

    def test_ambiguous_text_is_rejected(self):
        sample = Table(("x",), (("",), (None,)))
        with self.assertRaisesRegex(ValueError, "CSV"):
            list(form_tables.samples([("ambiguous", sample)]))

    def test_rejects_silent_numeric_rounding(self):
        sample = Table(("x",), ((2**53+1,),))
        with self.assertRaisesRegex(ValueError, "TOON"):
            list(form_tables.samples([("precision", sample)]))

    def test_rejects_lost_string_type(self):
        sample = Table(("x",), (("42",),))
        with patch.object(form_tables, "encode", return_value="x\n42"), self.assertRaisesRegex(ValueError, "Kern"):
            list(form_tables.samples([("type", sample)]))
