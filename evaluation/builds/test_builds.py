"""Public controls for plan completeness, state preparation and trace consistency."""

import copy
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import unittest

from evaluation.builds import (CHECKS, EDITS, HERE, LOCK, ROOT, STATES, canonical, checked, digest,
                               edit, project_files, read, sha, source)
from evaluation.builds.runner import (crc32c, execute, ordered, validate_image, validate_oracle)
from evaluation.builds.verify import verify


META, PLANS = checked()
DATA = (HERE / "development.json").read_bytes()
REPORT = json.loads(DATA)
RUNNABLE = [p for p in PLANS if p["development"] == "runnable"]
LOCAL = (platform.system() == "Linux" and platform.machine() == "x86_64" and os.geteuid() != 0
         and (ROOT / "kern").is_file())


def reseal(data, key):
    data.pop(key)
    data[key] = digest(data)


class Plans(unittest.TestCase):
    def test_catalog_and_selectors(self):
        self.assertEqual(len(PLANS), 80)
        self.assertEqual(len({p["plan_sha256"] for p in PLANS}), 80)
        self.assertEqual(sum(p["catalog"]["scope"] == "M1_MEASURE_ONLY" for p in PLANS), 16)
        self.assertEqual(sum(bool(p["targets"]) for p in PLANS), 20)
        self.assertEqual(len(RUNNABLE), 12)
        self.assertEqual({p["catalog"]["name"] for p in RUNNABLE},
                         {f"{tool}/{state}/fast" for tool in CHECKS for state in STATES})
        for plan in PLANS:
            params = plan["catalog"]["parameters"]
            self.assertEqual(plan["status"], "BLOCKED")
            self.assertTrue(plan["acceptance_blockers"])
            if params.get("optimization_profile") == "optimized" or "shape" in params or "workers" in params:
                self.assertEqual(plan["development"], "blocked")
                self.assertTrue(plan["development_blockers"])
                self.assertNotIn("commands", plan["details"])
            if "shape" in params:
                self.assertEqual(plan["details"]["units"], params["semantic_units"])
                self.assertIsNone(plan["details"]["executable_source"])
        self.assertEqual({p["details"]["requested_workers"] for p in PLANS[-4:]}, {1, 2, 4, 8})

    def test_unique_edit_and_bound_inputs(self):
        for tool in CHECKS:
            project = META["projects"][tool]
            self.assertEqual(set(project["inputs"]), set(project_files(tool)))
            original = read(source(tool))
            before, after = (s.encode() for s in EDITS[tool][1:])
            changed = edit(tool, original)
            self.assertEqual(changed, original.replace(before, after, 1))
            self.assertNotEqual(sha(changed), project["inputs"][source(tool)])
            self.assertEqual(sha(changed), project["edit"]["result_sha256"])
            for mutated in (original + before, original.replace(before, b"")):
                with self.assertRaises(ValueError):
                    edit(tool, mutated)

    def test_order_is_reproducible_not_fixed_across_blocks(self):
        self.assertEqual(ordered(RUNNABLE, 0), ordered(list(reversed(RUNNABLE)), 0))
        self.assertNotEqual(ordered(RUNNABLE, 0), ordered(RUNNABLE, 1))

    def test_optimized_refusal_precedes_compiler_access(self):
        result = subprocess.run([sys.executable, "-B", "-m", "evaluation.builds",
                                 "--run", "--case", "BS-BUILD-0002", "--compiler", "/nonexistent"],
                                capture_output=True, cwd=ROOT, timeout=20)
        self.assertEqual(result.returncode, 3, result.stderr)
        self.assertEqual(result.stdout, b"")
        self.assertIn(b"Blocked selection", result.stderr)


