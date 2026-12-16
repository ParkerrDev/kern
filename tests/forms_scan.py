"""Check projected reads against complete reads, including ignored data."""
from binascii import crc32
from unittest import TestCase
from unittest.mock import patch

from forms import query, storage, table


def seal(body):
    return body + crc32(body).to_bytes(4, "little")


class ScanTests(TestCase):
    def test_all_short_tokens(self):
        tokens = bytes(range(128))
        values = tuple((n // 2 if n % 2 == 0 else -(n // 2) - 1,) for n in tokens)
        blob = seal(b"KTB1\1\x80\1\1x\1" + tokens)
        self.assertEqual(storage.decode(blob), table.Table(("x",), values))
        self.assertEqual(query.evaluate_stored("data count()", blob).rows, ((128,),))

    def test_count_and_filter_only(self):
        for rows in ((), (("abc", None), ("abc", 0), ("", -1), ("d", None))):
            original = table.Table(("name", "idx"), rows)
            blob = storage.encode(original)
            for body in ("count()", "count() -count", "?idx=~ count()", "?idx<0 name",
                         '?name="abc" count()', "idx count(name) max(name) +idx", "* -name"):
                with self.subTest(body=body, rows=rows):
                    wanted = query.evaluate("data " + body, {"data": original})
                    self.assertEqual(query.evaluate_stored("data " + body, blob), wanted)

    def test_fixed_and_runs_not_materialized(self):
        rows = tuple(((1 << 62) * (-1)**i, i * 17, i % 3) for i in range(1000))
        data = storage.encode(table.Table(("noise", "time", "sensor"), rows))
        with patch.object(storage, "unpack", side_effect=AssertionError("read unused integers")):
            self.assertEqual(query.evaluate_stored("data ?sensor=2 count()", data).rows, ((333,),))
            self.assertEqual(query.evaluate_stored("data count()", data).rows, ((1000,),))
            scan = storage._scan(data, {"sensor"})
            self.assertEqual(scan.columns, ("sensor",))
            self.assertEqual(len(scan.values), 1)

    def test_skipped_columns_reject_bad_bytes(self):
        maximum = b"\xfe" + b"\xff" * 8 + b"\1"
        minimum = b"\xff" * 9 + b"\1"
        # A later opposite step cannot repair an intermediate overflow.
        invalid = [b"\4" + maximum + b"\2\1", b"\4" + minimum + b"\1\2",
                   b"\4" + maximum + b"\x80\1\1", b"\1\0\0\x80\0",
                   b"\5" + minimum + b"\2\1", b"\5\0\1\2\1\2",
                   b"\2\2a\1\3", b"\2\2a\1\2a", b"\2\2a\1\2\xff",
                   b"\2\2a\1\2\0", b"\x81\x08", b"\3" + bytes(23)]
        for payload in invalid:
            blob = seal(b"KTB1\2\3\1x\0\1y" + payload)
            with self.subTest(payload=payload):
                with self.assertRaises(ValueError):
                    storage.decode(blob)
                for body in ("data x", "data count()", "data ?x!=~ x"):
                    with self.assertRaises(ValueError):
                        query.evaluate_stored(body, blob)

    def test_reference_cost_in_unselected_column(self):
        # One header, 64 nulls, 64 text cells with two quotes and 64
        # separators. Escaping control bytes costs six bytes apiece.
        # Storage and queries hold both tables. Only one has a text form.
        prefix = b"KTB1\2\x40\1x\0\1y\2\x80\x80\x08"
        for c, fits in ((b"a", True), (b"\1", False)):
            blob = seal(prefix + c * 65536 + b"\1" * 63)
            self.assertEqual(query.evaluate_stored("data count()", blob).rows, ((64,),))
            self.assertEqual(query.evaluate_stored("data x", blob).rows, ((None,),) * 64)
            self.assertIs(storage.decode(blob).fits_text, fits)
            if fits:
                self.assertEqual(table.parse(table.encode(storage.decode(blob))), storage.decode(blob))
            else:
                # Each line costs a null and an escaped literal of 65536 controls.
                line = 2 + (table.MAX_BYTES - 3) // (2 + 3 + 6 * 65536)
                with self.assertRaisesRegex(ValueError, f"^line {line} column y expanded table"):
                    table.encode(storage.decode(blob))

    def test_escape_boundary(self):
        # With one column and one row the header and separator cost two.
        cases = (("ok", 4), ("\x01", 10), ("🍎", 8), ('"', 6), ("", 4),
                 ("\u2028", 7), ("\n", 6), ("~", 5), (None, 3), (-(1 << 63), 22))
        for cell, limit in cases:
            value = table.Table(("x",), ((cell,),))
            blob = storage.encode(value)
            for bound in (limit, limit - 1):
                with self.subTest(cell=cell, bound=bound), patch.object(table, "MAX_BYTES", bound):
                    # Constructed and stored tables agree on the text form.
                    for read in (table.Table(("x",), ((cell,),)), storage.decode(blob)):
                        self.assertEqual(read, value)
                        self.assertIs(read.fits_text, bound == limit)
                        if bound == limit:
                            self.assertLessEqual(len(table.encode(read).encode()), bound)
                        else:
                            with self.assertRaisesRegex(ValueError, "expanded table"):
                                table.encode(read)

    def test_text_dictionary_boundary(self):
        rows = tuple((f"entry-{i}" * 20,) for i in range(130))
        source = table.Table(("item",), rows + rows[::-1])
        blob = storage.encode(source)
        self.assertEqual(storage.decode(blob), source)
        self.assertEqual(query.evaluate_stored("data count()", blob).rows, ((260,),))
