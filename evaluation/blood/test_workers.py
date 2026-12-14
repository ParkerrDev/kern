"""The archive must regenerate the complete comparison and site table offline."""
from collections import Counter
import json
import unittest

from evaluation.blood import ordered, search_limits, workers as w, widths


class WorkerComparison(unittest.TestCase):
    def test_replay(self):
        data, csv = w.site()
        self.assertEqual(len(json.loads(w.INTERVALS.read_bytes())["cells"]),44)
        self.assertEqual(len(csv.splitlines()),45)
        self.assertEqual(csv, (w.BENCH/"blood-workers-table.csv").read_text())
        self.assertEqual(list(data),w.KEYS)
        self.assertIsNone(data["files"]["Kern"]["pss"])
        self.assertIsNone(data["files"]["Kern"]["rss"])
        self.assertEqual(data["files"]["Blood"]["bytes"],data["lines"]["Blood"]["bytes"])
        self.assertEqual(data["files"]["Kern"]["bytes"],data["paths"]["Kern -j1"]["bytes"])
        self.assertEqual(data["files"]["Rust"]["bytes"],data["lines"]["Rust"]["bytes"])
        self.assertTrue(all(data[key]["Kern"]["processes"] > 1 for key in w.KEYS[5:]))

    def test_slice_compiler_repeat(self):
        raw = w.BENCH/"blood-slices.jsonl"
        complete = list(map(json.loads,raw.read_bytes().splitlines()))
        previous = json.loads(w.POOL.read_bytes().splitlines()[0])
        self.assertEqual(previous | {"inputs":complete[0]["inputs"]}, complete[0])
        self.assertNotEqual(previous["inputs"]["kern"],complete[0]["inputs"]["kern"])
        intervals = w.report(raw,ordered=True,revision="slices")
        self.assertEqual(intervals,json.loads((w.BENCH/"blood-slices-intervals.json").read_bytes()))
        self.assertEqual(len(intervals["cells"]),56)
        with self.assertRaisesRegex(ValueError, "different compiler"):
            w.observations(complete,ordered=True,revision="pool")
        failed = w.BENCH/"blood-slices-interrupted.jsonl"
        partial = list(map(json.loads,failed.read_bytes().splitlines()))
        self.assertEqual(partial[0],complete[0])
        self.assertEqual(len(partial),6)
        with self.assertRaisesRegex(ValueError, "incomplete ordered comparison"):
            w.observations(partial,ordered=True,revision="slices")

    def test_interrupted(self):
        diagnostic = w.report(w.BENCH/"blood-workers-interrupted.jsonl")
        self.assertEqual(diagnostic,json.loads((w.BENCH/"blood-workers-interrupted-intervals.json").read_bytes()))
        self.assertNotEqual(diagnostic["samples_sha256"],w.p.digest(w.RAW))

    def test_ordered(self):
        data, csv = ordered.site()
        self.assertEqual(csv, (w.BENCH/"blood-ordered-table.csv").read_text())
        old = json.loads(ordered.INTERVALS.read_bytes())["cells"]["literal / kern / rust"]
        low, high = old["simultaneous95"]
        self.assertTrue(low < 1 < high)
        self.assertEqual(len(csv.splitlines()),49)
        self.assertEqual(len(json.loads(ordered.INTERVALS.read_bytes())["cells"]),56)
        self.assertTrue(all(data[k]["Kern"]["processes"]>1 and data[k]["Kern -j1"]["processes"]==1
                            for k in w.KEYS[:4]))
        rows = list(map(json.loads,ordered.RAW.read_bytes().splitlines()))
        with self.assertRaises(ValueError):
            w.observations(rows[:-1],ordered=True)
        for sample in rows[1]["sides"]["kern"]["samples"]:
            sample["stdout_sha256"] = "0"*64
        with self.assertRaisesRegex(ValueError,"ordered stream"):
            w.observations(rows,ordered=True)

    def test_registers(self):
        data, csv = w.site(w.REGISTERS, w.REGISTER_INTERVALS, ordered=True, revision="registers")
        self.assertEqual(list(data), w.KEYS)
        self.assertEqual(csv, (w.BENCH/"blood-registers-table.csv").read_text())
        self.assertEqual(len(json.loads(w.REGISTER_INTERVALS.read_bytes())["cells"]), 56)
        fresh, prior = (json.loads(path.read_bytes().splitlines()[0]) for path in (w.REGISTERS, ordered.RAW))
        for header, mode in ((fresh, False), (prior, True)):
            with self.assertRaises(ValueError):
                w.check_header(header, ordered=True, revision="registers" if mode else None)
        fresh["binaries"]["lgrep"] = "a" * 64
        with self.assertRaisesRegex(ValueError, "changed executable"):
            w.check_header(fresh, ordered=True, revision="registers")

    def test_calls(self):
        data, csv = w.site(w.CALLS, w.CALL_INTERVALS, ordered=True, revision="calls")
        self.assertEqual(list(data), w.KEYS)
        self.assertEqual(csv, (w.BENCH/"blood-calls-table.csv").read_text())
        self.assertEqual(len(json.loads(w.CALL_INTERVALS.read_bytes())["cells"]), 56)
        fresh, prior = (json.loads(path.read_bytes().splitlines()[0]) for path in (w.CALLS, w.REGISTERS))
        for header, revision in ((fresh, "registers"), (prior, "calls")):
            with self.assertRaises(ValueError):
                w.check_header(header, ordered=True, revision=revision)
        fresh["binaries"]["lfind"] = "a" * 64
        with self.assertRaisesRegex(ValueError, "changed executable"):
            w.check_header(fresh, ordered=True, revision="calls")

    def test_rotation(self):
        data, csv = w.site(w.ROTATION, w.ROTATION_INTERVALS, ordered=True, revision="rotation")
        self.assertEqual(list(data), w.KEYS)
        self.assertEqual(csv, (w.BENCH/"blood-rotation-table.csv").read_text())
        self.assertEqual(len(json.loads(w.ROTATION_INTERVALS.read_bytes())["cells"]), 56)
        fresh, prior = (json.loads(path.read_bytes().splitlines()[0]) for path in (w.ROTATION, w.CALLS))
        for header, revision in ((fresh, "calls"), (prior, "rotation")):
            with self.assertRaises(ValueError):
                w.check_header(header, ordered=True, revision=revision)
        fresh["binaries"]["lfind"] = "a" * 64
        with self.assertRaisesRegex(ValueError, "changed executable"):
            w.check_header(fresh, ordered=True, revision="rotation")

    def test_file_inventory(self):
        header, *rows = map(json.loads, w.SCAN.read_bytes().splitlines())
        paths = w.check_header(header, ordered=True, revision="scan")
        result = rows[w.KEYS.index("files")]["sides"]["kern"]["output"]
        w.check_listing(reversed(paths), result)
        for invalid in (paths[1:], paths[1:] + [paths[1]]):
            with self.assertRaisesRegex(ValueError, "wrong file inventory"):
                w.check_listing(invalid, result)
        # Root children are indivisible in the archived root scheduler.
        branches = Counter(path.split("/")[1] for path in paths)
        self.assertEqual((len(branches), len(paths)), (27, 3725))
        self.assertEqual(branches.most_common(1), [("vendor", 1311)])
        self.assertEqual((len(paths)+header["workers"]-1)//header["workers"], 233)

    def test_missed_seek_snapshot(self):
        path = w.BENCH/"blood-seek-missed.jsonl"
        rows = list(map(json.loads,path.read_bytes().splitlines()))
        self.assertEqual(rows[0],json.loads(w.SEEK.read_bytes().splitlines()[0]))
        missed = [(case["case"],name,i) for case in rows[1:-1]
                  for name,side in case["sides"].items()
                  for i,sample in enumerate(side["tree_memory"]) if sample["samples"]==0]
        self.assertEqual(missed,[("`-c fn`","kern",2)])
        with self.assertRaisesRegex(ValueError,"invalid measurement"):
            w.observations(rows,ordered=True,revision="seek")

    def test_cached_dispatch(self):
        data,csv = w.site(w.LANES,w.LANES_INTERVALS,ordered=True,revision="lanes")
        self.assertEqual(list(data),w.KEYS)
        self.assertEqual(csv,(w.BENCH.parent/"docs/utility-results.csv").read_text())
        self.assertEqual(len(json.loads(w.LANES_INTERVALS.read_bytes())["cells"]),56)
        fresh,old = (json.loads(p.read_bytes().splitlines()[0]) for p in (w.LANES,w.SEEK))
        sizes = {"lgrep":292,"lfind":284}
        for label,digest in old["binaries"].items():
            self.assertEqual(fresh["binaries"][label]!=digest,label in sizes)
            self.assertEqual(fresh["sizes"][label]-old["sizes"][label],sizes.get(label,0))
        for key in ("corpus_sha256","tree_files","big_entries","seed","runs","warmup","versions"):
            self.assertEqual(fresh[key],old[key])
        profiles = json.loads((w.p.ROOT/"evaluation/evidence/lanes/profile-tools.json").read_bytes())
        for row in profiles:
            if row["target"]=="x86_64" and row["tool"] in sizes:
                image = row["profiles"]["optimized"]
                self.assertEqual(image["compiler_sha256"],fresh["inputs"]["kern"])
                self.assertEqual(image["binary_sha256"],fresh["binaries"][row["tool"]])
        for header,revision in ((fresh,"probe"),(old,"lanes")):
            with self.assertRaises(ValueError):
                w.check_header(header,ordered=True,revision=revision)

    def test_unchanged_binaries(self):
        for revision in ("owed","radix","lex","bits","order","edges","names","tails"):
            with self.subTest(revision=revision):
                self.check_compiler(revision)

    def check_compiler(self,revision):
        # Reconstruct the expected input manifest for fresh runs. The
        # archived measurements must still reject today's compiler.
        header = json.loads(w.LANES.read_bytes().splitlines()[0])
        with self.assertRaises(ValueError):
            w.check_header(header,ordered=True,revision=revision)
        prior = w.historical_assembly(revision) if revision in ("owed","radix","lex","bits","order","edges","names") else {}
        inputs = {name:prior.get(name,w.p.digest(w.p.ROOT/name)) for name in header["inputs"] if name!="kern"}
        data = json.loads((w.p.ROOT/f"evaluation/evidence/{revision}/profile-tools.json").read_bytes())
        for row in data:
            if row["target"]=="x86_64" and row["tool"] in ("lgrep","lfind"):
                image = row["profiles"]["optimized"]
                self.assertEqual(image["compiler_sha256"],w.POOL_COMPILERS[revision])
                self.assertEqual(image["binary_sha256"],header["binaries"][row["tool"]])
        inputs["kern"] = w.POOL_COMPILERS[revision]
        w.check_header(header | {"inputs":inputs},ordered=True,revision=revision)
        with self.assertRaises(ValueError):
            w.check_header(header | {"inputs":inputs},ordered=True,revision="lanes")

    def test_seek(self):
        data, csv = w.site(w.SEEK, w.SEEK_INTERVALS, ordered=True, revision="seek")
        self.assertEqual(list(data), w.KEYS)
        self.assertEqual(csv, (w.BENCH/"blood-seek-table.csv").read_text())
        self.assertEqual(len(json.loads(w.SEEK_INTERVALS.read_bytes())["cells"]), 56)
        fresh, old = (json.loads(p.read_bytes().splitlines()[0]) for p in (w.SEEK,w.POOL))
        for label,digest in old["binaries"].items():
            changed = label in ("lfind","lgrep")
            self.assertEqual(fresh["binaries"][label]!=digest,changed)
            self.assertEqual(fresh["sizes"][label]-old["sizes"][label],364 if changed else 0)
        for key in ("corpus_sha256","tree_files","big_entries","seed","runs","warmup","versions"):
            self.assertEqual(fresh[key],old[key])
        for header,revision in ((fresh,"fields"),(old,"seek")):
            with self.assertRaises(ValueError):
                w.check_header(header,ordered=True,revision=revision)

    def test_gather_images(self):
        header = json.loads(w.SEEK.read_bytes().splitlines()[0])
        with self.assertRaisesRegex(ValueError,"compiler"):
            w.check_header(header,ordered=True,revision="gather")
        inputs = {k:w.p.digest(w.p.ROOT/k) for k in header["inputs"]}
        previous = w.historical_assembly("probe")
        prior = {k:previous.get(k,v) for k,v in inputs.items()}
        prior["kern"] = w.POOL_COMPILERS["probe"]
        w.check_header(header | {"inputs":prior},ordered=True,revision="probe")
        history = w.historical_assembly("gather")
        earlier = {k:history.get(k,v) for k,v in inputs.items()}
        earlier["kern"] = w.POOL_COMPILERS["gather"]
        w.check_header(header | {"inputs":earlier},ordered=True,revision="gather")
        with self.assertRaisesRegex(ValueError,"compiler"):
            w.check_header(header | {"inputs":earlier},ordered=True,revision="probe")
        profiles = w.p.ROOT/"evaluation/evidence/probe/profile-tools.json"
        binaries = {r["tool"]:r["profiles"]["optimized"] for r in json.loads(profiles.read_bytes())
                    if r["target"]=="x86_64"}
        for name in ("lgrep","lfind"):
            row = binaries[name]
            self.assertEqual(row["compiler_sha256"],prior["kern"])
            self.assertEqual(row["binary_sha256"],header["binaries"][name])
            self.assertEqual(row["executable_bytes"],header["sizes"][name])

    def test_pool(self):
        data, csv = w.site(w.POOL, w.POOL_INTERVALS, ordered=True, revision="pool")
        self.assertEqual(list(data), w.KEYS)
        self.assertEqual(csv, (w.BENCH/"blood-pool-table.csv").read_text())
        self.assertEqual(len(json.loads(w.POOL_INTERVALS.read_bytes())["cells"]), 56)
        fresh, prior = (json.loads(path.read_bytes().splitlines()[0]) for path in (w.POOL, w.FRONTIER))
        for header, revision in ((fresh, "frontier"), (prior, "pool")):
            with self.assertRaises(ValueError):
                w.check_header(header, ordered=True, revision=revision)
        fresh["binaries"]["lfind"] = "a" * 64
        with self.assertRaisesRegex(ValueError, "changed executable"):
            w.check_header(fresh, ordered=True, revision="pool")

    def test_pool_source_identity(self):
        old = json.loads(w.POOL.read_bytes().splitlines()[0])
        with self.assertRaisesRegex(ValueError,"compiler"):
            w.check_header(old,ordered=True,revision="slices")
        for name in ("src/task.s","src/task_native.s","src/task_expr.s"):
            changed = old | {"inputs":old["inputs"] | {name:w.p.digest(w.p.ROOT/name)}}
            with self.subTest(name=name), self.assertRaisesRegex(ValueError,"source changed"):
                w.check_header(changed,ordered=True,revision="pool")

    def test_library_compiler_inputs(self):
        header = json.loads((w.BENCH/"blood-slices.jsonl").read_bytes().splitlines()[0])
        current = w.p.ROOT/"evaluation"
        for revision,trace in (("maps","history/maps-development"),("decimal","history/decimal-development"),
                               ("fields","history/fields-development")):
            with self.subTest(revision=revision), self.assertRaisesRegex(ValueError,"compiler"):
                w.check_header(header,ordered=True,revision=revision)
            # Reuse the fixture's plan only. Verify the compiler and
            # application images against each separate public build trace.
            builds = json.loads((current/f"builds/{trace}.json").read_bytes())
            apps = json.loads((current/f"evidence/{revision}/profile-tools.json").read_bytes())
            inputs = {name:w.p.digest(current.parent/name) for name in header["inputs"] if name != "kern"}
            if revision in ("maps","decimal","fields"):
                prior = w.historical_assembly(revision)
                inputs.update({k:prior[k] for k in inputs if k.startswith(("src/", "native/"))})
            inputs["kern"] = builds["compiler_sha256"]
            binaries = {r["tool"]:r["profiles"]["optimized"]["result"]["binary_sha256"]
                        for r in apps if r["target"]=="x86_64"}
            for key in ("lfind","lgrep"):
                self.assertEqual(header["binaries"][key],binaries[key])
            w.check_header(header | {"inputs":inputs},ordered=True,revision=revision)
            inputs["src/task.s"] = header["inputs"]["src/task.s"]
            with self.assertRaisesRegex(ValueError,"source changed"):
                w.check_header(header | {"inputs":inputs},ordered=True,revision=revision)

    def test_frontier(self):
        data, csv = w.site(w.FRONTIER, w.FRONTIER_INTERVALS, ordered=True, revision="frontier")
        self.assertEqual(list(data), w.KEYS)
        self.assertEqual(csv, (w.BENCH/"blood-frontier-table.csv").read_text())
        self.assertEqual(len(json.loads(w.FRONTIER_INTERVALS.read_bytes())["cells"]), 56)
        fresh, prior = (json.loads(path.read_bytes().splitlines()[0]) for path in (w.FRONTIER, w.SCAN))
        for header, revision in ((fresh, "scan"), (prior, "frontier")):
            with self.assertRaises(ValueError):
                w.check_header(header, ordered=True, revision=revision)
        fresh["binaries"]["lfind"] = "a" * 64
        with self.assertRaisesRegex(ValueError, "changed executable"):
            w.check_header(fresh, ordered=True, revision="frontier")

    def test_frontier_initial(self):
        report = w.report(w.INITIAL_FRONTIER, ordered=True, revision="frontier-initial")
        self.assertEqual(report, json.loads(w.INITIAL_FRONTIER_INTERVALS.read_bytes()))
        first = json.loads(w.INITIAL_FRONTIER.read_bytes().splitlines()[0])
        with self.assertRaisesRegex(ValueError, "changed executable"):
            w.check_header(first, ordered=True, revision="frontier")

    def test_scan(self):
        data, csv = w.site(w.SCAN, w.SCAN_INTERVALS, ordered=True, revision="scan")
        self.assertEqual(list(data), w.KEYS)
        self.assertEqual(csv, (w.BENCH/"blood-scan-table.csv").read_text())
        self.assertEqual(len(json.loads(w.SCAN_INTERVALS.read_bytes())["cells"]), 56)
        fresh, prior = (json.loads(path.read_bytes().splitlines()[0]) for path in (w.SCAN, w.OPTIMIZED))
        for header, revision in ((fresh, "optimized"), (prior, "scan")):
            with self.assertRaises(ValueError):
                w.check_header(header, ordered=True, revision=revision)
        fresh["binaries"]["lfind"] = "a" * 64
        with self.assertRaisesRegex(ValueError, "changed executable"):
            w.check_header(fresh, ordered=True, revision="scan")

    def test_optimized(self):
        data, csv = w.site(w.OPTIMIZED, w.OPTIMIZED_INTERVALS, ordered=True, revision="optimized")
        self.assertEqual(list(data), w.KEYS)
        self.assertEqual(csv, (w.BENCH/"blood-optimized-table.csv").read_text())
        self.assertEqual(len(json.loads(w.OPTIMIZED_INTERVALS.read_bytes())["cells"]), 56)
        fresh, prior = (json.loads(path.read_bytes().splitlines()[0]) for path in (w.OPTIMIZED, w.ROTATION))
        for header, revision in ((fresh, "rotation"), (prior, "optimized")):
            with self.assertRaises(ValueError):
                w.check_header(header, ordered=True, revision=revision)
        fresh["binaries"]["lfind"] = "a" * 64
        with self.assertRaisesRegex(ValueError, "changed executable"):
            w.check_header(fresh, ordered=True, revision="optimized")

    def test_initial_optimized_run(self):
        trial = w.BENCH/"blood-optimized-initial.jsonl"
        intervals = w.BENCH/"blood-optimized-initial-intervals.json"
        w.site(trial, intervals, ordered=True, revision="optimized-initial")
        old, new = (json.loads(p.read_bytes().splitlines()[0]) for p in (trial, w.OPTIMIZED))
        self.assertEqual(old["binaries"], new["binaries"])
        self.assertNotEqual(old["inputs"]["kern"], new["inputs"]["kern"])
        with self.assertRaisesRegex(ValueError, "different compiler"):
            w.check_header(old, ordered=True, revision="optimized")

    def test_utility_tables(self):
        self.check_tables("Cached byte search", w.LANES, w.LANES_INTERVALS)
        self.check_tables("Byte search", w.SEEK, w.SEEK_INTERVALS)
        self.check_tables("Work sharing", w.POOL, w.POOL_INTERVALS)
        self.check_tables("Subtree scheduling", w.FRONTIER, w.FRONTIER_INTERVALS)
        self.check_tables("Argument scanning", w.SCAN, w.SCAN_INTERVALS)
        self.check_tables("Optimized profile", w.OPTIMIZED, w.OPTIMIZED_INTERVALS)
        self.check_tables("Loop rotation", w.ROTATION, w.ROTATION_INTERVALS)
        self.check_tables("Register reuse", w.REGISTERS, w.REGISTER_INTERVALS)
        self.check_tables("Registers across calls", w.CALLS, w.CALL_INTERVALS)

    def check_tables(self, title, raw, estimates):
        text = (w.BENCH.parent / "docs/blood.md").read_text()
        current = text.split(f"## {title}\n", 1)[1].split("\n## ", 1)[0]
        intervals = json.loads(estimates.read_bytes())["cells"]
        samples = list(map(json.loads, raw.read_bytes().splitlines()))[1:-1]
        labels = ["Literal", "Filenames", "Counts", "Three terms", "List files", "All paths", "JPEG paths", "Symlinks"]
        ratios, costs = [], []
        for label, key, sample in zip(labels, w.KEYS, samples, strict=True):
            row = [label]
            for peer in ("blood", "rust", "kern -j1"):
                cell = intervals[f"{key} / kern / {peer}"]
                lo, hi = cell["simultaneous95"]
                row.append(f"{cell['ratio']:.3f} [{lo:.3f}, {hi:.3f}]")
            ratios.append("| " + " | ".join(row) + " |")
            sides = [sample["sides"][name] for name in ("kern", "kern -j1")]
            row = [label] + [f"{side[m]:.2f}" for m in ("median_ms", "cpu_ms") for side in sides]
            for i, side in enumerate(sides):
                seen = side["tree_memory"]
                if i == 0 and all(m["processes"] == 1 for m in seen):
                    row.append("unobserved")
                else:
                    row.append(f"{max(m['pss_kib'] for m in seen):,}")
            costs.append("| " + " | ".join(row) + " |")
        body = [line for line in current.splitlines() if line.startswith("| ")
                and not line.startswith(("| Workload |", "| ---"))]
        self.assertEqual(body, ratios + costs)

    def test_missing_scan_snapshot(self):
        path = w.BENCH/"blood-scan-missed.jsonl"
        rows = list(map(json.loads, path.read_bytes().splitlines()))
        self.assertEqual(rows[0], json.loads(w.SCAN.read_bytes().splitlines()[0]))
        missed = [(case["case"], name, i) for case in rows[1:-1]
                  for name, side in case["sides"].items()
                  for i, sample in enumerate(side["tree_memory"]) if sample["samples"] == 0]
        self.assertEqual(missed, [("`--files`", "kern", 1)])
        with self.assertRaisesRegex(ValueError, "invalid measurement"):
            w.observations(rows, ordered=True, revision="scan")

    def test_missing_profile_snapshot(self):
        path = w.BENCH/"blood-optimized-missed.jsonl"
        rows = list(map(json.loads, path.read_bytes().splitlines()))
        self.assertEqual(rows[0], json.loads(w.OPTIMIZED.read_bytes().splitlines()[0]))
        missed = [(case["case"], name, i) for case in rows[1:-1]
                  for name, side in case["sides"].items()
                  for i, sample in enumerate(side["tree_memory"]) if sample["samples"] == 0]
        self.assertEqual(missed, [("`--files`", "kern", 0)])
        with self.assertRaisesRegex(ValueError, "invalid measurement"):
            w.observations(rows, ordered=True, revision="optimized")

    def test_missing_call_snapshot(self):
        path = w.BENCH/"blood-calls-missed.jsonl"
        rows = list(map(json.loads, path.read_bytes().splitlines()))
        self.assertEqual(rows[0], json.loads(w.CALLS.read_bytes().splitlines()[0]))
        missed = [(case["case"], name, i) for case in rows[1:-1]
                  for name, side in case["sides"].items()
                  for i, sample in enumerate(side["tree_memory"]) if sample["samples"] == 0]
        self.assertEqual(missed, [("`--files`", "kern", 0)])
        with self.assertRaisesRegex(ValueError, "invalid measurement"):
            w.observations(rows, ordered=True, revision="calls")

    def test_missing_snapshot(self):
        path = w.BENCH/"blood-registers-missed.jsonl"
        rows = list(map(json.loads, path.read_bytes().splitlines()))
        self.assertEqual(rows[0], json.loads(w.REGISTERS.read_bytes().splitlines()[0]))
        missed = [(case["case"], name, i) for case in rows[1:-1]
                  for name, side in case["sides"].items()
                  for i, sample in enumerate(side["tree_memory"]) if sample["samples"] == 0]
        self.assertEqual(missed, [("`--files`", "kern", 0)])
        with self.assertRaisesRegex(ValueError, "invalid measurement"):
            w.observations(rows, ordered=True, revision="registers")
        partial = w.BENCH/"blood-registers-interrupted.jsonl"
        rows = list(map(json.loads, partial.read_bytes().splitlines()))
        self.assertEqual(rows[0], json.loads(w.REGISTERS.read_bytes().splitlines()[0]))
        with self.assertRaisesRegex(ValueError, "incomplete ordered comparison"):
            w.observations(rows, ordered=True, revision="registers")

    def test_search_limits(self):
        report = search_limits.report(search_limits.RAW)
        self.assertEqual(report,json.loads(search_limits.INTERVALS.read_bytes()))
        self.assertEqual(len(report["cells"]),28)
        rows = list(map(json.loads,search_limits.RAW.read_bytes().splitlines()))
        rows[1]["sides"]["8"]["samples"][0]["stdout_sha256"] = "0"*64
        with self.assertRaisesRegex(ValueError,"changed stdout"):
            search_limits.observations(rows)

    def test_widths(self):
        report = widths.report(widths.RAW)
        self.assertEqual(report,json.loads(widths.INTERVALS.read_bytes()))
        self.assertEqual(len(report["cells"]),28)
        rows = list(map(json.loads,widths.RAW.read_bytes().splitlines()))
        with self.assertRaises(ValueError):
            widths.observations(rows[:-1])
        rows[2]["commands"]["8"][1] = "-j2"
        with self.assertRaises(ValueError):
            widths.observations(rows)

    def test_corruption(self):
        rows = list(map(json.loads,w.RAW.read_bytes().splitlines()))
        h, last = rows[0], rows[-1]
        side = last["sides"]["kern"]
        sample = side["samples"][0]
        memory = side["tree_memory"][0]
        for item,key,value in [
                (h,"seed",9), (h["binaries"],"lfind","a"*64), (h["binaries"],"rg","1"*64),
                (last["commands"],"kern -j1","2"*64), (sample,"position",9), (h["sizes"],"lfind",100),
                (memory,"processes",True), (memory,"samples",1.25),
                (sample,"normalized","wrong"), (sample,"exit",1), (sample,"wall_ns",0),
                (side,"cpu_ms",0), (side,"tree_memory",[]), (memory,"processes",18),
                (memory,"pss_kib",memory["rss_kib"]+1)]:
            with self.subTest(field=key):
                saved = item[key]
                item[key] = value
                with self.assertRaises(ValueError):
                    w.observations(rows)
                item[key] = saved
        with self.assertRaises(ValueError):
            w.observations(rows[:-1])
