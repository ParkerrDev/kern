"""Regression tests for the public development harness."""
from contextlib import redirect_stderr
import io
import json
from pathlib import Path
import signal
import tempfile
import unittest
from unittest.mock import patch

from evaluation.contract import canonical, digest
from evaluation.conformance import fixtures, GAPS, MAX, MIN, offline, runner
from evaluation.conformance.__main__ import inventory, main, run
from evaluation.conformance.arithmetic import div
from evaluation.conformance.bundle import read_bundle, selection


class Recipes(unittest.TestCase):
    def test_inventory_and_generation(self):
        rows = list(inventory())
        self.assertEqual(len(rows), 24)
        self.assertEqual({r["family"] for r in rows if r["gap"]}, set(GAPS))
        for r in rows:
            if r["gap"]:
                self.assertEqual((r["positive"], r["negative"]), (0, 0))
            else:
                self.assertGreaterEqual(min(r["positive"], r["negative"]), 20)
        cases = list(fixtures())
        self.assertEqual(len(cases), 684)
        prior = [c for c in cases if c["recipe"]["family"] not in ("concurrency", "secret_logging")]
        self.assertEqual(len(prior), 602)
        self.assertEqual(selection(prior), "79e34ce4184f9b31c3e8b93d2b23659e0120d39b4a6dac151132501c3f58c580")
        self.assertEqual(len({r["id"] for r in cases}), len(cases))
        self.assertEqual(len({r["fixture_sha256"] for r in cases}), len(cases))
        self.assertEqual(cases, list(fixtures()))
        self.assertEqual(sum(bool(c["recipe"]["diagnostic"]) for c in cases), 286)
        self.assertEqual(sum(len(c["recipe"]["runs"]) for c in cases), 1019)
        for row in cases:
            r = row["recipe"]
            self.assertEqual(row["fixture_sha256"], digest(canonical(r)))
            self.assertEqual(r["source_sha256"], digest(r["source"].encode()))
            self.assertFalse(row["scored"])
            self.assertEqual(row["status"], "NOT_RUN")
        with self.assertRaises(ValueError):
            list(fixtures("aliasing"))

    def test_both_is_eager_and_joined(self):
        cases = list(fixtures("concurrency"))
        self.assertEqual(len(cases), 42)
        rejected = {r["recipe"]["diagnostic"] for r in cases if r["recipe"]["diagnostic"]}
        self.assertEqual(rejected, {"E11", "E19", "E20", "E30", "E31", "E32", "E34", "E35", "E81"})
        for row in cases[::2]:
            r = row["recipe"]
            self.assertEqual(r["source"].count("both("), 1)
            self.assertEqual(r["flags"], ("--parallel",))
            self.assertGreaterEqual(len({x["stdout"] for x in r["runs"]}), 2, r["rule"])
        self.assertEqual(cases[-2]["recipe"]["source"], cases[-1]["recipe"]["source"])
        self.assertTrue(cases[-1]["recipe"]["runs"][0]["auto_reap"])
        self.assertEqual(cases[-1]["recipe"]["runs"][0]["status"], 74)

    def test_secret_pairs_only_change_the_handler(self):
        cases = list(fixtures("secret_logging"))
        self.assertEqual(len(cases), 40)
        for good, bad in zip(cases[::2], cases[1::2]):
            good, bad = good["recipe"], bad["recipe"]
            self.assertEqual(bad["diagnostic"], "E82")
            self.assertEqual(good["source"].split("else {")[0], bad["source"].split("else {")[0])
            self.assertEqual([r["opaque_length"] for r in good["runs"]], [0, 1, 1024, 1025])
            self.assertTrue(all(not r["stdin"] for r in good["runs"]))
            self.assertEqual(len({(r["stdout"], r["stderr"], r["status"]) for r in good["runs"]}), 1)

    def test_integer_division_oracle(self):
        self.assertEqual(div(-7, 3), (-2, -1))
        self.assertEqual(div(7, -3), (-2, 1))
        for x in (MIN, MIN+1, -1023, -1, 0, 1, 1023, MAX):
            for d in (MIN, -13, -1, 1, 11, MAX):
                q, r = div(x, d)
                self.assertEqual(q*d+r, x)
                self.assertLess(abs(r), abs(d))
                self.assertGreaterEqual(x*r, 0)