class Receipts(unittest.TestCase):
    def test_prior_oracle_kept_separate(self):
        archive = HERE / "history/lfetch-aa44c6c2"
        lock = (archive / "plans.json").read_bytes()
        trace = (archive / "development.json").read_bytes()
        self.assertEqual(sha(lock), "8a99823195db6d81650665ca1d6e609232327fa4c4aa7a92817dbf313130c6ad")
        self.assertEqual(sha(trace), "57a9b65a472eae9a19a13b4eb7b5980b1df42f794142dddbdeb24b58158e76a9")
        self.assertEqual(json.loads(lock)["projects"]["lfetch"]["checks"], 88)
        self.assertEqual(META["projects"]["lfetch"]["checks"], 90)
        with self.assertRaisesRegex(ValueError, "stale plans"):
            verify(trace, META, PLANS)

    def test_actual_trace(self):
        check = verify(DATA, META, PLANS)
        self.assertEqual(check["checked_observations"], 24)
        self.assertFalse(check["scored"])
        self.assertEqual(check["acceptance_status"], "NOT_RUN")
        self.assertEqual(REPORT["lock_sha256"], sha(LOCK.read_bytes()))
        self.assertEqual(len(REPORT["omitted"]), 68)
        self.assertEqual(sum(r[stage]["oracle"]["checks"] for r in REPORT["observations"]
                             for stage in ("prime", "attempt") if stage in r), 3680)

    def test_duplicate_and_corrupt_bytes(self):
        with self.assertRaisesRegex(ValueError, "duplicate JSON key"):
            verify(b'{"scored":false,' + DATA[1:], META, PLANS)
        with self.assertRaisesRegex(ValueError, "stale report_sha256"):
            verify(DATA.replace(b'"scored":false', b'"scored":true', 1), META, PLANS)

    def test_rehashed_omissions_and_profile_aliases(self):
        for issue in ("hidden", "missing", "profile", "edited", "cold", "compiler", "empty", "host", "tool",
                      "truncated", "commands", "clock", "usage", "oracle"):
            with self.subTest(issue=issue):
                report = copy.deepcopy(REPORT)
                state = "clean_app" if issue == "cold" else "local_edit"
                row = next(obs for obs in report["observations"] if obs["state"] == state)
                cmd = row["attempt"]["commands"][0]
                if issue == "hidden":
                    report["omitted"].pop()
                if issue == "missing":
                    report["observations"].pop()
                if issue == "profile":
                    report["profile"] = "optimized"
                if issue == "host":
                    report["machine"]["role"] = "H1"
                if issue == "tool":
                    report["tools"].pop("python")
                if issue == "edited":
                    row["after"][source(row["program"])] = row["before"][source(row["program"])]
                if issue == "cold":
                    row["before"] = row["after"]
                if issue == "compiler":
                    row["prepared"]["kern"]["sha256"] = "0" * 64
                if issue == "empty":
                    row["cache"] = {}
                if issue == "truncated":
                    cmd["stderr"]["base64"] = ""
                if issue == "commands":
                    row["attempt"]["commands"].pop(0)
                if issue == "clock":
                    cmd["start_ns"] = cmd["end_ns"] + 1
                if issue == "usage":
                    cmd["maxrss_kib"] = -1
                if issue == "oracle":
                    row["attempt"]["oracle"]["checks"] = 0
                reseal(row, "trace_sha256")
                reseal(report, "report_sha256")
                with self.assertRaises(ValueError):
                    verify(canonical(report), META, PLANS)

    def test_oracle_rejects_partial_and_wrong_identity(self):
        for row in REPORT["observations"][:12]:
            item = row["attempt"]["oracle"]
            binary = item["binary_sha256"]
            for field, value in (("checks", item["checks"] - 1), ("binary_sha256", "0" * 64),
                                 ("scored", True), ("failed", ["one"]), ("mode", "supplemental_emulation")):
                with self.assertRaises(ValueError):
                    validate_oracle(canonical(dict(item, **{field: value})), row["program"], binary)


@unittest.skipUnless(LOCAL, "build kern on Linux x86-64 and run as a regular user")
class LocalExecution(unittest.TestCase):
    def test_repeat_three_states_and_preserve_checkout(self):
        original = read(source("lgrep"))
        active = [p for p in RUNNABLE if p["details"]["program"] == "lgrep"]
        report = execute(META, active, ROOT / "kern", 2)
        self.assertEqual(report["errors"], [])
        self.assertEqual(verify(canonical(report), META, PLANS)["checked_observations"], 6)
        self.assertEqual(original, read(source("lgrep")))

    def test_false_compiler_success_and_real_failure_retained(self):
        for path in (Path("/bin/true"), Path("/bin/false")):
            report = execute(META, [RUNNABLE[2]], path, 1)
            self.assertEqual(len(report["errors"]), 1)
            row = report["observations"][0]
            self.assertEqual(row["public_control"], "error")
            self.assertEqual(row["attempt"]["commands"][0]["exit"], int(path.name == "false"))
            with self.assertRaises(ValueError):
                verify(canonical(report), META, PLANS)

    def test_real_output_corruption(self):
        self.assertEqual(crc32c(b"123456789"), 0xe3069283)
        with tempfile.TemporaryDirectory() as tmp:
            tree = Path(tmp)
            (tree / "build").mkdir()
            output = tree / "build/lgrep"
            subprocess.run([ROOT / "kern", "build", ROOT / source("lgrep"), "--io",
                            "--no-solver", "-o", output], check=True, timeout=30)
            validate_image(tree, "lgrep")
            data = bytearray(output.read_bytes())
            data[200] ^= 1
            output.write_bytes(data)
            with self.assertRaisesRegex(ValueError, "damaged compiler output"):
                validate_image(tree, "lgrep")


if __name__ == "__main__":
    unittest.main()
