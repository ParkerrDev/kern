"""Offline trace, inventory and mutation controls. These never repeat the full tooling run."""

from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

from evaluation.dev import ARCHES, HERE, LOCK, PACKAGE, PROGRAMS, checked, diagnostics, digest, sha
from evaluation.dev.examples import EXPECTED
from evaluation.dev.verify import verify
from evaluation.dev.workflows import arm_lib, materialize, namespace


FIXTURE = checked()
RAW = (HERE / "development.json").read_bytes()
OBSERVED = json.loads(RAW)


class ToolControls(unittest.TestCase):
    def test_catalog_and_unavailable_work(self):
        self.assertEqual(FIXTURE["suite"]["id"], "BS-TOOL")
        self.assertEqual(len(FIXTURE["dev_metrics"]), 14)
        cells = FIXTURE["cells"]
        self.assertEqual(len(cells), 18)
        self.assertEqual(len({row["fixture_sha256"] for row in cells}), 18)
        self.assertTrue(all(row["acceptance"] == "BLOCKED" and row["gap"] for row in cells))
        self.assertEqual([row["catalog"]["name"] for row in cells if row["development"] == "blocked"],
                         ["independent_reproduction", *(f"startup/{p}" for p in PROGRAMS)])
        for row in cells[-4:]:
            p = row["catalog"]["parameters"]
            self.assertTrue(p["fresh_process"])
            self.assertEqual((p["samples"], p["optimization_profile"], p["page_cache"]), (100, "optimized", "warm"))

    def test_receipt_identity(self):
        self.assertEqual(sha(LOCK.read_bytes()), "371f2fc0c08bfaf65d7f13af6ae3bf4e34afeaa416630e5ca42a4fce96c1cd21")
        self.assertEqual(sha(RAW), "f21f1eeb3d0f9a495300385ddd6ae11cbbe6b17c8cc314fa5898c0c6093ec2db")
        summary = verify(RAW, FIXTURE)
        self.assertEqual(summary["acceptance_status"], "NOT_RUN")
        self.assertFalse(summary["scored"])
        self.assertEqual((summary["cases"], summary["trials"], summary["debugger_sessions"]), (18, 3, 2))

    def test_distinct_commands_and_target_artifacts(self):
        self.assertEqual(FIXTURE["inputs"]["packaging/kern.lock"], PACKAGE)
        for trial in OBSERVED["trials"]:
            files = trial["install"]["commands"]
            self.assertEqual(files[".venv/bin/z3"]["sha256"],
                             "da6ff4e0768c4deb4fff02b9feb77d7f0a300fcef85dccb96dff896330e874fa")
            self.assertEqual(len({meta["sha256"] for meta in files.values()}), 5)
            outputs = trial["build"]["targets"]
            self.assertEqual(len({outputs[arch][name]["image"]["sha256"] for arch in ARCHES
                                  for name in PROGRAMS}), 8)

    def test_documentation_classification(self):
        self.assertEqual({k: v["outcomes"] for k, v in FIXTURE["examples"].items()}, EXPECTED)
        observed = OBSERVED["examples"]
        self.assertEqual(len({row["source"] for row in observed}), 10)
        self.assertEqual(sum(len(row["observations"]) for row in observed), 34)
        self.assertEqual(sum(row["action"] == "check" for row in observed), 6)
        self.assertEqual([row["target"] for row in observed if row["source"] == "docs/language.md#5"],
                         ["x86_64"])

    def test_localized_lines_and_negative_cases(self):
        self.assertEqual(diagnostics(), FIXTURE["errors"])
        self.assertEqual(len({f["code"] for f in diagnostics()}), 7)
        for case in diagnostics():
            self.assertTrue(case["source"].splitlines()[case["line"] - 1].startswith("fn main"))
        self.assertEqual(len(OBSERVED["diagnostics"]), 14)
        self.assertEqual(len(OBSERVED["tamper"]["phases"]), 2)

    def test_reject_relabeling_and_omissions_even_after_rehash(self):
        for issue in ("status", "native", "hardware", "install", "rebuild", "documentation", "diagnostic",
                      "coverage", "local", "stack", "breakpoint", "oracle", "network", "lock", "duplicate"):
            with self.subTest(issue=issue):
                changed = deepcopy(OBSERVED)
                if issue == "status":
                    changed["scored"] = True
                if issue == "hardware":
                    changed["machine_qualified"] = True
                if issue == "native":
                    changed["debugger"][1]["emulated"] = False
                if issue == "install":
                    changed["trials"].pop()
                if issue == "rebuild":
                    changed["trials"][1]["build"]["targets"]["aarch64"]["lfetch"]["image"]["sha256"] = "0" * 64
                if issue == "documentation":
                    changed["examples"][0]["observations"][0]["stdout_hex"] = "00"
                if issue == "diagnostic":
                    changed["diagnostics"][1]["stderr"]["line"] += 1
                if issue == "coverage":
                    changed["cells"][-1]["development"] = "partial"
                if issue == "local":
                    changed["debugger"][0]["stack"][0]["value"] += 1
                if issue == "stack":
                    changed["debugger"][1]["stack"][1]["line"] += 1
                if issue == "breakpoint":
                    changed["debugger"][0]["stack"][0]["offset"] = 0
                if issue == "oracle":
                    changed["formatter"]["checks"].remove("test_native_bytes")
                if issue == "network":
                    changed["network"]["distinct"] = False
                if issue == "lock":
                    changed["tamper"]["phases"].pop()
                if issue == "duplicate":
                    changed["examples"][1] = changed["examples"][0]
                changed.pop("report_sha256")
                changed["report_sha256"] = digest(changed)
                with self.assertRaises(ValueError):
                    verify(json.dumps(changed), FIXTURE)

    def test_malformed_or_unsealed_trace(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            verify(b'{"scored":false,' + RAW[1:], FIXTURE)
        with self.assertRaisesRegex(ValueError, "altered"):
            verify(RAW.replace(b'"scored": false', b'"scored": true', 1), FIXTURE)

    def test_refuse_missing_or_changed_inputs(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with self.assertRaises(ValueError):
                arm_lib(root)
            with self.assertRaisesRegex(ValueError, "source changed"):
                materialize(root / "trial", {"packaging/kern.lock": "0" * 64})

    @unittest.skipUnless(Path("/proc/self/ns/net").exists(), "requires Linux network namespaces")
    def test_refuse_shared_network(self):
        current = str(Path("/proc/self/ns/net").readlink())
        with self.assertRaisesRegex(ValueError, "private loopback"):
            namespace(current)


if __name__ == "__main__":
    unittest.main()
