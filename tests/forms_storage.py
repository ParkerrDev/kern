"""Byte-level fixtures and malformed inputs for the KTB1 reader."""
import unittest
from binascii import crc32
from contextlib import closing
from random import Random
from struct import pack, unpack

from unittest.mock import patch

from bench.form_tables import datasets
from forms import storage
from forms.log import Delete, Put, apply
from forms.storage import MAX_FILE, decode, encode
from forms.query import evaluate, evaluate_stored
from forms.table import MAX_BYTES, MAX_CELLS, MAX_ROWS, MAX_STORED_CELLS, Table, parse, to_csv, to_json, to_sqlite
from forms.table import encode as encode_text


def seal(body):
    return body + crc32(body).to_bytes(4, "little")


def varint(number):
    out = bytearray()
    while number >= 128:
        out.append(128 | (number & 127))
        number >>= 7
    return bytes(out + bytes([number]))


class TableStorage(unittest.TestCase):
    def test_wire_examples(self):
        cases = [
            ("x", "4b544231 01 00 0178 00 697454ac"),
            ('id note extra\n0 cat ~\n-1 ^ ~\n~ "" ~',
             ("4b544231 03 03 026964 81 03 0001 046e6f7465 02 06636174 01 00 "
              "056578747261 00 e67e6b27")),
        ]
        for body, hex_bytes in cases:
            table, data = parse(body), bytes.fromhex(hex_bytes)
            self.assertEqual(encode(table), data)
            self.assertEqual(decode(data), table)

    def test_benchmark_tables(self):
        for name, table in datasets():
            with self.subTest(name=name):
                self.assertEqual(decode(encode(table)), table)

    def test_text_and_i64_boundaries(self):
        labels = ["", "~", "^", "001", "🐍", "a\r\nb", "e\u0301", "é", None]
        values = [-(1 << 63), (1 << 63) - 1, -65, -64, 63, 64, 0, None]
        rng = Random(137)
        for n in (0, 1, 7, 8, 9, 127, 128, 4096):
            rows = tuple((rng.choice(labels), rng.choice(values), None) for _ in range(n))
            table = Table(("label", "number", "unused"), rows)
            self.assertEqual(decode(encode(table)), table)
        endpoints = parse(f'x\n{values[0]}\n{values[1]}')
        legacy = b"KTB1\1\2\1x\1" + b"\xff" * 9 + b"\x01\xfe" + b"\xff" * 8 + b"\x01"
        self.assertEqual(decode(seal(legacy)), endpoints)
        fixed = bytes.fromhex("03 0000000000000080 ffffffffffffff7f")
        self.assertEqual(encode(endpoints)[8:-4], fixed)

    def test_column_modes(self):
        cases = [
            ((0, 1, 2), "01 00 02 04"),  # Three-way tie favors plain.
            ((1 << 48,), "01 80 80 80 80 80 80 80 01"),  # Tie with fixed.
            ((64, 65, 66), "04 8001 02 02"),  # Tie with runs.
            ((64, 65, 63, None, 65), "84 17 8001 02 03 04"),
            ((None, 10, 7, 4, None, 1, 1, 1, 1), "85 ee01 14 03 05 03 00"),
            ((None, -2**63), "83 02 0000000000000080"),
        ]
        for values, wire in cases:
            with self.subTest(values=values):
                table = Table(("x",), tuple((v,) for v in values))
                data = encode(table)
                self.assertEqual(data[8:-4], bytes.fromhex(wire))
                self.assertEqual(decode(data), table)
        longest = Table(("x",), tuple((n,) for n in range(MAX_ROWS)))
        data = encode(longest)
        self.assertEqual(data[10:-4], bytes.fromhex("05 00 ffff03 02"))
        self.assertEqual(decode(data), longest)

    def test_delta_bounds(self):
        minimum = b"\xff" * 9 + b"\x01"
        maximum = b"\xfe" + b"\xff" * 8 + b"\x01"
        malformed = [
            (1, b"\4\0"), (1, b"\5\0"), (2, b"\3" + bytes(15)),
            (2, b"\4" + minimum + b"\1"),
            (2, b"\4" + maximum + b"\2"),
            (3, b"\5\0\2" + maximum),
            (3, b"\5\0\2" + minimum),
            (2, b"\5\0\0\2"),  # Empty run.
            (3, b"\5\0\1\2\1\2"),  # Equal adjacent runs.
            (3, b"\x85\3\0\2\2"),  # Only two values present.
            (2, b"\5\0" + minimum + b"\0"),  # Oversized count.
            (2, b"\5\0\1\x80\0"),  # Nonminimal step.
        ]
        for n, body in malformed:
            with self.subTest(body=body), self.assertRaises(ValueError):
                decode(seal(b"KTB1\1" + bytes([n]) + b"\1x" + body))

    def test_maximum_valid_shapes(self):
        wide = Table(tuple(f"c{i}" for i in range(64)), ())
        full = Table(("a", "b", "c", "d"), ((None,) * 4,) * MAX_ROWS)
        for table in (wide, full):
            self.assertEqual(decode(encode(table)), table)

    def test_each_bit_and_each_truncation(self):
        frame = encode(parse('id note extra\n0 cat ~\n-1 ^ ~\n~ "" ~'))
        for i in range(len(frame)):
            with self.assertRaises(ValueError):
                decode(frame[:i])
            for bit in range(8):
                corrupt = frame[:i] + bytes([frame[i] ^ (1 << bit)]) + frame[i + 1:]
                with self.assertRaisesRegex(ValueError, "checksum"):
                    decode(corrupt)

    def test_resealed_invalid_frames(self):
        header = b"KTB1\1\1\1x"
        invalid = {
            "wrong version": b"KTB2\1\1\1x\0",
            "no columns": b"KTB1\0\0\1x\0",
            "too wide": b"KTB1A\0\1x\0",
            "too tall": b"KTB1\1" + varint(MAX_STORED_CELLS + 1) + b"\1x\0",
            "too many cells": b"KTB1\5" + varint(MAX_STORED_CELLS // 5 + 1) + b"\1x\0",
            "bad name": b"KTB1\1\0\1X\0",
            "repeated name": b"KTB1\2\1\1x\0\1x\0",
            "empty typed column": b"KTB1\1\0\1x\1",
            "unknown kind": header + b"\x08",
            "reserved tag": header + b"\x80",
            "trailing bytes": header + b"\0\0",
            "bitmap padding": header + b"\x81\x02",
            "all absent": header + b"\x81\0",
            "all present": header + b"\x81\1\0",
            "missing integer": header + b"\1",
            "oversized integer": header + b"\1" + b"\xff" * 9 + b"\2",
            "nonminimal integer": header + b"\1\x80\0",
            "truncated text": header + b"\2\4x",
            "invalid UTF-8": header + b"\2\2\xff",
            "NUL": header + b"\2\2\0",
            "forward reference": header + b"\2\1",
            "foreign reference": b"KTB1\2\1\1x\2\2a\1y\2\1",
            "repeated literal": b"KTB1\1\2\1x\2\2a\2a",
        }
        for name, body in invalid.items():
            with self.subTest(case=name), self.assertRaises(ValueError):
                decode(seal(body))

    def test_bytes_and_binary64(self):
        pair = Table(("b",), ((b"\0\xff",), (b"\0\xff",)))
        self.assertEqual(encode(pair)[8:-4], bytes.fromhex("06 04 00ff 01"))
        nan = unpack("<d", bytes.fromhex("0100000000007ff8")[::-1])[0]
        reals = (1.5, -0.0, float("inf"), None, nan)
        table = Table(("blob", "real"), tuple((bytes([i, 0]) if i % 3 else None, v) for i, v in enumerate(reals)))
        self.assertEqual(table.types, ("BYTES", "REAL"))
        data = encode(table)
        self.assertEqual(data[data.index(b"\x04real") + 5], 0x87)
        back = decode(data)
        self.assertEqual([r[0] for r in back.rows], [r[0] for r in table.rows])
        self.assertEqual([None if v is None else pack("<d", v) for _, v in back.rows],
                         [None if v is None else pack("<d", v) for v in reals])
        self.assertEqual(encode(back), data)
        malformed = {
            "repeated bytes literal": b"KTB1\1\2\1x\6\2\0\2\0",
            "truncated binary64": b"KTB1\1\1\1x\7" + bytes(7),
            "unknown tag": b"KTB1\1\1\1x\x08",
        }
        for name, body in malformed.items():
            with self.subTest(case=name), self.assertRaises(ValueError):
                decode(seal(body))
        self.assertEqual(decode(seal(b"KTB1\1\1\1x\6\2\0")).rows, ((b"\0",),))
        for export in (to_json, to_csv):
            with self.assertRaisesRegex(ValueError, "bytes"):
                export(pair)
        with self.assertRaisesRegex(ValueError, "text form"):
            encode_text(pair)
        with closing(to_sqlite(table, "t")) as db:
            self.assertEqual(db.execute("SELECT typeof(blob), typeof(real) FROM t WHERE blob IS NOT NULL").fetchone(), ("blob", "real"))
        with self.assertRaisesRegex(ValueError, "cannot sum real"):
            evaluate("t sum(real)", {"t": table})

    def test_expansion_limits(self):
        # Storage holds these tables. Their text forms would exceed 8 MiB:
        # one 65536-byte literal and 128 references, then 64 control
        # characters that escaping makes six times longer than raw text.
        # With a one-byte header the first line past the limit is the
        # first whose cells, each a separator and its literal, pass it.
        for body, cell in ((b"KTB1\1\x81\1\1x\2\x80\x80\x08" + b"x" * 65536 + b"\1" * 128, 1 + 65536),
                           (b"KTB1\1\x40\1x\2\x80\x80\x08" + b"\1" * 65536 + b"\1" * 63, 3 + 6 * 65536)):
            table = decode(seal(body))
            self.assertFalse(table.fits_text)
            self.assertEqual(decode(encode(table)), table)
            line = 2 + (MAX_BYTES - 1) // cell
            for form in (encode_text, to_json, to_csv):
                with self.subTest(form=form.__name__), \
                        self.assertRaisesRegex(ValueError, f"^line {line} column x expanded table"):
                    form(table)
        with self.assertRaisesRegex(ValueError, "size"):
            decode(bytes(MAX_FILE + 1))
        # The maximum expanded table can still fit as one text cell.
        table = Table(("x",), (("a" * (MAX_BYTES - 2),),))
        self.assertTrue(table.fits_text)
        self.assertEqual(decode(encode(table)), table)
        self.assertTrue(decode(encode(table)).fits_text)
        self.assertEqual(parse(encode_text(table)), table)

    def test_beyond_text_rows(self):
        # Storage, queries and replay go past the text forms' row limit.
        big = Table(("id", "label"), tuple((i, "x") for i in range(MAX_ROWS + 1)))
        self.assertFalse(big.fits_text)
        data = encode(big)
        back = decode(data)
        self.assertEqual(back, big)
        self.assertFalse(back.fits_text)
        self.assertEqual(evaluate_stored("data ?id>65534 label count()", data).rows, (("x", 2),))
        for form in (encode_text, to_json, to_csv):
            with self.subTest(form=form.__name__), self.assertRaisesRegex(ValueError, "exceeds 65536 rows"):
                form(back)
        with closing(to_sqlite(back)) as db:
            self.assertEqual(db.execute("SELECT count(*), max(id) FROM data").fetchone(), (MAX_ROWS + 1, MAX_ROWS))
        changed = apply({"t": back}, [[Put("t", 1, (MAX_ROWS + 1, "y")), Delete("t", (0,))]], {"t": 1})["t"]
        self.assertEqual((len(changed.rows), changed.rows[0], changed.rows[-1]), (MAX_ROWS + 1, (1, "x"), (MAX_ROWS + 1, "y")))
        self.assertEqual(decode(encode(changed)), changed)
        # Back within the limits the same rows have a text form again.
        small = Table(big.columns, big.rows[:MAX_ROWS])
        self.assertTrue(small.fits_text)
        self.assertEqual(parse(encode_text(small)), small)
        # The cell limit is the text form's, not the row limit alone.
        wide = Table(("a", "b", "c", "d", "e"), ((None,) * 5,) * (MAX_CELLS // 5 + 1))
        self.assertFalse(wide.fits_text)
        self.assertTrue(decode(encode(wide)) == wide and not decode(encode(wide)).fits_text)

    def test_stored_limits(self):
        # A header can claim the most cells the native reader holds.
        for width in (1, 2, 64):
            height = MAX_STORED_CELLS // width
            body = b"KTB1" + bytes([width]) + varint(height)
            body += b"".join(bytes([len(f"c{i}")]) + f"c{i}".encode() + b"\0" for i in range(width))
            with self.subTest(width=width):
                self.assertEqual(evaluate_stored("data count()", seal(body)).rows, ((height,),))
            over = b"KTB1" + bytes([width]) + varint(height + 1) + body[5 + len(varint(height)):]
            with self.subTest(width=width), self.assertRaisesRegex(ValueError, "dimensions"):
                decode(seal(over))
        with self.assertRaisesRegex(ValueError, f"exceeds {MAX_STORED_CELLS} cells"):
            Table(("x",), ((None,),) * (MAX_STORED_CELLS + 1))
        self.assertEqual(len(Table(("x",), ((None,),) * MAX_STORED_CELLS).rows), MAX_STORED_CELLS)
        # Encoding refuses a file past MAX_FILE.
        table = Table(("x",), (("a" * 100,),))
        size = len(encode(table))
        with patch.object(storage, "MAX_FILE", size):
            self.assertEqual(decode(encode(table)), table)
        with patch.object(storage, "MAX_FILE", size - 1), self.assertRaisesRegex(ValueError, "file exceeds"):
            encode(table)

    def test_api_types(self):
        with self.assertRaises(ValueError):
            encode((("x",), ((1,),)))
        with self.assertRaises(ValueError):
            decode(bytearray(encode(parse("x"))))
