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
from evaluation.conformance.__main__ import inventory, main, run as run_controls
from evaluation.conformance.arithmetic import div
from evaluation.conformance.bundle import read_bundle, selection


def before_terminal_fail(case):
    """Reconstruct the four old error fixtures for historical selection checks."""
    recipe = case["recipe"]
    if not recipe["rule"].startswith("io-admission/error/"):
        return case
    source = recipe["source"].replace('fail("halt");', 'fail("halt"); return 0;')
    old = dict(recipe, source=source, source_sha256=digest(source.encode()))
    return dict(case, recipe=old, fixture_sha256=digest(canonical(old)))


class Recipes(unittest.TestCase):
    def test_assumptions(self):
        from evaluation.axiom_evidence import validate
        reports = json.loads((Path(__file__).resolve().parents[1]/"evidence/axioms.json").read_bytes())
        for arch, run in zip(("x86_64", "aarch64"), reports, strict=True):
            validate(run, arch)
            rows = run["observations"]
            self.assertEqual(len(rows), 48)
            self.assertEqual(sum(len(row["results"]) for row in rows), 96)
            for row, field, altered in [(rows[1], "rejected", "E99"), (rows[0], "results", []),
                                        (rows[0], "program_policy_sha256", rows[0]["bare_policy_sha256"]),
                                        (rows[2], "bare_sha256", "1"*64), (run, "count", 1002),
                                        (run, "scored", True), (rows[-1], "fixture_sha256", "2"*64)]:
                saved, row[field] = row[field], altered
                with self.assertRaises(ValueError):
                    validate(run, arch)
                row[field] = saved

    def test_sessions(self):
        from evaluation.cache_evidence import validate
        reports = json.loads((Path(__file__).resolve().parents[1]/"evidence/cache.json").read_bytes())
        for arch, run in zip(("x86_64", "aarch64"), reports, strict=True):
            validate(run, arch)
            rows = run["observations"]
            self.assertEqual(len(rows), 48)
            self.assertEqual(sum(len(row["results"]) for row in rows), 72)
            for row, field, altered in [(rows[1], "rejected", "E99"), (rows[0], "results", []),
                                        (rows[0]["session"][1], "proof", "miss"),
                                        (rows[3]["session"][2], "status", 0),
                                        (rows[2]["session"][2], "proof", "hit"),
                                        (rows[4]["session"][0], "queries", 1),
                                        (run, "count", 1050), (run, "scored", True)]:
                saved, row[field] = row[field], altered
                with self.assertRaises(ValueError):
                    validate(run, arch)
                row[field] = saved

    def test_layouts(self):
        from evaluation.layout_evidence import validate
        reports = json.loads((Path(__file__).resolve().parents[1]/"evidence/layouts.json").read_bytes())
        for arch, run in zip(("x86_64", "aarch64"), reports, strict=True):
            validate(run, arch)
            rows = run["observations"]
            self.assertEqual(len(rows), 68)
            self.assertEqual(sum(len(row["results"]) for row in rows), 50)
            for row, field, new in [(rows[1], "rejected", "E99"), (rows[0], "results", [[0, "ff", ""]]),
                                    (run, "count", 1098), (run, "scored", True),
                                    (rows[-1], "fixture_sha256", "0"*64)]:
                old, row[field] = row[field], new
                with self.assertRaises(ValueError):
                    validate(run, arch)
                row[field] = old

    def test_division(self):
        from evaluation.division_evidence import validate
        reports = json.loads((Path(__file__).resolve().parents[1]/"evidence/division.json").read_bytes())
        for arch, run in zip(("x86_64", "aarch64"), reports, strict=True):
            validate(run, arch)
            rows = run["observations"]
            self.assertEqual(len(rows), 104)
            self.assertEqual(sum(len(row["results"]) for row in rows), 134)
            for row, field, new in [(rows[1], "rejected", "E99"), (rows[0], "results", [[0, "ff", ""]]),
                                    (run, "count", 1166), (run, "scored", True),
                                    (rows[-1], "fixture_sha256", "0"*64)]:
                old, row[field] = row[field], new
                with self.assertRaises(ValueError):
                    validate(run, arch)
                row[field] = old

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
        self.assertEqual(len(cases), 1230)
        self.assertEqual(selection(cases), "242b0f8ee608e32d7ebced1ac6dff603f8cce4429e05a3e2f0540ccd0fc596d5")
        old = [before_terminal_fail(c) for c in cases]
        self.assertEqual(selection(old), "08c86a2351a857a334076701df46fe81c4ffa8c5946f31f7883faa81e34d2fa0")
        layouts = [c for c in old if not c["recipe"]["rule"].startswith("power/")]
        self.assertEqual(len(layouts), 1166)
        self.assertEqual([c["id"] for c in layouts if c["recipe"]["family"] == "division"],
                         [f"BS-CONFORM-0007-public-{n:02d}-{side}"
                          for n in range(1,21) for side in ("positive","negative")])
        self.assertEqual(selection(layouts), "ae9eba432014c711b245cb91c2ccfe198c3d2d308f5b91ba11a093767c9ca8f0")
        cache = [c for c in layouts if c["recipe"]["family"] != "foreign_layout"]
        self.assertEqual(len(cache), 1098)
        self.assertEqual(selection(cache), "529ae6a2a03ab5db663bb2415e0ecdeb2176925f1c3f4edb6202ca97fdcfa93b")
        axioms = [c for c in cache if c["recipe"]["family"] != "cache_invalidation"]
        self.assertEqual(len(axioms), 1050)
        self.assertEqual(selection(axioms), "276608b14ff8d92b038e8adcafd8e2c4eaf39b3057d1f0df41d78318996a672a")
        bounds = [c for c in axioms if c["recipe"]["family"] != "axioms"]
        self.assertEqual(len(bounds), 1002)
        self.assertEqual(selection(bounds), "4ce1a9202120f219611aab1e1abc3f0567ec94b3d81aff016a3e6fd9d2deffae")
        aliases = [c for c in bounds if not c["recipe"]["rule"].startswith("call-store/")]
        self.assertEqual(len(aliases), 954)
        self.assertEqual(selection(aliases), "d611fe61acbadd8a926538529a666d4445cd2a08d18937e41a4af2307f89e5b1")
        lifetime = [c for c in aliases if c["recipe"]["family"] != "aliasing"]
        self.assertEqual(len(lifetime), 876)
        self.assertEqual(selection(lifetime), "5eb16f9d32448e88b2e4938274b7878b8a22cf7d0ce428ca7bff734db93a5e30")
        ordered = [c for c in lifetime if not c["recipe"]["rule"].startswith("loop-lifetime/")]
        self.assertEqual(len(ordered), 844)
        self.assertEqual(selection(ordered), "2fbd81e747d7f143e263dd885c109b50e2703c0f9449a745a65cfc70ea8c2e26")
        previous = [c for c in ordered if not c["recipe"]["rule"].startswith("ordered-")]
        self.assertEqual(len(previous), 820)
        self.assertEqual(selection(previous), "b3290538989e73b0bd620e991df45e45d013694b35f22ee1421a9c65f6ad55c3")
        original = [c for c in ordered if c["recipe"]["family"] != "nondeterminism"]
        self.assertEqual(len(original), 780)
        self.assertEqual(selection(original), "83e024ae57b0db5cfb5b91709fccbccd87e23b184a3debf34f73fd4635a9983e")
        baseline = [c for c in original if c["recipe"]["family"] != "pattern_exhaustiveness"]
        self.assertEqual(len(baseline), 732)
        self.assertEqual(selection(baseline), "df320ea022864600a1dd776e6f096b95052773d3d5e8dde1dccc1f7a152fc1b9")
        earlier = [c for c in baseline if c["recipe"]["family"] != "shifts"]
        self.assertEqual(len(earlier), 684)
        self.assertEqual(selection(earlier), "5cf0778fddf29409f6801f88388753edcecba66c4e0f51d3591da3ec290d1262")
        prior = [c for c in earlier if c["recipe"]["family"] not in ("concurrency", "secret_logging")]
        self.assertEqual(len(prior), 602)
        self.assertEqual(selection(prior), "79e34ce4184f9b31c3e8b93d2b23659e0120d39b4a6dac151132501c3f58c580")
        self.assertEqual(len({r["id"] for r in cases}), len(cases))
        self.assertEqual(len({r["fixture_sha256"] for r in cases}), len(cases))
        self.assertEqual(cases, list(fixtures()))
        self.assertEqual(sum(bool(c["recipe"]["diagnostic"]) for c in original), 310)
        self.assertEqual(sum(bool(c["recipe"]["diagnostic"]) for c in previous), 318)
        self.assertEqual(sum(bool(c["recipe"]["diagnostic"]) for c in ordered), 324)
        self.assertEqual(sum(bool(c["recipe"]["diagnostic"]) for c in lifetime), 340)
        self.assertEqual(sum(bool(c["recipe"]["diagnostic"]) for c in bounds), 379)
        self.assertEqual(sum(bool(c["recipe"]["diagnostic"]) for c in axioms), 403)
        self.assertEqual(sum(bool(c["recipe"]["diagnostic"]) for c in cache), 427)
        self.assertEqual(sum(bool(c["recipe"]["diagnostic"]) for c in cases), 445)
        self.assertEqual(sum(len(c["recipe"]["runs"]) for c in original), 1227)
        self.assertEqual(sum(len(c["recipe"]["runs"]) for c in previous), 1299)
        self.assertEqual(sum(len(c["recipe"]["runs"]) for c in ordered), 1341)
        self.assertEqual(sum(len(c["recipe"]["runs"]) for c in lifetime), 1389)
        self.assertEqual(sum(len(c["recipe"]["runs"]) for c in aliases), 1428)
        self.assertEqual(sum(len(c["recipe"]["runs"]) for c in bounds), 1476)
        self.assertEqual(sum(len(c["recipe"]["runs"]) for c in axioms), 1572)
        self.assertEqual(sum(len(c["recipe"]["runs"]) for c in cache), 1644)
        self.assertEqual(sum(len(c["recipe"]["runs"]) for c in layouts), 1694)
        self.assertEqual(sum(len(c["recipe"]["runs"]) for c in cases), 1758)
        for row in cases:
            r = row["recipe"]
            self.assertEqual(row["fixture_sha256"], digest(canonical(r)))
            self.assertEqual(r["source_sha256"], digest(r["source"].encode()))
            self.assertFalse(row["scored"])
            self.assertEqual(row["status"], "NOT_RUN")
        for gap in GAPS:
            with self.assertRaises(ValueError):
                list(fixtures(gap))

    def test_store_order(self):
        from evaluation.bounds_evidence import validate
        reports = json.loads((Path(__file__).resolve().parents[1]/"evidence/bounds.json").read_bytes())
        for arch, run in zip(("x86_64", "aarch64"), reports, strict=True):
            validate(run, arch)
            rows = run["observations"]
            self.assertEqual(len(rows), 88)
            for i, row in enumerate(rows[40:]):
                (status, out, err), = row["results"]
                if i % 2:
                    self.assertEqual((status, out), (2, "2e" if i % 4 == 1 else "2e2e"))
                    self.assertTrue(err)
                else:
                    self.assertEqual((status,err), (0,""))
                    self.assertTrue(bytes.fromhex(out).startswith(b"...."))
            for obj, key, altered in [(rows[-1]["results"][0], 1, ""), (run, "count", 954),
                                      (rows[-2], "program_sha256", "invalid"), (run, "scored", True)]:
                saved, obj[key] = obj[key], altered
                with self.assertRaises(ValueError):
                    validate(run, arch)
                obj[key] = saved

    def test_borrowing(self):
        from evaluation.alias_evidence import validate
        reports = json.loads((Path(__file__).resolve().parents[1]/"evidence/borrows.json").read_bytes())
        for arch, run in zip(("x86_64", "aarch64"), reports, strict=True):
            validate(run, arch)
            rows = run["observations"]
            self.assertEqual(len(rows), 78)
            self.assertEqual({row["rejected"] for row in rows[1::2]}, {"E96", "E97", "E98"})
            self.assertTrue(all(row["program_sha256"] == row["bare_sha256"] for row in rows[::2]))
            for obj, key, altered in [(rows[-1], "rejected", "E17"), (rows[0], "results", []),
                                      (rows[2], "bare_sha256", "1"*64), (run, "count", 876),
                                      (run, "scored", True), (rows[1], "fixture_sha256", "2"*64)]:
                saved, obj[key] = obj[key], altered
                with self.assertRaises(ValueError):
                    validate(run, arch)
                obj[key] = saved

    def test_loop_lifetimes(self):
        from evaluation.lifetime_evidence import validate
        reports = json.loads((Path(__file__).resolve().parents[1]/"evidence/lifetimes.json").read_bytes())
        for arch, run in zip(("x86_64", "aarch64"), reports, strict=True):
            validate(run, arch)
            rows = run["observations"]
            self.assertEqual(len(rows), 72)
            self.assertEqual(sum(len(row["results"]) for row in rows), 108)
            for row, field, altered in [(rows[-1],"rejected","E16"), (rows[-2],"results",[]),
                                        (run,"count",844), (run,"scored",True)]:
                saved = row[field]
                row[field] = altered
                with self.assertRaises(ValueError):
                    validate(run, arch)
                row[field] = saved

    def test_schedule_order_and_membership(self):
        from evaluation.conformance.schedules import replay
        cases = list(fixtures("nondeterminism"))
        self.assertEqual(len(cases), 64)
        run = cases[0]["recipe"]["runs"][0]
        a, b = [[bytes.fromhex(v) for v in lane] for lane in run["lanes"]]
        suffix = run["stdout"].encode("latin1")
        for events in (a+b, b+a, [a[0],b[0],b[1],a[1]]):
            replay(run, (0, b"".join(events)+suffix, b""))
        expected = b"".join(a+b)
        for bad in (b"".join(b), b"".join(a+a), b"".join(a[::-1]+b), expected+b"x",
                    expected[1:], expected[:-1]+bytes([expected[-1]^1]), suffix+expected):
            with self.assertRaises(ValueError):
                replay(run, (0, bad+suffix, b""))
        for result in [(1, expected+suffix, b""), (0,expected+suffix,b"oops"), (0,expected,b"")]:
            with self.assertRaises(ValueError):
                replay(run, result)

    def test_closed_domains(self):
        cases = list(fixtures("pattern_exhaustiveness"))
        self.assertEqual(len(cases), 48)
        bad = {r["recipe"]["diagnostic"] for r in cases[1::2]}
        self.assertEqual(bad, {"E12", "E31", "E32", "E34", "E84", "E85", "E86", "E87"})
        for good, bad in zip(cases[::2], cases[1::2], strict=True):
            a, b = good["recipe"], bad["recipe"]
            self.assertEqual(a["rule"], b["rule"])
            self.assertEqual(a["flags"], b["flags"])
            if a["rule"].startswith(("extend/", "omit/")):
                n = int(a["rule"].split("/")[1])
                self.assertEqual(len({r["stdout"] for r in a["runs"]}), n)
                self.assertEqual(b["diagnostic"], "E87")
            if a["rule"].startswith("extend/"):
                self.assertEqual(a["source"], b["source"].replace(",Added", ""))

    def test_shift_pairs(self):
        cases = list(fixtures("shifts"))
        self.assertEqual(len(cases), 48)
        for good, bad in zip(cases[::2], cases[1::2], strict=True):
            good, bad = good["recipe"], bad["recipe"]
            self.assertEqual(good["rule"], bad["rule"])
            self.assertEqual(good["runs"][0]["status"], 0)
            self.assertEqual((bad["runs"][0]["status"], bad["runs"][0]["stdout"]), (2, ""))
            self.assertTrue(bad["runs"][0]["stderr"])
            self.assertGreaterEqual(int(good["runs"][0]["stdout"]), MIN)
            self.assertLessEqual(int(good["runs"][0]["stdout"]), MAX)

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
                self.assertEqual(run_controls(cases, "./kern-cross", False, stream, "export", root), 0)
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
                self.assertEqual(run_controls(cases, "./kern-cross", False, stream, "export", root), 0)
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
