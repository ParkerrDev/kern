"""Byte-level fixtures and malformed inputs for the KTB1 reader."""
import unittest
from binascii import crc32
from random import Random

from bench.form_tables import datasets
from forms.storage import MAX_FILE, decode, encode
from forms.table import MAX_BYTES, MAX_ROWS, Table, parse


def seal(body):
    return body + crc32(body).to_bytes(4, "little")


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
            "too tall": b"KTB1\1\x81\x80\4\1x\0",
            "too many cells": b"KTB1\5\x80\x80\4\1x\0",
            "bad name": b"KTB1\1\0\1X\0",
            "repeated name": b"KTB1\2\1\1x\0\1x\0",
            "empty typed column": b"KTB1\1\0\1x\1",
            "unknown kind": header + b"\6",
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

    def test_expansion_limits(self):
        # One 65536-byte literal and 128 references expand past 8 MiB.
        body = b"KTB1\1\x81\1\1x\2\x80\x80\x08" + b"x" * 65536 + b"\1" * 128
        with self.assertRaisesRegex(ValueError, "expanded text"):
            decode(seal(body))
        # Escaping control characters can exceed the table limit before raw text does.
        body = b"KTB1\1\x40\1x\2\x80\x80\x08" + b"\1" * 65536 + b"\1" * 63
        with self.assertRaisesRegex(ValueError, "expanded table"):
            decode(seal(body))
        with self.assertRaisesRegex(ValueError, "size"):
            decode(bytes(MAX_FILE + 1))
        # The maximum expanded table can still fit as one text cell.
        table = Table(("x",), (("a" * (MAX_BYTES - 2),),))
        self.assertEqual(decode(encode(table)), table)

    def test_api_types(self):
        with self.assertRaises(ValueError):
            encode((("x",), ((1,),)))
        with self.assertRaises(ValueError):
            decode(bytearray(encode(parse("x"))))
