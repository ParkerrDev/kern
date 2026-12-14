"""Challenge the two-profile comparison even with a recomputed log digest."""
from copy import deepcopy
import gzip
import json
import unittest

from evaluation.builds.archive import recorded_input
from evaluation.conformance.bundle import selection
from evaluation.contract import canonical, digest
from evaluation.profiles import ARCHIVE, EVIDENCE, EXIT_SOURCES, cases, check_case, summarize, verify


class Profiles(unittest.TestCase):
    def test_stored_runs(self):
        reports = list(summarize(EVIDENCE))
        self.assertEqual(reports, json.loads((EVIDENCE/"profiles.json").read_bytes()))
        for report in reports:
            for profile in report["profiles"].values():
                self.assertEqual((profile["count"], profile["rejections"], profile["replies"]), (657, 150, 663))

    def test_updated_profiles(self):
        self.check_profiles("vector", "profiles")
        self.check_profiles("stream", "vector")
        self.check_profiles("induction", "stream")
        self.check_profiles("scan-initial", "induction")
        self.check_profiles("scan", "scan-initial")
        self.check_profiles("seq", "scan")
        self.check_profiles("pool", "seq")
        self.check_profiles("slices", "pool")
        self.check_profiles("maps", "slices")
        self.check_profiles("decimal", "maps")
        self.check_profiles("fields", "decimal")
        self.check_profiles("seek", "fields")
        self.check_profiles("gather", "seek")
        self.check_profiles("probe", "gather")
        self.check_profiles("lanes", "probe")
        self.check_profiles("owed", "lanes")
        self.check_profiles("radix", "owed")
        self.check_profiles("lex", "radix")
        self.check_profiles("bits", "lex")
        self.check_profiles("order", "bits")
        self.check_profiles("edges", "order")
        self.check_profiles("names", "edges")
        self.check_profiles("tails", "names")
        self.check_profiles("startup", "tails")

    def check_profiles(self, version, previous):
        reports = list(summarize(EVIDENCE/version))
        self.assertEqual(reports, json.loads((EVIDENCE/f"{version}.json").read_bytes()))
        old = json.loads((EVIDENCE/f"{previous}.json").read_bytes())
        for now, prior in zip(reports, old, strict=True):
            self.assertNotEqual(now["compiler_sha256"], prior["compiler_sha256"])
            for profile, receipt in now["profiles"].items():
                expected = prior["profiles"][profile]
                self.assertEqual(receipt, dict(expected, log_sha256=receipt["log_sha256"]))

    def test_unchanged_task_artifacts(self):
        for arch in ("x86_64", "aarch64"):
            for profile in ("fast", "optimized"):
                def artifacts(directory):
                    raw = (directory/f"profiles-{arch}-{profile}.jsonl.gz").read_bytes()
                    return verify(gzip.decompress(raw), arch, profile)[2]
                actual = artifacts(EVIDENCE/"vector")
                self.assertEqual(len(actual), 507)
                self.assertEqual(actual, artifacts(EVIDENCE))
                self.assertEqual(actual, artifacts(EVIDENCE/"stream"))
                self.assertEqual(actual, artifacts(EVIDENCE/"induction"))
                current = artifacts(EVIDENCE/"scan")
                self.assertEqual(current, artifacts(EVIDENCE/"seq"))
                self.assertEqual(current, artifacts(EVIDENCE/"pool"))
                self.assertEqual(current, artifacts(EVIDENCE/"slices"))
                self.assertEqual(current, artifacts(EVIDENCE/"maps"))
                self.assertEqual(current, artifacts(EVIDENCE/"decimal"))
                self.assertEqual(current, artifacts(EVIDENCE/"fields"))
                self.assertEqual(current, artifacts(EVIDENCE/"seek"))
                self.assertEqual(current, artifacts(EVIDENCE/"gather"))
                self.assertEqual(current, artifacts(EVIDENCE/"probe"))
                self.assertEqual(current, artifacts(EVIDENCE/"lanes"))
                self.assertEqual(current, artifacts(EVIDENCE/"owed"))
                self.assertEqual(current, artifacts(EVIDENCE/"radix"))
                self.assertEqual(current, artifacts(EVIDENCE/"lex"))
                self.assertEqual(current, artifacts(EVIDENCE/"bits"))
                self.assertEqual(current, artifacts(EVIDENCE/"order"))
                self.assertEqual(current, artifacts(EVIDENCE/"edges"))
                self.assertEqual(current, artifacts(EVIDENCE/"names"))
                self.assertEqual(current, artifacts(EVIDENCE/"tails"))
                self.assertEqual(current, artifacts(EVIDENCE/"startup"))
                self.assertEqual(current, artifacts(EVIDENCE/"scan-initial"))
                self.assertEqual(current.keys(), actual.keys())
                changed = {key for key in actual if actual[key] != current[key]}
                expected = {f"BS-CONFORM-0013-public-{n}-positive" for n in ("09", "10")}
                self.assertEqual(changed, expected if profile == "optimized" else set())

    def test_unchanged_images(self):
        # None of these utilities changed. Compare every image, map and reply.
        self.check_images("vector", EVIDENCE)
        self.check_images("stream", EVIDENCE/"vector")
        self.check_images("induction", EVIDENCE/"stream")
        self.check_images("scan", EVIDENCE/"scan-initial")
        self.check_images("seq", EVIDENCE/"frontier")
        self.check_images("slices", EVIDENCE/"pool")
        self.check_images("maps", EVIDENCE/"slices")
        self.check_images("decimal", EVIDENCE/"maps")
        self.check_images("fields", EVIDENCE/"decimal")
        self.check_images("gather", EVIDENCE/"seek")
        self.check_images("probe", EVIDENCE/"gather")

    def check_images(self, version, previous):
        old = json.loads((previous/"profile-tools.json").read_bytes())
        rows = json.loads((EVIDENCE/version/"profile-tools.json").read_bytes())
        profiles = json.loads((EVIDENCE/f"{version}.json").read_bytes())
        compilers = {r["target"]:r["compiler_sha256"] for r in profiles}
        for row in old:
            for receipt in row["profiles"].values():
                receipt["compiler_sha256"] = compilers[row["target"]]
        self.assertEqual(rows, old)

    def test_scan_transition(self):
        self.scan_images("fields","seek",{"x86_64":{"lgrep":364,"lfind":364},
                                         "aarch64":{"lgrep":128,"lfind":128}})
        self.scan_images("probe","lanes",{"x86_64":{"lgrep":292,"lfind":284}})

    def scan_images(self,first,last,deltas):
        before,after = [json.loads((EVIDENCE/name/"profile-tools.json").read_bytes())
                        for name in (first,last)]
        for old, new in zip(before, after, strict=True):
            self.assertEqual(old | {"profiles":new["profiles"]}, new)
            growth = deltas.get(old["target"],{}).get(old["tool"],0)
            for profile, a in old["profiles"].items():
                b = new["profiles"][profile]
                self.assertNotEqual(a["compiler_sha256"], b["compiler_sha256"])
                expected = a | {"compiler_sha256":b["compiler_sha256"]}
                if growth:
                    for field in ("binary_sha256","module_sha256","map_sha256"):
                        self.assertNotEqual(a[field], b[field])
                        expected[field] = b[field]
                    for field in ("executable_bytes","module_bytes"):
                        expected[field] += growth
                    expected["result"] = a["result"] | {"binary_sha256":b["binary_sha256"]}
                self.assertEqual(expected,b)

    def test_work_sharing_transition(self):
        before, after = [json.loads((EVIDENCE/name/"profile-tools.json").read_bytes())
                         for name in ("seq", "pool")]
        for old, new in zip(before, after, strict=True):
            self.assertEqual((old["tool"], old["target"]), (new["tool"], new["target"]))
            for profile, a in old["profiles"].items():
                b = new["profiles"][profile]
                self.assertNotEqual(a["compiler_sha256"], b["compiler_sha256"])
                if old["tool"] != "lfind":
                    self.assertEqual(a | {"compiler_sha256": b["compiler_sha256"]}, b)
                    continue
                self.assertEqual(a["result"] | {"binary_sha256": b["binary_sha256"]}, b["result"])
                self.assertEqual(a["flags"], b["flags"])
                self.assertEqual(a["oracle_sha256"], b["oracle_sha256"])
                for key in ("source_sha256", "binary_sha256", "module_sha256", "map_sha256"):
                    self.assertNotEqual(a[key], b[key])
                growth = {"x86_64": {"fast": 3567, "optimized": 3470},
                          "aarch64": {"fast": 5324, "optimized": 4620}}
                self.assertEqual(b["executable_bytes"] - a["executable_bytes"], growth[old["target"]][profile])

    def test_optimized_adapter_transition(self):
        before, after = [json.loads((EVIDENCE/name/"profile-tools.json").read_bytes())
                         for name in ("induction", "scan")]
        for old, new in zip(before, after, strict=True):
            self.assertEqual(old | {"profiles":new["profiles"]}, new)
            for profile, a in old["profiles"].items():
                b = new["profiles"][profile]
                if profile == "fast":
                    self.assertEqual(a | {"compiler_sha256":b["compiler_sha256"]}, b)
                    continue
                self.assertEqual(a["result"] | {"binary_sha256":b["binary_sha256"]}, b["result"])
                self.assertTrue(all(a[k] != b[k] for k in ("binary_sha256","module_sha256","map_sha256")))
                growth = [140,144] if old["target"] == "x86_64" else [216,220]
                self.assertIn(b["module_bytes"] - a["module_bytes"], growth)

    def test_only_the_flag_changes(self):
        for base, opt in zip(cases("fast"), cases("optimized"), strict=True):
            recipe = dict(base["recipe"], flags=[*base["recipe"]["flags"], "--opt"])
            self.assertEqual(opt, dict(base, recipe=recipe, fixture_sha256=digest(canonical(recipe))))

    def test_exit_recipe_history(self):
        for profile in ARCHIVE:
            live = list(cases(profile))
            saved = list(cases(profile, archived=True))
            self.assertEqual(selection(saved), ARCHIVE[profile])
            changes = [(x["recipe"], y["recipe"]) for x, y in zip(live, saved, strict=True) if x != y]
            self.assertCountEqual([x["rule"] for x, _ in changes], EXIT_SOURCES)
            for current, old in changes:
                source = old["source"].replace('fail("halt"); return 0;', 'fail("halt");')
                self.assertEqual(current, dict(old, source=source, source_sha256=digest(source.encode())))

    def test_resealed_omission(self):
        data = gzip.decompress((EVIDENCE/"profiles-x86_64-optimized.jsonl.gz").read_bytes())
        header, *rows, end = map(json.loads, data.splitlines())
        for change in ("selection", "omit", "flags", "wrong case", "target", "live selection"):
            h, r, e = deepcopy((header, rows, end))
            if change == "selection":
                h["selection_sha256"] = "0"*64
            if change == "live selection":
                h["selection_sha256"] = selection(list(cases("optimized")))
            if change == "omit":
                r.pop()
            if change == "flags":
                r[0]["trace"][0]["command"].remove("--opt")
            if change == "wrong case":
                r[0] = r[1]
            if change == "target":
                h["environment"]["target"] = "aarch64"
            raw = b"".join(canonical(item)+b"\n" for item in [h,*r])
            e["preceding_bytes_sha256"] = digest(raw)
            with self.subTest(change=change), self.assertRaises(ValueError):
                verify(raw + canonical(e)+b"\n", "x86_64", "optimized")

    def test_replies(self):
        data = gzip.decompress((EVIDENCE/"profiles-aarch64-optimized.jsonl.gz").read_bytes())
        header, *rows, _ = map(json.loads, data.splitlines())
        expected = list(cases("optimized", archived=True))
        for change in ("diagnostic", "trap", "workers", "streams", "erasure", "stdout"):
            for row, case in zip(rows, expected, strict=True):
                r = deepcopy(row)
                first, last = r["trace"][0], r["trace"][-1]
                runs = r["recipe"]["runs"]
                if change == "diagnostic" and r["recipe"]["diagnostic"]:
                    first["status"] = 0
                elif change == "trap" and runs and runs[-1]["status"] and "opaque_length" not in runs[-1]:
                    last["status"] = 0
                elif change == "workers" and runs and "lanes" in runs[-1]:
                    last["stdout_hex"] = ""
                elif change == "streams" and runs and "opaque_length" in runs[-1]:
                    last["stdin_hex"] = ""
                elif change == "erasure" and r["recipe"]["erased"]:
                    r["trace"][1]["artifact_sha256"] = "1"*64
                elif change == "stdout" and runs and "opaque_length" not in runs[-1]:
                    last["stdout_hex"] += "00"
                else:
                    continue
                with self.subTest(change=change), self.assertRaises(ValueError):
                    check_case(r, case, header["environment"])
                break
            else:
                self.fail("no qualifying case for " + change)

    def test_application_runs(self):
        self.check_applications(EVIDENCE, "profiles", "history/induction-development")
        self.check_applications(EVIDENCE/"scan", "scan", "history/scan-development")
        self.check_applications(EVIDENCE/"frontier", "scan", "history/frontier-development")
        self.check_applications(EVIDENCE/"seq", "seq", "history/seq-development")
        self.check_applications(EVIDENCE/"pool", "pool", "history/pool-development")
        self.check_applications(EVIDENCE/"slices", "slices", "history/slices-development")
        self.check_applications(EVIDENCE/"maps", "maps", "history/maps-development")
        self.check_applications(EVIDENCE/"decimal", "decimal", "history/decimal-development")
        self.check_applications(EVIDENCE/"fields", "fields", "history/fields-development")
        self.check_applications(EVIDENCE/"seek", "seek", "history/seek-development")
        self.check_applications(EVIDENCE/"gather", "gather", "history/gather-development")
        self.check_applications(EVIDENCE/"probe", "probe", "history/probe-development")
        self.check_applications(EVIDENCE/"lanes", "lanes", "history/lanes-development")
        self.check_applications(EVIDENCE/"owed", "owed", "history/owed-development")
        self.check_applications(EVIDENCE/"radix", "radix", "history/radix-development")
        self.check_applications(EVIDENCE/"lex", "lex", "history/lex-development")
        self.check_applications(EVIDENCE/"bits", "bits", "history/bits-development")
        self.check_applications(EVIDENCE/"order", "order", "history/order-development")
        self.check_applications(EVIDENCE/"edges", "edges", "history/edges-development")
        self.check_applications(EVIDENCE/"names", "names", "history/names-development")
        self.check_applications(EVIDENCE/"tails", "tails", "history/tails-development")
        self.check_applications(EVIDENCE/"startup", "startup", "development")

    def check_applications(self, directory, family, build):
        from evaluation.profile_tools import FLAGS, MARKERS, ROOT, TARGETS, TOOLS
        rows = json.loads((directory/"profile-tools.json").read_bytes())
        reports = json.loads((EVIDENCE/f"{family}.json").read_bytes())
        compilers = {r["target"]:r["compiler_sha256"] for r in reports}
        trace = json.loads((ROOT/f"evaluation/builds/{build}.json").read_bytes())
        images = {(r["program"], r["profile"]):r["attempt"]["artifact"]
                  for r in trace["observations"] if r["state"] == "clean_app"}
        self.assertCountEqual([(r["target"], r["tool"]) for r in rows],
                              [(arch, tool) for arch in TARGETS for tool in TOOLS])
        for row in rows:
            arch, tool = row["target"], row["tool"]
            self.assertTrue(all(row[k] == v for k,v in MARKERS.items()))
            self.assertIs(row["emulated"], arch == "aarch64")
            self.assertGreater(row["source_rows"], 0)
            self.assertEqual(row["profiles"].keys(), FLAGS.keys())
            fast, opt = row["profiles"]["fast"], row["profiles"]["optimized"]
            self.assertEqual(fast["result"], dict(opt["result"], binary_sha256=fast["binary_sha256"]))
            for profile, data in row["profiles"].items():
                self.assertEqual(data["compiler_sha256"], compilers[arch])
                self.assertEqual(data["flags"], ["--io", *TOOLS[tool], *FLAGS[profile], "--target", arch])
                path = ROOT/f"utilities/{tool}.kn"
                if tool == "lfind" and directory in (EVIDENCE,EVIDENCE/"scan"):
                    path = ROOT/"evaluation/blood/archive/lfind-root.kn"
                if tool == "lfind" and directory in (EVIDENCE/"seq",EVIDENCE/"frontier"):
                    path = ROOT/"evaluation/blood/archive/frontier/lfind.kn"
                if tool == "lfetch" and family not in ("owed","radix","lex","bits","order","edges","names","tails","startup"):
                    path = ROOT/"evaluation/builds/history/lanes-lfetch.kn"
                self.assertEqual(data["source_sha256"], digest(recorded_input(path.relative_to(ROOT).as_posix())))
                self.assertEqual(data["oracle_sha256"], digest((ROOT/f"tests/{tool}.py").read_bytes()))
                result = data["result"]
                self.assertEqual(result["mode"], "host" if arch == "x86_64" else "supplemental_emulation")
                self.assertFalse(result["scored"])
                self.assertEqual(result["failed"], [])
                self.assertEqual(result["binary_sha256"], data["binary_sha256"])
                self.assertGreater(result["checks"], 0)
                if tool in ("lgrep", "lls"):
                    self.assertTrue(result["full"])
                if tool == "lfind":
                    self.assertIs(result["descriptor_limits_covered"], arch == "x86_64")
                if tool != "lfetch":
                    self.assertTrue(result["permission_covered"])
                for key in ("binary_sha256", "module_sha256", "map_sha256"):
                    self.assertRegex(data[key], r"^[a-f0-9]{64}$")
                if arch == "x86_64":
                    compiled = images[tool,profile]
                    self.assertEqual(compiled["executable"],
                                     dict(bytes=data["executable_bytes"], sha256=data["binary_sha256"]))
                    self.assertEqual(compiled["module"],
                                     dict(bytes=data["module_bytes"], sha256=data["module_sha256"]))
