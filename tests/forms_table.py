"""Round trips through independent readers and the SQLite engine."""
import csv
import io
import json
import sqlite3
import unittest
from contextlib import closing

from forms.table import (
    MAX_BYTES,
    MAX_ROWS,
    Table,
    encode,
    parse,
    to_csv,
    to_json,
    to_sqlite,
)


class TableTests(unittest.TestCase):
    def test_repeated_cells_and_nulls(self):
        table = parse('\n  id\tarea\tvalue\n  1 east ~\n  2 ^ ^\n  3 north 37\n  4 ^ ^\n')
        self.assertEqual(table.columns, ("id", "area", "value"))
        self.assertEqual(table.rows, ((1, "east", None), (2, "east", None),
                                      (3, "north", 37), (4, "north", 37)))
        self.assertEqual(encode(table), "id area value\n1 east ~\n2 ^ ~\n3 north 37\n4 ^ ^")
        self.assertEqual(parse(encode(table)), table)

    def test_escaped_text_and_reserved_cells(self):
        text = ('123', '~', '^', '', 'mixed Å', 'a,b', 'c"d', 'tab\t', 'two\r\nlines',
                '\u2028', '}', '{', 'a\\b', '𐀀')
        table = Table(("label",), tuple((v,) for v in text))
        self.assertEqual(parse(encode(table)), table)
        self.assertEqual(parse('label\r\n"\\ud800\\udc00"\r\n').rows, (('𐀀',),))
        self.assertEqual(json.loads(to_json(table)), [{"label": v} for v in text])
        rows = csv.reader(io.StringIO(to_csv(table), newline=""), strict=True)
        self.assertEqual(list(rows), [["label"], *[[v] for v in text]])

    def test_csv_nulls_do_not_drop_rows(self):
        table = parse('label\n""\n~\n^')
        self.assertEqual(to_csv(table), 'label\r\n""\r\n\r\n\r\n')
        self.assertEqual(json.loads(to_json(table)), [{"label": ""}, {"label": None}, {"label": None}])

    def test_integer_endpoints_and_sqlite_types(self):
        low, high = -(1 << 63), (1 << 63) - 1
        table = parse(f'select tag unused\n{low} "001" ~\n{high} "O\'Neil" ^')
        self.assertEqual([row["select"] for row in json.loads(to_json(table))], [low, high])
        with closing(to_sqlite(table, "order")) as db:
            records = db.execute('SELECT * FROM "order" ORDER BY "select"').fetchall()
            self.assertEqual(records, [(low, "001", None), (high, "O'Neil", None)])
            columns = db.execute('PRAGMA table_info("order")')
            self.assertEqual([c[2] for c in columns], ["INTEGER", "TEXT", "ANY"])
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute('INSERT INTO "order" ("select") VALUES (?)', ("oops",))

    def test_sql_aggregate_and_connection_isolation(self):
        table = parse('item qty\napples 23\n^ -4\npears 2\n^ ~')
        with closing(to_sqlite(table)) as a, closing(to_sqlite(table)) as b:
            a.execute("DELETE FROM data")
            totals = b.execute("SELECT item, sum(qty) FROM data GROUP BY item ORDER BY item")
            self.assertEqual(totals.fetchall(), [("apples", 19), ("pears", 2)])
        for name in ('x"y', "sqlite_cache", "bad-name"):
            with self.assertRaises(ValueError):
                to_sqlite(table, name)

    def test_malformed_cells_and_headers(self):
        for body in ("", "A", "a a", "1st", "a,\tb", "x y\n1", "x y\n1 2 3",
                     "x\n1\n\n2", "x\n^", "x\n1\n~\nword", 'x\n"1"\n1',
                     'x y\n"a""b"', 'x\n"unterminated', 'x\n"\\q"', 'x\n"\\u0000"',
                     'x\n"\\uDC00"', "x\n01", "x\n-0", "x\n+1", "x\n1e6", "x\n1.5",
                     f"x\n{1 << 63}", f"x\n{-1 - (1 << 63)}", "x\n" + "9" * 5000):
            with self.subTest(body=body[:32]), self.assertRaises(ValueError):
                parse(body)
        with self.assertRaisesRegex(ValueError, "line 3 column total"):
            parse("id total\n1 100\n2 invalid")

    def test_direct_construction_cannot_skip_validation(self):
        for value in (False, bytearray(b"x"), [], 1 << 63, -(1 << 63) - 1):
            with self.subTest(value=value), self.assertRaises(ValueError):
                Table(("x",), ((value,),))
        # Stored tables also hold bytes and binary64 cells, which have no text form.
        self.assertEqual(Table(("x", "y"), ((b"x", 1.5),)).types, ("BYTES", "REAL"))
        with self.assertRaises(ValueError):
            Table(("x",), ((b"x",), (1.5,)))
        with self.assertRaises(ValueError):
            Table(("x",), ([1],))

    def test_bounds_before_and_after_repetition(self):
        with self.assertRaises(ValueError):
            parse("x" + "\n1" * (MAX_ROWS + 1))
        with self.assertRaises(ValueError):
            parse(" ".join(f"x{i}" for i in range(65)))
        with self.assertRaises(ValueError):
            parse("a b c d e" + "\n1 2 3 4 5" * MAX_ROWS)
        with self.assertRaisesRegex(ValueError, "expanded"):
            parse("x\n" + "a" * (MAX_BYTES // 128) + "\n^" * 127)
        with self.assertRaisesRegex(ValueError, "UTF-8"):
            parse('x\n"' + "é" * (MAX_BYTES // 2) + '"')
