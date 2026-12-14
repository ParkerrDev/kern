"""Independent oracles for the record tasks and rejection checks for the paired runner."""

import collections
import json
import random
import subprocess
import tempfile
import unittest
from pathlib import Path

from evaluation.builds.archive import recorded_input
from evaluation.cli import compare


class Stream(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.images = []
        for source in ("records", "stream"):
            target = Path(temp.name) / source
            subprocess.run(
                ["./kern", "build", f"evaluation/cli/{source}.kn", "--io", "--opt", "-o", target], check=True
            )
            cls.images.append(target)

    def check(self, payload, mode, expected=None):
        for exe in self.images:
            with self.subTest(mode=mode, program=exe.name):
                child = subprocess.run(
                    [exe, str(mode)], input=payload, capture_output=True, timeout=10, check=False
                )
                if expected is None:
                    self.assertEqual(child.returncode, 2)
                else:
                    self.assertEqual((child.returncode, child.stderr), (0, b""))
                    self.assertEqual(child.stdout, expected)

    def test_rows(self):
        rng = random.Random(17581)
        statuses = [0, 40, 404, 405, 499, 500, 509, 599, 5000, 9999]
        rows = [(rng.randrange(1000), rng.choice(statuses), rng.randrange(50000)) for _ in range(16500)]

        def lines(items):
            return "".join(f"{line}\n" for line in items).encode()

        def csv(items):
            return lines(f"{key},{status},{value}" for key, status, value in items)

        payload = csv(rows)
        self.check(payload, 0, lines([sum(n for _, _, n in rows)]))
        self.check(payload, 1, lines(key for key, _, _ in rows))
        counts = collections.Counter(key for key, _, _ in rows)
        self.check(payload, 2, lines(f"{key} {counts[key]}" for key in sorted(counts)))
        self.check(payload, 3, csv(r for r in rows if 500 <= r[1] < 600))
        self.check(payload, 4, csv(r for r in rows if r[1] == 404))

    def test_json(self):
        def lines(values, compact=False):
            return "".join(
                json.dumps(v, ensure_ascii=False, separators=(",", ":") if compact else None) + "\n"
                for v in values
            ).encode()

        records = [
            {
                "user": {"id": i, "name": "  zoë " + "x" * n},
                "status": code,
                "path": "/has spaces",
                "ms": i + 17,
            }
            for i, (n, code) in enumerate([(100, 400), (131078, 401), (2111, 399), (5, 503)])
        ]
        payload = lines(records)
        self.check(payload, 5, "".join(row["user"]["name"] + "\n" for row in records).encode())
        projected = (
            {"id": r["user"]["id"], "path": r["path"], "ms": r["ms"]} for r in records if r["status"] >= 400
        )
        self.check(payload, 6, lines(projected, True))
        self.check(payload, 7, lines(records, True))
        mapping = {f"token {i}": i for i in range(6400)}
        self.check(lines([[{"key": k, "value": v} for k, v in mapping.items()]]), 8, lines([mapping], True))

    def test_boundaries(self):
        for n in (65535, 65536, 65537, 131072):
            line = b"1,404," + b"7" * (n - 7) + b"\n"
            self.check(line + b"0,200,5\n", 4, line)
        self.check(b"[" + b" " * (2**25 - 1), 8)
        self.check(b"", 0, b"0\n")
        self.check(b"", 7, b"")
        for invalid, mode in [
            (b"1,404,3", 4),
            (b"2,400\n", 0),
            (b"1,404,b\n", 0),
            (b"1000,404,2\n", 2),
            (b"1,404,9223372036854775807\n1,404,1\n", 0),
            (b"2,300,4\n", 9),
        ]:
            self.check(invalid, mode)

    def test_invalid_receipts(self):
        reference = json.loads(compare.REFERENCE.read_text())
        for trials in ([], [{"block": 0, "group": "sum", "case": "C", "completed": False}]):
            host = {"window": {"completed": True}, "trials": trials}
            with self.assertRaises(ValueError):
                compare.contrasts(host, reference, 31)

    def test_records_migration(self):
        current = (compare.SOURCES / "records.kn").read_bytes()
        stop = b'fail("bad number");'
        original = current.replace(stop, stop + b" return 0;", 1)
        self.assertEqual(compare.sha256(current).hexdigest(), compare.RECORDS_AFTER)
        self.assertEqual(original, recorded_input("evaluation/cli/records.kn"))

    def test_paired_blocks(self):
        from evaluation.cli.scorecard import checked
        names = ["SlopLang", "Blood"]
        row = {name: [10, 20, 30] for name in names}
        warm = {name: [90, 90, 90] for name in names}
        self.assertEqual(checked([warm, warm, row], names, 1)["Blood"]["wall"], 10)
        for bad in ({}, {"Blood": row["Blood"]}, dict(row, Blood=[1, 2]),
                    dict(row, Blood=[0, 1, 1]), dict(row, Blood=[float("nan"), 1, 1])):
            with self.assertRaises(ValueError):
                checked([warm, warm, bad], names, 1)
        with self.assertRaises(ValueError):
            checked([warm, row], names, 1)

    def test_usage_tree(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "input"
            (root / "child").mkdir(parents=True)
            (root / "child" / "a b").write_bytes(b"abc")
            (root / "f").write_bytes(b"12")
            target = Path(tmp) / "usage"
            subprocess.run(["./kern", "build", "evaluation/cli/usage.kn", "--io", "--workers", "--opt", "-o", target],
                           check=True)
            self.assertEqual(subprocess.check_output([target, root]), b"5\n")
            link = root / "link"
            for create in (link.symlink_to, link.hardlink_to):
                create(root / "f")
                result = subprocess.run([target, root], capture_output=True)
                self.assertEqual((result.returncode, result.stdout), (1, b""))
                link.unlink()
