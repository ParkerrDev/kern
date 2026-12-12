"""Public generator controls. None of these tests executes candidate code."""

from collections import Counter
import json
from pathlib import Path
from struct import iter_unpack, pack, unpack
import subprocess
import sys
import tempfile
import unittest

from evaluation.micro import canonical, catalog, check, digest, emit, fixture, manifest, relation, summary
from evaluation.micro.generate import vector
from evaluation.micro.oracle import answer, HEADER, BOUNDS, OK, OVERFLOW, SHAPE, SYNTAX


def evaluate(op, *args, **kwargs):
    return answer(op, vector("test", op, *args, **kwargs).packet)


class FunctionalFixtures(unittest.TestCase):
    def test_catalog_and_complete_content(self):
        cases = catalog()
        self.assertEqual(Counter(c["suite_id"] for c in cases), {"BS-MICRO": 30, "BS-ASM": 6})
        self.assertEqual(sum(c["core_performance_case"] for c in cases), 24)
        rows = []
        for case in cases:
            vectors = fixture(case)
            record = manifest(case, vectors)
            self.assertEqual(record["status"], "NOT_RUN")
            self.assertEqual(record["recipe"]["case"], case)
            self.assertEqual(record["recipe_sha256"], digest(canonical(record["recipe"])))
            for item, out in vectors:
                rows.append([case["id"], item.label, item.operation, summary(item.packet), summary(out)])
                if case["core_performance_case"]:
                    _, offset, n, left, _, _ = HEADER.unpack_from(item.packet)
                    self.assertEqual((offset, n, left), (0, case["parameters"]["size_bytes"], n))
                    self.assertEqual(out[:1], OK)
        self.assertEqual(len(rows), 255)
        self.assertEqual(digest(canonical(rows)),
                         "b9f47328ec07097aa8bbebcf8f30698def21674c3c118e17e19a1b70c0a69b76")

    def test_bad_catalog_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "suite.json"
            path.write_text('{"cases":[]}')
            with self.assertRaises(ValueError):
                catalog(path)

    def test_primitive_pairs(self):
        cases = [c for c in catalog() if c["suite_id"] == "BS-ASM"]
        for first, second in zip(cases[::2], cases[1::2]):
            self.assertEqual(fixture(first), fixture(second))
            self.assertNotEqual(first["parameters"]["target"], second["parameters"]["target"])
            self.assertNotEqual(manifest(first, fixture(first))["recipe_sha256"],
                                manifest(second, fixture(second))["recipe_sha256"])
            for item, expected in fixture(first):
                _, offset, n, a, b, needle = HEADER.unpack_from(item.packet)
                data = item.packet[HEADER.size:]
                if item.operation == "modular_u64_add":
                    if n == 16:
                        x, y = unpack("<QQ", data)
                        self.assertEqual(expected, OK + pack("<Q", (x + y) & ((1 << 64) - 1)))
                    else:
                        self.assertEqual(expected, SHAPE)
                elif n > a - offset or (item.operation == "bounded_byte_copy" and n > b - offset):
                    self.assertEqual(expected, BOUNDS)
                elif item.operation == "bounded_byte_scan":
                    found = next((i for i in range(n) if data[offset + i] == needle), n)
                    self.assertEqual(expected, OK + pack("<Q", found))
                else:
                    buffer = bytearray(data)
                    for index in range(offset, offset + n):
                        buffer[a + index] = data[index]
                    self.assertEqual(expected, OK + buffer)

    def test_errors_and_boundaries(self):
        self.assertEqual(answer("byte_scan", b""), SHAPE)
        self.assertEqual(evaluate("byte_copy", b"a", b""), BOUNDS)
        self.assertEqual(evaluate("byte_scan", b"yz", offset=1, n=(1 << 64)-1), BOUNDS)
        self.assertEqual(evaluate("byte_compare", b"\x80", b"\x7f"), OK + pack("<q", 1))
        self.assertEqual(evaluate("byte_compare", b"abc", b"abc"), OK + pack("<q", 0))
        self.assertEqual(evaluate("integer_parse", b"-0\n0004\n"), OK + pack("<qq", 0, 4))
        for bad in (b"1", b" \n", b"2\n+3\n", b"\n", b"0"*20 + b"\n"):
            self.assertEqual(evaluate("integer_parse", bad), SYNTAX)
        self.assertEqual(evaluate("integer_parse", b"9223372036854775808\n"), OVERFLOW)
        self.assertEqual(evaluate("checked_add_loop", pack("<qqq", 2**63 - 1, 1, -1)), OVERFLOW)
        self.assertEqual(evaluate("modular_add_loop", pack("<QQ", 2**64 - 1, 4)), OK + pack("<Q", 3))

    def test_stability_duplicate_keys_and_collision_shape(self):
        source = pack("<6I", 5, 9, 1, 2, 5, 0)
        expected = pack("<6I", 1, 2, 5, 9, 5, 0)
        self.assertEqual(evaluate("stable_sort", source), OK + expected)
        records = pack("<8I", 2, 99, 2, 1, 2, 0, 1, 2)
        self.assertEqual(evaluate("hash_map_lookup", records),
                         OK + pack("<BIBIBIBI", 1, 0, 0, 0, 0, 0, 1, 0))
        case = next(c for c in catalog() if c["id"] == "BS-MICRO-0030")
        [(item, _)] = fixture(case)
        keys = {key for key, _, _, _ in iter_unpack("<IIII", item.packet[HEADER.size:])}
        self.assertEqual(len(keys), 256)
        self.assertEqual({k % 512 for k in keys}, {0})

    def test_metamorphic_controls(self):
        for case in catalog():
            if not case["core_performance_case"] or case["parameters"]["size_bytes"] != 64:
                continue
            (item, a), (altered, b) = fixture(case)
            self.assertNotEqual(item.packet, altered.packet)
            self.assertTrue(relation(item.operation, a, b))
            damaged = b[:-1] + bytes([b[-1] ^ 1])
            self.assertFalse(relation(item.operation, a, damaged))

    def test_emit_check_and_damage(self):
        vectors = fixture(catalog()[0])
        with tempfile.TemporaryDirectory() as tmp:
            case_dir = Path(tmp) / "case"
            emit(case_dir, vectors)
            for item, output in vectors:
                self.assertEqual((case_dir / (item.label + ".in")).read_bytes(), item.packet)
                (case_dir / (item.label + ".out")).write_bytes(output)
            check(case_dir, vectors)
            path = case_dir / "base.out"
            data = path.read_bytes()
            for damaged in (data[:-1], data + b"x", bytes(len(data))):
                path.write_bytes(damaged)
                with self.assertRaises(ValueError):
                    check(case_dir, vectors)
            path.unlink()
            with self.assertRaises(ValueError):
                check(case_dir, vectors)

    def test_cli(self):
        command = [sys.executable, "-m", "evaluation.micro", "--case", "BS-MICRO-0001"]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "input"
            record = json.loads(subprocess.check_output([*command, "--emit", root]))
            run = [*command, "--check", root]
            self.assertNotEqual(subprocess.run(run, capture_output=True).returncode, 0)
            for item, out in fixture(catalog()[0]):
                (root / record["id"] / (item.label + ".out")).write_bytes(out)
            result = json.loads(subprocess.check_output(run))
            self.assertEqual(result["functional_outputs_matched"], 2)
            self.assertEqual(result["status"], "NOT_RUN")


if __name__ == "__main__":
    unittest.main()