class Conditions(unittest.TestCase):
    def test_opaque_streams_never_enter_receipts(self):
        data = offline.synthetic(1025)
        trace = []
        result = runner.invoke(None, ["/bin/cat"], trace, data, protected=True)
        self.assertEqual(result, (0, data, b""))
        self.assertEqual(trace[0]["opaque_length"], len(data))
        self.assertTrue(trace[0]["streams_withheld"])
        for stream in ("stdin_hex", "stdout_hex", "stderr_hex"):
            self.assertNotIn(stream, trace[0])
        self.assertNotIn(data, canonical(trace))
        self.assertNotIn(data.hex().encode(), canonical(trace))
        with self.assertRaises(ValueError):
            offline.synthetic(999999)

    @unittest.skipUnless(Path("kern").is_file(), "make kern for the join control")
    def test_disposable_reaper_does_not_change_parent(self):
        case = list(fixtures("concurrency"))[-1]
        original = signal.getsignal(signal.SIGCHLD)
        observed = runner.observe(case, runner.identity("./kern", False))
        self.assertEqual(signal.getsignal(signal.SIGCHLD), original)
        self.assertTrue(observed["matched"], observed.get("error"))
        self.assertEqual(observed["trace"][-1]["sigchld"], "ignore")

    @unittest.skipUnless(Path("kern-cross").is_file(), "make kern-cross for the offline export")
    def test_linked_module_integrity(self):
        cases = list(fixtures("secret_logging"))[:2]
        with tempfile.TemporaryDirectory() as tmp, redirect_stderr(io.StringIO()):
            root = Path(tmp)
            with (root / "build.jsonl").open("xb") as stream:
                self.assertEqual(run(cases, "./kern-cross", False, stream, "export", root), 0)
            harness = runner.identity(None, False)["harness"]
            images, _ = read_bundle(root, cases, harness)
            image = images[cases[0]["id"]]
            header, success, *_ = [json.loads(line) for line in (root / "build.jsonl").read_bytes().splitlines()]
            trace = success["trace"]
            self.assertEqual(len(trace), 3)
            trace[0]["artifact_sha256"] = digest(b"unrelated module")
            with self.assertRaisesRegex(ValueError, "compiled module differs"):
                offline.verify_link(image, header["environment"], trace)
            trace[1]["command"].append("-modified")
            with self.assertRaisesRegex(ValueError, "unrecognized host build"):
                offline.verify_link(image, header["environment"], trace)

    def test_wrong_phase_or_diagnostic(self):
        data = dict(code="E17", level="error", message="unknown binding", path="case.kn", line=1, model=None)
        err = canonical(data)+b"\n"
        runner.diagnostic((1, b"", err), "E17", "x")
        for bad in [(0, b"", err), (1, b"result", err), (1, b"", err+err),
                    (1, b"", b"syntax error\n"), (1, b"", b"[]\n"), (-9, b"", err),
                    (1, b"", b'{"code":"E40",'+err[1:])]:
            with self.assertRaises(ValueError):
                runner.diagnostic(bad, "E17", "x")
        for change in [dict(code="E40"), dict(code="E71"), dict(level="warning"), dict(line=True),
                       dict(line=2), dict(path="other.kn"), dict(model=42), dict(message="")]:
            with self.assertRaises(ValueError):
                runner.diagnostic((1, b"", canonical(data|change)+b"\n"), "E17", "x")

    def test_changed_recipe_never_executes(self):
        row = next(fixtures("capabilities"))
        row["recipe"]["source"] += " "
        result = runner.observe(row, {})
        self.assertFalse(result["matched"])
        self.assertEqual(result["trace"], [])
        self.assertEqual(result["error"], "changed recipe")

    def test_preserve_previous_artifact_on_error(self):
        def mutate(root, command, trace, **kwargs):
            trace.append({})
            (root / "program").write_bytes(b"unexpected")
            return 1, b"", b""

        reject = list(fixtures("capabilities"))[1]
        with patch.object(runner, "invoke", side_effect=mutate):
            result = runner.observe(reject, {"compiler": "test", "target": "x86_64"})
        self.assertFalse(result["matched"])
        self.assertIn("changed the previous output", result["error"])

    def test_wrong_runtime_effect(self):
        run_case = next(fixtures("capabilities"))["recipe"]["runs"][0]
        for bad in [(0, b"wrong", b""), (0, b"line\n", b"diagnostic"), (1, b"line\n", b"")]:
            with patch.object(runner, "invoke", return_value=bad), self.assertRaises(ValueError):
                runner.execute(None, {"emulator": None}, run_case, [])

    def test_record_failures_and_never_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp, redirect_stderr(io.StringIO()):
            log = Path(tmp) / "trace"
            args = ["run", "--family", "effects", "--compiler", "/bin/false", "--log", str(log)]
            self.assertEqual(main(args), 1)
            lines = log.read_bytes().splitlines(keepends=True)
            records = [json.loads(l) for l in lines]
            self.assertEqual(records[-1]["mismatches"], 40)
            self.assertEqual(records[-1]["preceding_bytes_sha256"], digest(b"".join(lines[:-1])))
            self.assertTrue(all(not r["matched"] and r["error"] and r["trace"] for r in records[1:-1]))
            with self.assertRaises(FileExistsError):
                main(args)
            self.assertEqual(log.read_bytes(), b"".join(lines))

    @unittest.skipUnless(Path("kern-cross").is_file(), "make kern-cross for bundle tests")
    def test_bundle_must_be_complete_and_intact(self):
        cases = list(fixtures("capabilities"))[:2]
        with tempfile.TemporaryDirectory() as tmp, redirect_stderr(io.StringIO()):
            root = Path(tmp)
            receipt = root / "build.jsonl"
            with receipt.open("xb") as stream:
                self.assertEqual(run(cases, "./kern-cross", False, stream, "export", root), 0)
            harness = runner.identity(None, False)["harness"]
            images, _ = read_bundle(root, cases, harness)
            self.assertEqual(set(images), {cases[0]["id"]})
            with self.assertRaises(ValueError):
                read_bundle(root, cases, {})
            snapshot = receipt.read_bytes()
            receipt.write_bytes(snapshot[:-1])
            with self.assertRaises(ValueError):
                read_bundle(root, cases, harness)
            receipt.write_bytes(snapshot)
            image = root / (cases[0]["id"]+".elf")
            image.write_bytes(image.read_bytes()[:-1])
            with self.assertRaises(ValueError):
                read_bundle(root, cases, harness)


if __name__ == "__main__":
    unittest.main()
