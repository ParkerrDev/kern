"""Compare Kern form queries with independent SQLite plans."""
import random
import sqlite3
import unittest
from contextlib import closing

from forms.query import evaluate, evaluate_stored
from forms.storage import encode
from forms.table import Table, parse, to_sqlite


class Queries(unittest.TestCase):
    def test_seeded_sqlite_comparisons(self):
        rng = random.Random(839)
        labels = [None, "", "apple", "À", "東京", "apple", "A B", "🍐"]
        for size in (0, 1, 2, 3, 8, 37, 100):
            rows = tuple((i, rng.choice(labels), rng.choice((None, -2, 0, 2, 5)))
                         for i in range(size))
            source = Table(("id", "item", "qty"), rows)
            data = encode(source)
            with closing(to_sqlite(source)) as db:
                for body, sql in (
                    ("*", "SELECT * FROM data ORDER BY rowid"),
                    ("?qty>=0 ?qty<5 id qty -qty",
                     "SELECT id, qty FROM data WHERE qty>=0 AND qty<5 ORDER BY qty DESC, rowid"),
                    ("?item!=apple item id +item -id",
                     "SELECT item, id FROM data WHERE item!='apple' ORDER BY item, id DESC"),
                    ('?item="A B" qty', "SELECT qty FROM data WHERE item='A B' ORDER BY rowid"),
                    ("?qty=~ *", "SELECT * FROM data WHERE qty IS NULL ORDER BY rowid"),
                    ("?item!=~ ?qty<=2 item qty",
                     "SELECT item, qty FROM data WHERE item IS NOT NULL AND qty<=2 ORDER BY rowid"),
                    ("sum(qty) min(item) max(qty) count(qty) count()",
                     "SELECT sum(qty), min(item), max(qty), count(qty), count(*) FROM data"),
                    ("item sum(qty) count() -sum_qty",
                     "SELECT item, sum(qty), count(*) FROM data GROUP BY item ORDER BY sum(qty) DESC, min(rowid)"),
                    ("?id>0 count() item qty",
                     "SELECT count(*), item, qty FROM data WHERE id>0 GROUP BY item, qty ORDER BY min(rowid)"),
                ):
                    with self.subTest(size=size, body=body):
                        actual = evaluate("t " + body, {"t": source})
                        self.assertEqual(actual.rows, tuple(db.execute(sql)))
                        self.assertEqual(evaluate_stored("data " + body, data), actual)

    def test_projection_and_chaining(self):
        sales = parse("id region qty\n1 north 3\n2 ^ 7\n3 west 10\n4 west 0\n5 east ~")
        totals = evaluate("sales ?qty>=2 region sum(qty) count() -sum_qty", {"sales": sales})
        self.assertEqual(totals, parse("region sum_qty count\nnorth 10 2\nwest 10 1"))
        self.assertEqual(evaluate("totals ?count=1 region", {"totals": totals}),
                         parse("region\nwest"))

    def test_quoted_values_and_nulls(self):
        source = Table(("name",), (("one \"two\"",), ("~",), ("",), (None,), ("a\tb",)))
        for literal, expected in ((r'"one \"two\""', 'one "two"'), ('""', ""),
                                  ("~", None), ('"~"', "~"), (r'"a\tb"', "a\tb")):
            result = evaluate(f"t ?name={literal} *", {"t": source})
            self.assertEqual(result.rows, ((expected,),))
        empty = evaluate('t ?name=missing count() min(name)', {"t": source})
        self.assertEqual(empty.rows, ((0, None),))
        grouped = evaluate('t ?name=missing name count()', {"t": source})
        self.assertFalse(grouped.rows)
        self.assertEqual(evaluate("t sum(v) count(v)", {"t": parse("v\n~\n~")}).rows,
                         ((None, 0),))

    def test_checked_i64_sums(self):
        low, high = -(1 << 63), (1 << 63) - 1
        for endpoint, delta in ((high, 1), (low, -1)):
            source = Table(("x",), ((endpoint,), (delta,), (-delta,)))
            with self.assertRaisesRegex(ValueError, "exceeds i64"):
                evaluate("t sum(x)", {"t": source})
            with self.assertRaisesRegex(ValueError, "exceeds i64"):
                evaluate_stored("data sum(x)", encode(source))
            with closing(to_sqlite(source)) as db, self.assertRaises(sqlite3.OperationalError):
                db.execute("SELECT sum(x) FROM data")
            filtered = evaluate(f"t ?x={endpoint} sum(x)", {"t": source})
            self.assertEqual(filtered.rows, ((endpoint,),))

    def test_rejects_invalid_queries_before_selection(self):
        source = parse("id label count\n1 green 2\n2 blue 4")
        for body in ("", "missing *", "t", "t +id", "t id id", "t id +label",
                     "t id -id +id", "t ?id=4 label +id", "t label ?id=2", "t * id",
                     "t ?id=blue *", 't ?id="1" *', "t ?label=42 *", "t ?id<~ *",
                     "t ?id=01 *", "t ?id=+1 *", "t ?id==1 *", "t ?id=^ *",
                     't ?label="blue"id', 't ?label="a', 't ?label="\\udfff" *',
                     "t ?id=0 sum(label)", "t ?id=4 x", "t ?x=2 id", "t count count()",
                     "t min()", "t sum(42)", "t count(*)", "t id;delete", "t id+1",
                     "t ?id=9223372036854775808 *", "t " + "?id=1 " * 17 + "id",
                     "t " + "id " * 65, "t " + " " * 8192 + "*"):
            with self.subTest(body=body[:80]), self.assertRaises(ValueError):
                evaluate(body, {"t": source})
            with self.subTest(stored=body[:80]), self.assertRaises(ValueError):
                evaluate_stored(body.replace("t ", "data ", 1), encode(source))
        with self.assertRaises(TypeError):
            evaluate("t *", {"t": source.rows})

    def test_group_expansion_budget(self):
        names = tuple(f"v{i}" for i in range(13))
        data = Table(("id", *names), tuple((i, *(0,) * len(names)) for i in range(5000)))
        outputs = [f"{op}({name})" for name in names for op in ("sum", "min", "max", "count")]
        with self.assertRaisesRegex(ValueError, "cell limit"):
            evaluate("t id " + " ".join(outputs), {"t": data})


if __name__ == "__main__":
    unittest.main()
