"""Synthetic negative tests for input immutability and preflight checks."""
from copy import deepcopy
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from evaluation.contract import PUBLIC, canonical, catalog, digest
from evaluation.custody import ROLES, snapshot, validate_graph, validate_cases, verify_signature
from evaluation.ledger import initial


class Control(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def test_inventory(self):
        report = initial()
        self.assertFalse(report["frozen"])
        self.assertEqual(report["scored_runs"], 0)
        self.assertEqual(len(report["groups"]["targets"]), 29)
        for rows in report["groups"].values():
            for row in rows:
                self.assertIn(row["status"], {"NOT_RUN", "BLOCKED"})
                self.assertIn(row["evidence"], report["reasons"])
        self.assertEqual(sum(row["core"] for row in report["groups"]["cases"]), 47)

    def test_amended_catalog(self):
        dest = self.folder / "catalog"
        shutil.copytree(PUBLIC, dest)
        item = dest / "requirements.json"
        item.write_text(item.read_text().replace("SHALL", "MAY"))
        with self.assertRaises(ValueError):
            catalog(dest)

    def test_indirect_edit(self):
        (self.folder / "rule").write_text("import predicate")
        leaf = self.folder / "predicate"
        leaf.write_text("x >= 0")
        hashes = snapshot(self.folder)
        plan = dict(roles={role: ["rule"] for role in ROLES},
                    artifacts={"rule": dict(sha256=hashes["rule"], imports=["predicate"]),
                               "predicate": dict(sha256=hashes["predicate"], imports=[])})
        validate_graph(plan, hashes)
        leaf.write_text("true")
        with self.assertRaises(ValueError):
            validate_graph(plan, snapshot(self.folder))
        plan["artifacts"]["rule"]["imports"].clear()
        with self.assertRaises(ValueError):
            validate_graph(plan, hashes)
        (self.folder / "alias").symlink_to(leaf)
        with self.assertRaises(ValueError):
            snapshot(self.folder)

    def test_visibility(self):
        rows, artifacts = {}, {"oracle": "test"}
        for name, case in catalog()["cases"].items():
            if case["scope"] == "RESEARCH":
                continue
            count = 40 if case["suite_id"] == "BS-CONFORM" else 1
            rows[name] = []
            for i in range(count):
                key = f"{name}/{i}"
                artifacts[key] = digest(key.encode())
                rows[name].append(dict(fixture=key, oracle="oracle", private=i % 5 == 0,
                                       kind="positive" if i < 20 else "negative"))
        validate_cases(rows, artifacts)
        for name in ("BS-AGENT-0001", "BS-ATTACK-0001", "BS-CONFORM-0001"):
            broken = deepcopy(rows)
            broken[name][0]["private"] = False
            with self.assertRaises(ValueError):
                validate_cases(broken, artifacts)
        del rows["BS-MICRO-0001"]
        with self.assertRaises(ValueError):
            validate_cases(rows, artifacts)

    def test_signature_and_pins(self):
        def run(*args):
            subprocess.run(["openssl", *args], check=True, cwd=self.folder)
        run("genpkey", "-algorithm", "ML-DSA-65", "-out", "secret")
        run("pkey", "-in", "secret", "-pubout", "-out", "public")
        payload = canonical({"fixture": "synthetic"})
        (self.folder / "plan").write_bytes(payload)
        run("pkeyutl", "-sign", "-inkey", "secret", "-rawin", "-in", "plan", "-out", "sig")
        key = (self.folder / "public").read_bytes()
        sig = (self.folder / "sig").read_bytes()
        args = [key, digest(key), payload, digest(payload), sig]
        self.assertEqual(verify_signature(*args), {"fixture": "synthetic"})
        with self.assertRaises(ValueError):
            verify_signature(key, "0"*64, *args[2:])
        with self.assertRaises(ValueError):
            verify_signature(key, digest(key), payload, "1"*64, sig)
        with self.assertRaises(subprocess.CalledProcessError):
            verify_signature(*args[:4], sig[:-1])


if __name__ == "__main__":
    unittest.main()
