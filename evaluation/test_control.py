"""Synthetic negative tests for input immutability and preflight checks."""
from copy import deepcopy
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from evaluation.contract import PUBLIC, canonical, catalog, digest
from evaluation.custody import ROLES, snapshot, validate_graph, validate_cases, verify_signature
from evaluation.ledger import initial
from evaluation.pattern_evidence import validate as validate_patterns
from evaluation.shift_evidence import validate as validate_shifts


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

    def test_public_references_are_separate(self):
        report = initial()
        links = report["public_references"]
        for link in links.values():
            file = PUBLIC.parents[1] / link["path"]
            self.assertEqual(digest(file.read_bytes()), link["sha256"])
            self.assertNotIn("status", link)
        for entries in report["groups"].values():
            for entry in entries:
                self.assertTrue(entry["related"] and set(entry["related"]) <= links.keys())
                self.assertNotIn(entry["evidence"], links)
        laws = {e["id"]: e["related"] for e in report["groups"]["laws"]}
        self.assertEqual(len(laws), 24)
        self.assertIn("traversalReplay", laws["LAW-013"])
        self.assertIn("traversalReplay", laws["LAW-014"])
        for key in ("LAW-013", "LAW-014"):
            self.assertTrue({"poolModel", "poolTests", "poolX86", "poolARM"} <= set(laws[key]))
        find = next(s for s in report["groups"]["suites"] if s["id"] == "BS-FIND")
        self.assertTrue({"poolBlood", "poolPairs", "poolRaw", "poolStudy"} <= set(find["related"]))
        for name in ("BS-FIND","BS-GREP"):
            suite = next(s for s in report["groups"]["suites"] if s["id"]==name)
            self.assertTrue({"sliceRaw","sliceBlood","sliceStopped","sliceApps","mapApps","decimalApps","fieldApps",
                             "lanesApps","lanesBlood","lanesRaw","probeApps","gatherApps","seekApps","seekRaw","seekBlood","seekMissed"} <= set(suite["related"]))
        for group,key in (("suites","BS-MICRO"),("targets","M1-RUN"),("targets","X-C-RUNTIME")):
            item = next(r for r in report["groups"][group] if r["id"]==key)
            self.assertTrue({"microRun","microBench","microTrials","microCompare","microTables","microC","microRust",
                             "microPool","microProof","probeProof","microTests","microFold","armBlocks",
                             "mapGuard","mapModel","mapTests","mapExample",
                             "decimalModel","decimalTests","decimalExample",
                             "fieldModel","fieldTests","fieldExample",
                             "mapTiming","mapReplay","mapTrials","mapTimes",
                             "lexModel","lexRunner","lexHarness","lexTests","lexTrials","lexTimes",
                             "lexTable","lexBatchPins","lexPins","microRadix","radixBench","radixTrials",
                             "radixWidths","radixWidthRaw","radixQueries","radixQueryRaw","radixSort","radixSortRaw",
                             "radixModel","radixExample","radixTests","radixPins",
                             "sortRunner","sortTests","sortTrials","sortTimes","sortTable",
                             "microLanes","lanesBench","lanesTrials","lanesWidths","lanesWidthRaw",
                             "lanesQueries","lanesQueryRaw",
                             "gatherModel","gatherTests","gatherExample","directModel","directTests",
                             "microProbe","probeBench","probeRaw","probeWidths","probeWidthRaw",
                             "probeQueries","probeQueryRaw","probeRunner","lanesBatch","lanesHarness",
                             "lanesPins","lanesBatchRaw","lanesBatchTimes",
                             "microGather","gatherRaw","gatherBench","gatherWidths","gatherWidthRaw",
                             "gatherQueries","gatherQueryRaw","gatherRunner",
                             "microSeek","microSeekRaw","microSeekBench","seekWidths","seekWidthRaw",
                             "seekModel","seekBatch","seekBatchRaw","seekBatchTimes","seekHarness","seekPins",
                             "microFields","microFieldsRaw","microFieldsBench","fieldWidths","fieldWidthRaw",
                             "microDecimal","microDecimalRaw","microDecimalBench","priorWidths","priorWidthRaw",
                             "decimalTrial","decimalReplay","decimalTimes","decimalRaw",
                             "microMaps","microMapRaw","microMapBench",
                             "microSlices","microSliceBench","microSliceRaw",
                             "sliceGuard","sliceModel","sliceTests"} <= set(item["related"]))
        for docs in laws.values():
            self.assertTrue(any(links[item]["path"].endswith(".lean") for item in docs))
        catalog_case_laws = {key: v["parameters"].get("law_id") for key, v in catalog()["cases"].items()}
        for row in report["groups"]["cases"]:
            self.assertIsNone(row["fixture_digest"])
            if row["id"].startswith("BS-PROOF-"):
                task = int(row["id"].split("-")[-1])
                if task > 24:
                    for item in ("seqExample", "seqBridge", "seqModel", "seqRuns", "seqAudit"):
                        self.assertEqual(item in row["related"], 28 <= task <= 30)
                    for item in ("setExample", "setModel", "setBridge", "setReplay", "setRuns", "setTable"):
                        self.assertEqual(item in row["related"], 31 <= task <= 32)
                    self.assertEqual("natRuns" in row["related"], 25 <= task <= 27)
            if row["id"].startswith("BS-BUILD-"):
                for item in ("budgetChange","budgetClient","budgetReplay","budgetRuns","budgetTransition","budgetPrior","budgetCheck"):
                    self.assertEqual(item in row["related"],row["id"] in ("BS-BUILD-0057","BS-BUILD-0058"))
                for item in ("workspaceRun","workspaceJobs","workspaceTests"):
                    self.assertEqual(item in row["related"], "BS-BUILD-0077"<=row["id"]<="BS-BUILD-0080")
                switch = int(row["id"].split("-")[-1]) in (15,16,31,32,47,48,63,64)
                for item in ("switchRun", "switchTests"):
                    self.assertEqual(item in row["related"], switch)
            if row["id"] == "BS-CONFORM-0010":
                self.assertTrue({"patternModel", "patternReplay", "patternObservations"} <= set(row["related"]))
            if row["id"] == "BS-CONFORM-0007":
                items = {"rotationTests", "rotationModel", "divisionRun", "power", "divisionOracle"}
                self.assertTrue(items <= set(row["related"]))
            if row["id"] == "BS-CONFORM-0008":
                self.assertTrue({"shiftModel", "shiftReplay", "conform"} <= set(row["related"]))
            if row["id"] == "BS-CONFORM-0005":
                self.assertTrue({"callModel", "callTests", "boundsRun", "indices"} <= set(row["related"]))
            if row["id"] == "BS-CONFORM-0014":
                items = {"layoutModel", "layoutTests", "layoutRun", "layoutChecker", "layoutNative"}
                self.assertTrue(items <= set(row["related"]))
            if row["id"] == "BS-CONFORM-0020":
                items = {"sessionModel", "sessionTests", "sessionRun", "sessionChecker"}
                self.assertTrue(items <= set(row["related"]))
            if row["id"] == "BS-CONFORM-0016":
                items = {"axiomChecker", "axiomModel", "axiomTests", "axiomRun", "axiomOracle"}
                self.assertTrue(items <= set(row["related"]))
            if row["id"] == "BS-CONFORM-0003":
                self.assertTrue({"reuseModel", "reuseTests", "lifetimeRun"} <= set(row["related"]))
            if row["id"] == "BS-CONFORM-0002":
                items = {"borrowModel", "borrowChecker", "borrowTests", "borrowRun", "borrowOracle"}
                self.assertTrue(items <= set(row["related"]))
            law = catalog_case_laws.get(row["id"])
            if law:
                self.assertEqual(row["related"], laws[law])

    def test_register_compiler_identities(self):
        self.check_compiler("registers", "lifetimes", "history/registers-development")
        self.check_compiler("calls", "bounds", "history/calls-development")
        self.check_compiler("axioms", "axioms", "history/axioms-development", utility_run=False)
        self.check_compiler("session", "cache", "history/session-development", utility_run=False)
        self.check_compiler("layouts", "layouts", "history/layouts-development", utility_run=False)
        self.check_compiler("rotation", "division", "history/rotation-development")
        self.check_compiler("optimized", "profiles", "history/optimized-development")
        self.check_compiler("vector", "vector", "history/vector-development", utility_run=False)
        self.check_compiler("stream", "stream", "history/stream-development", utility_run=False)
        self.check_compiler("induction", "induction", "history/induction-development", utility_run=False)
        self.check_compiler("scan", "scan", "history/scan-development")
        self.check_compiler("scan", "scan", "history/frontier-development")
        self.check_compiler("seq", "seq", "history/seq-development", utility_run=False)
        self.check_compiler("pool", "pool", "history/pool-development")
        self.check_compiler("slices", "slices", "history/slices-development")
        self.check_compiler("maps", "maps", "history/maps-development", utility_run=False)
        self.check_compiler("decimal", "decimal", "history/decimal-development", utility_run=False)
        self.check_compiler("fields", "fields", "history/fields-development", utility_run=False)
        self.check_compiler("seek", "seek", "history/seek-development")
        self.check_compiler("gather", "gather", "history/gather-development", utility_run=False)
        self.check_compiler("probe", "probe", "history/probe-development", utility_run=False)
        self.check_compiler("lanes", "lanes", "history/lanes-development")
        self.check_compiler("owed", "owed", "history/owed-development", utility_run=False)
        self.check_compiler("radix", "radix", "history/radix-development", utility_run=False)
        self.check_compiler("lex", "lex", "history/lex-development", utility_run=False)
        self.check_compiler("bits", "bits", "history/bits-development", utility_run=False)
        self.check_compiler("order", "order", "history/order-development", utility_run=False)
        self.check_compiler("edges", "edges", "history/edges-development", utility_run=False)
        self.check_compiler("names", "names", "history/names-development", utility_run=False)
        self.check_compiler("tails", "tails", "history/tails-development", utility_run=False)
        self.check_compiler("startup", "startup", "development", utility_run=False)
        reports = [json.loads((PUBLIC.parent / f"evidence/micro-{rev}.json").read_bytes())
                   for rev in ("pool", "fold")]
        for old, current in zip(*reports, strict=True):
            self.assertEqual(old["hashes"]["kern-cross"], current["hashes"]["kern-cross"])
            self.assertEqual(old["cases"], current["cases"])

    def test_list_comparison_identities(self):
        root = PUBLIC.parent
        trace = json.loads((root.parent / "bench/proof-sequences.json").read_bytes())
        for name, path in (("Kern", "history/seq-development"), ("current", "history/seq-development"),
                           ("previous", "history/frontier-development")):
            builds = json.loads((root / f"builds/{path}.json").read_bytes())
            self.assertEqual(trace["images"][name]["binary"], builds["compiler_sha256"])

    def test_frontier_identity(self):
        root = PUBLIC.parent
        with (root.parent / "bench/blood-frontier.jsonl").open("rb") as src:
            header = json.loads(src.readline())
        builds = json.loads((root / "builds/history/frontier-development.json").read_bytes())
        self.assertEqual(header["inputs"]["kern"], builds["compiler_sha256"])
        apps = json.loads((root / "evidence/frontier/profile-tools.json").read_bytes())
        actual = {row["tool"]: row["profiles"]["optimized"]["result"]["binary_sha256"]
                  for row in apps if row["target"] == "x86_64"}
        for name in ("lfind", "lgrep"):
            self.assertEqual(actual[name], header["binaries"][name])

    def test_pool_identity(self):
        root = PUBLIC.parent
        with (root.parent / "bench/blood-pool.jsonl").open("rb") as src:
            header = json.loads(src.readline())
        builds = json.loads((root / "builds/history/pool-development.json").read_bytes())
        self.assertEqual(header["inputs"]["kern"], builds["compiler_sha256"])
        apps = json.loads((root / "evidence/pool/profile-tools.json").read_bytes())
        actual = {row["tool"]: row["profiles"]["optimized"]["result"]["binary_sha256"]
                  for row in apps if row["target"] == "x86_64"}
        for name in ("lfind", "lgrep"):
            self.assertEqual(actual[name], header["binaries"][name])

    def check_compiler(self, revision, family, trace, utility_run=True):
        root = PUBLIC.parent
        host, arm = json.loads((root / f"evidence/{family}.json").read_bytes())
        self.assertEqual((host["target"], arm["target"]), ("x86_64", "aarch64"))
        self.assertIs(host["emulated"], False)
        self.assertIs(arm["emulated"], True)
        utility = root.parent / f"bench/blood-{revision}.jsonl"
        if utility_run:
            with utility.open("rb") as stream:
                self.assertEqual(json.loads(stream.readline())["inputs"]["kern"], host["compiler_sha256"])
        builds = json.loads((root / f"builds/{trace}.json").read_bytes())
        self.assertEqual(builds["compiler_sha256"], host["compiler_sha256"])
        # The numerical and micro workloads use the cross compiler for both targets.
        for arch in ("x86_64", "aarch64-qemu"):
            numerical = json.loads((root / f"numeric/{revision}-{arch}.json").read_bytes())
            self.assertEqual(numerical["candidate"]["compiler_sha256"], arm["compiler_sha256"])
        micro = json.loads((root / f"evidence/micro-{revision}.json").read_bytes())
        self.assertEqual([r["hashes"]["kern-cross"] for r in micro], [arm["compiler_sha256"]] * 2)

    def test_borrow_compiler_identity(self):
        root = PUBLIC.parent
        host, arm = json.loads((root / "evidence/borrows.json").read_bytes())
        builds = json.loads((root / "builds/history/borrow-development.json").read_bytes())
        self.assertEqual(builds["compiler_sha256"], host["compiler_sha256"])
        self.assertEqual((host["target"],arm["target"]), ("x86_64","aarch64"))
        self.assertNotEqual(host["compiler_sha256"], arm["compiler_sha256"])

    def test_public_pattern_controls(self):
        reports = json.loads((PUBLIC.parent/"evidence/patterns.json").read_bytes())
        for run, target in zip(reports, ("x86_64", "aarch64"), strict=True):
            validate_patterns(run, target)
            rows = run["observations"]
            self.assertEqual(len(rows), 48)
            self.assertEqual(sum(len(row["results"]) for row in rows), 160)
            self.assertEqual(sum("rejected" in row for row in rows), 24)
            for key, value in (("scored", True), ("observations", rows[:-1]), ("selection_sha256", "0"*64),
                               ("count", 732), ("emulated", not run["emulated"])):
                with self.assertRaises(ValueError):
                    validate_patterns({**run, key: value}, target)
            for index, key, value in ((1, "rejected", "E12"), (0, "program_sha256", ""),
                                      (0, "results", [[0, "ff", ""]]), (0, "fixture_sha256", "0"*64),
                                      (-4, "bare_sha256", "0"*64)):
                changed = deepcopy(run)
                changed["observations"][index][key] = value
                with self.assertRaises(ValueError):
                    validate_patterns(changed, target)

    def test_public_shift_controls(self):
        reports = json.loads((PUBLIC.parent/"evidence/shifts.json").read_bytes())
        for run, target in zip(reports, ("x86_64", "aarch64"), strict=True):
            validate_shifts(run, target)
            self.assertEqual(len(run["observations"]), 48)
            for field, value in (("exit", 0), ("stdout_hex", "31"), ("stderr_hex", ""),
                                 ("artifact_sha256", ""), ("fixture_sha256", "0"*64)):
                changed = deepcopy(run)
                changed["observations"][1][field] = value
                with self.assertRaises(ValueError):
                    validate_shifts(changed, target)
            with self.assertRaises(ValueError):
                validate_shifts(dict(run, scored=True), target)
            with self.assertRaises(ValueError):
                validate_shifts(dict(run, observations=run["observations"][:-1]), target)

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
