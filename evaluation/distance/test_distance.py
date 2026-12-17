import csv
import itertools
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from .inputs import FILES, SRC, expected, oracle
from . import builds, control, focus
from .site import REPORT, add_builds, spreadsheet, summarize, paired
from .paired import analyze, VARIANTS, WORD_VARIANTS


def matrix(a, b):
    rows = [list(range(len(b) + 1))]
    for i, x in enumerate(a, 1):
        line = [i]
        for j, y in enumerate(b, 1):
            line.append(min(line[-1] + 1, rows[-1][j] + 1, rows[-1][j - 1] + (x != y)))
        rows.append(line)
    return rows[-1][-1]


def interval(cell, digits):
    low, high = cell["simultaneous95"]
    return f"{cell['ratio']:.{digits}f} [{low:.{digits}f}, {high:.{digits}f}]"


class Distance(unittest.TestCase):
    def test_balanced_algorithm_controls(self):
        raw = control.FIELD.read_bytes()
        original = json.loads(control.REPORT.read_bytes())
        result = control.summarize(original, raw)
        for size, cells, blocks in (("large", 227982515, 3662775), ("small", 44238515, 723831)):
            self.assertEqual((result[size]["cells"], result[size]["blocks"]), (cells, blocks))
        orders = list(control.schedule())[1:]
        for start in range(0, control.ROUNDS, 4):
            cycle = orders[start:start+4]
            self.assertTrue(all(set(position) == set(control.KEYS) for position in zip(*cycle)))
            self.assertEqual({pair for row in cycle for pair in itertools.pairwise(row)},
                             set(itertools.permutations(control.KEYS, 2)))
        def fresh():
            return json.loads(control.REPORT.read_bytes())
        for change in ("warmup", "lost", "wrong", "ordering", "negative", "stale"):
            with self.subTest(change=change):
                data = fresh()
                row = data["lists"]["input.txt"]
                if change == "warmup":
                    row["blocks"][0]["row"]["ms"] *= 1000
                    self.assertEqual(control.summarize(data, raw), result)
                    continue
                if change == "lost":
                    row["blocks"].pop()
                elif change == "wrong":
                    row["output"] = "0" * 64
                elif change == "ordering":
                    row["blocks"][2] = dict(reversed(row["blocks"][2].items()))
                elif change == "negative":
                    row["blocks"][1]["row"]["ms"] = -1
                else:
                    data["field"] = "0" * 64
                with self.assertRaises(ValueError):
                    control.summarize(data, raw)

    def test_published_tables(self):
        text = (SRC / "README.md").read_text()
        runtime = json.loads(builds.RUNTIME.read_bytes())
        compilation = json.loads(builds.BUILDS.read_bytes())
        self.assertEqual(compilation["rounds"], runtime["rounds"])
        runtime_table, build_table = [], []
        for key in WORD_VARIANTS:
            image = runtime["images"][key]
            label = "Kern (u64)" if key == "kern" else image["label"]
            fields = [label]
            for file in builds.FIXTURES:
                runs = [b["trials"][key] for b in runtime["blocks"] if b["block"] >= 0 and b["file"] == file]
                self.assertEqual(len(runs), 30)
                median = sorted(r["ms"] for r in runs)[14]
                if len(fields) == 1:
                    order = median
                comparison = ("reference" if key == "kern" else
                              interval(runtime["wall_ms"]["cells"][f"{file} / {key}"], 3))
                fields += [f"{median:.2f}", comparison]
            runtime_table.append((order, "| " + " | ".join(fields) + " |"))

            rows = [b["trials"][key] for b in compilation["blocks"]]
            self.assertEqual({r["bytes"] for r in rows}, {image["bytes"]})
            hashes = {r["binary"] for r in rows}
            if key == "swift":
                self.assertEqual(len(hashes), len(rows))
            else:
                self.assertEqual(hashes, {image["binary"]})
            wall, cpu, rss = (sorted(r[f] for r in rows[2:])[14] for f in ("ms","cpu","rss"))
            comparison = "reference" if key == "kern" else interval(compilation["wall_ms"]["cells"][key], 5)
            build_table.append((wall, f"| {label} | {wall:.3f} | {comparison} | {cpu:.3f} | {rss:,} |"))
        for heading, table in [("64 columns per word", runtime_table), ("Warm builds of the 15 programs", build_table)]:
            section = text.split(f"## {heading}\n", 1)[1].split("\n## ", 1)[0]
            actual = [line for line in section.splitlines() if line.startswith("| ")][2:]
            self.assertEqual(actual, [line for _, line in sorted(table)])
        rust = compilation["wall_ms"]["cells"]["rustWord"]
        low, high = rust["simultaneous95"]
        for doc in (text, Path("docs/measurements.md").read_text()):
            self.assertIn(f"{1/rust['ratio']:.2f}, with a simultaneous 95% interval of {1/high:.2f} to {1/low:.2f}", doc)

    def test_output_comparison(self):
        def algorithm(name):
            return (SRC / name).read_text().split("  proc prepare", 1)[1].split("  proc main()", 1)[0]

        self.assertEqual(algorithm("blocks.kn"), algorithm("buffered.kn"))
        self.check_output_comparison(json.loads(focus.REPORT.read_bytes()))

    def test_register_reuse(self):
        self.check_register_study(focus.REUSE, focus.REGISTERS, "lifetimes", "Register reuse")

    def test_vector_loops(self):
        self.check_register_study(focus.VECTOR, focus.VECTORS, "vector", "Checked SIMD")
        self.check_optimized_controls(focus.VECTOR, focus.VECTORS)

    def test_scan(self):
        self.check_register_study(focus.SCAN, focus.SCANS, "scan", "Argument scanning")
        self.check_optimized_controls(focus.SCAN, focus.SCANS)
        first = json.loads(focus.FIRST_SCAN.read_bytes())
        repeat = json.loads(focus.SCANS.read_bytes())
        focus.summarize(first, study=focus.SCAN)
        preview = json.loads(Path("evaluation/evidence/scan-initial.json").read_bytes())
        self.assertEqual(first["images"]["kern"]["compiler"], preview[0]["compiler_sha256"])
        for field in ("control","fixtures","model","system","cpu","seed","launcher"):
            self.assertEqual(first[field], repeat[field])
        for name, old in first["images"].items():
            new = repeat["images"][name]
            if name in ("cWord","rustWord"):
                self.assertEqual(old,new)
            else:
                self.assertNotEqual(old["compiler"],new["compiler"])
                self.assertEqual(old | {"compiler":new["compiler"]},new)
        section = (SRC/"README.md").read_text().split("## Argument scanning\n")[1].split("\n## ")[0]
        for file in focus.FIXTURES:
            cell = first["wall_ms"]["cells"][f"{file} / kern / oldBuffer"]
            self.assertIn(interval(cell, 3), section)

    def test_argument_copy(self):
        from . import arguments
        raw = json.loads(arguments.REPORT.read_bytes())
        self.assertEqual(raw["wall_ms"], arguments.analyze(raw))
        docs = (SRC/"README.md").read_text()
        for size, item in raw["wall_ms"]["cells"].items():
            line = (f"| {size} | {item['candidate']['median']:.3f} | "
                    f"{item['baseline']['median']:.3f} | {interval(item, 3)} |")
            self.assertIn(line, docs)
        trial = raw["runs"][10]["trials"]["candidate"]
        for target, key, bad in (
            (raw, "scored", True), (raw, "runs", raw["runs"][:-1]),
            (raw, "launcher", "a"*64), (raw["runs"][0], "arg", "b"*64),
            (raw["images"]["candidate"], "compiler", "0"*64),
            (raw["images"]["baseline"], "command", []),
            (raw["images"]["candidate"], "binary", "b"*64),
            (raw["images"]["baseline"], "bytes", 1), (trial, "status", False),
            (trial, "status", 1), (trial, "output", "c"*64), (trial, "ms", 0),
        ):
            saved, target[key] = target[key], bad
            with self.subTest(key=key), self.assertRaises(ValueError):
                arguments.analyze(raw)
            target[key] = saved

    def test_stream_loops(self):
        self.check_register_study(focus.STREAM, focus.STREAMS, "stream", "Loop checks")
        self.check_optimized_controls(focus.STREAM, focus.STREAMS)

    def test_induction_regression(self):
        raw = json.loads(Path("bench/distance-induction.json").read_bytes())
        prior = json.loads(focus.STREAMS.read_bytes())
        controls = json.loads(Path("evaluation/evidence/induction.json").read_bytes())
        self.assertIs(raw["scored"], False)
        self.assertEqual(raw["images"]["kern"]["compiler"], controls[0]["compiler_sha256"])
        for key in ("fixtures", "rounds", "warmup", "seed", "cpu", "launcher"):
            self.assertEqual(raw[key], prior[key], key)
        self.assertEqual(set(raw["images"]), set(prior["images"]))
        for key, image in prior["images"].items():
            for field in ("source", "bytes", "binary", "command", "tokens"):
                self.assertEqual(raw["images"][key][field], image[field], (key, field))
        report = focus.summarize(raw, study=focus.STREAM)
        section = (SRC/"README.md").read_text().split("## Loop checks\n")[1].split("\n## ")[0]
        for key in ("large", "small"):
            for label in ("kern", "cWord"):
                self.assertIn(f"{report['cases'][label][key]['ms']:.2f} ms", section)
        for name in focus.FIXTURES:
            for other in ("cWord", "rustWord"):
                cell = raw["wall_ms"]["cells"][f"{name} / kern / {other}"]
                self.assertIn(interval(cell, 3), section)

    def test_stream_cpu_time(self):
        raw = json.loads(focus.STREAMS.read_bytes())
        report = focus.analyze(raw, focus.STREAM, measure="cpu")
        self.assertEqual(report["family_size"], 14)
        section = (SRC/"README.md").read_text().split("## Loop checks\n")[1].split("\n## ")[0]
        for name in focus.FIXTURES:
            block = [b["trials"] for b in raw["blocks"] if b["file"] == name and b["block"] >= 0]
            cell = report["cells"][f"{name} / kern / oldBuffer"]
            self.assertIn(interval(cell, 3), section)
            for side, key in (("candidate", "kern"), ("baseline", "oldBuffer")):
                self.assertEqual(cell[side]["n"], 30)
                self.assertEqual(cell[side]["median"], sorted(b[key]["cpu"] for b in block)[14])
        with self.assertRaisesRegex(ValueError, "unsupported process time"):
            focus.analyze(raw, focus.STREAM, measure="rss")

    def check_optimized_controls(self, study, report):
        raw = json.loads(report.read_bytes())
        for key in ("kern", "direct", "oldBuffer", "oldDirect"):
            cmd = raw["images"][key]["command"]
            old = list(cmd)
            cmd.remove("--opt")
            with self.assertRaisesRegex(ValueError, "Kern flags"):
                focus.analyze(raw, study)
            cmd[:] = old
        raw["images"]["kern"]["binary"] = raw["images"]["oldBuffer"]["binary"]
        with self.assertRaisesRegex(ValueError, "unchanged profile"):
            focus.analyze(raw, study)

    def test_optimized_profile(self):
        self.check_register_study(focus.PROFILE, focus.OPTIMIZED, "profiles", "Optimized profile")
        raw = json.loads(focus.OPTIMIZED.read_bytes())
        initial = json.loads(focus.OPTIMIZED.with_name("distance-optimized-initial.json").read_bytes())
        focus.summarize(initial, study=focus.PROFILE)
        self.assertNotEqual(initial["images"]["kern"]["compiler"], raw["images"]["kern"]["compiler"])
        for name, image in initial["images"].items():
            self.assertEqual(image["binary"], raw["images"][name]["binary"])
        raw["images"]["kern"]["command"].remove("--opt")
        with self.assertRaisesRegex(ValueError, "Kern flags"):
            focus.analyze(raw, focus.PROFILE)

    def test_loop_rotation(self):
        self.check_register_study(focus.ROTATE, focus.ROTATION, "division", "Loop rotation")
        raw = json.loads(focus.ROTATION.read_bytes())
        with self.assertRaises(ValueError):
            focus.analyze(raw, focus.CALLER)

    def test_register_calls(self):
        self.check_register_study(focus.CALLER, focus.CALLS, "bounds", "Registers across calls")
        raw = json.loads(focus.CALLS.read_bytes())
        with self.assertRaises(ValueError):
            focus.analyze(raw, focus.REUSE)
        raw["images"]["oldBuffer"]["command"][0] = focus.REUSE.prior
        with self.assertRaisesRegex(ValueError, "Kern flags"):
            focus.analyze(raw, focus.CALLER)

    def check_register_study(self, study, report, family, title):
        raw = json.loads(report.read_bytes())
        self.check_output_comparison(raw, study=study)
        self.assertEqual(raw["warm_ms"]["family_size"], 4)
        runs = json.loads(Path(f"evaluation/evidence/{family}.json").read_bytes())
        native = [r["compiler_sha256"] for r in runs if r["target"] == "x86_64" and not r["emulated"]]
        self.assertEqual(native, [raw["images"]["kern"]["compiler"]])
        text = (SRC / "README.md").read_text().split(f"## {title}\n", 1)[1].split("\n## ", 1)[0]
        for cell in raw["warm_ms"]["cells"].values():
            self.assertIn(interval(cell, 5), text)
        rust = raw["warm_ms"]["cells"]["kern / rustWord"]
        low, high = rust["simultaneous95"]
        for doc in (text, Path("docs/measurements.md").read_text()):
            self.assertIn(f"{1/rust['ratio']:.2f}, with a simultaneous 95% interval of {1/high:.2f} to {1/low:.2f}", doc)
        for target, key, bad in (
            (raw, "control", "0" * 64), (raw, "seed", focus.SEED),
            (raw["images"]["oldBuffer"], "binary", "a" * 64),
            (raw["images"]["kern"], "compiler", "a"*64 if study == focus.PROFILE else raw["images"]["oldDirect"]["compiler"]),
        ):
            saved, target[key] = target[key], bad
            with self.assertRaises(ValueError):
                focus.analyze(raw, study=study)
            target[key] = saved
        raw["warm_ms"]["cells"]["kern / rustWord"]["ratio"] = 1
        with self.assertRaisesRegex(ValueError, "warm estimates"):
            focus.summarize(raw, study=study)

    def check_output_comparison(self, raw, study=focus.LOOPS):
        data = focus.summarize(raw, study=study)
        self.assertEqual(len(raw["blocks"]), 64)
        self.assertEqual(len(raw["builds"]), 32)
        self.assertEqual(raw["wall_ms"]["family_size"], 14)
        self.assertEqual(len(spreadsheet(data).splitlines()), 13)
        title = {focus.SCAN:"Argument scanning", focus.STREAM:"Loop checks", focus.VECTOR:"Checked SIMD", focus.PROFILE:"Optimized profile", focus.ROTATE:"Loop rotation", focus.CALLER:"Registers across calls", focus.REUSE:"Register reuse",
                 focus.LOOPS:"Output buffering and loop code"}[study]
        section = (SRC/"README.md").read_text().split(f"## {title}\n")[1].split("\n## ")[0]
        lines = [line for line in section.splitlines() if line.startswith("| ")][2:]
        expected = []
        for left, right in focus.PAIRS:
            label = " / ".join(data["cases"][k]["name"] for k in (left, right))
            values = [interval(raw["wall_ms"]["cells"][f"{file} / {left} / {right}"], 3)
                      for file in focus.FIXTURES]
            expected.append("| " + " | ".join([label, *values]) + " |")
        self.assertCountEqual(lines, expected)
        for name, row in data["cases"].items():
            for size, file in zip(("large", "small"), focus.FIXTURES):
                trials = [b["trials"][name] for b in raw["blocks"] if b["block"] >= 0 and b["file"] == file]
                self.assertEqual(len(trials), 30)
                for metric in ("ms", "rss", "cpu"):
                    self.assertEqual(row[size][metric], sorted(t[metric] for t in trials)[14])
            for field, metric in (("ms", "build"), ("cpu", "buildCpu"), ("rss", "buildRss")):
                self.assertEqual(row[metric], sorted(b["trials"][name][field] for b in raw["builds"][2:])[14])

    def test_output_comparison_rejects_changes(self):
        raw = json.loads(focus.REPORT.read_bytes())
        for target, key, bad in (
            (raw, "scored", True), (raw, "blocks", raw["blocks"][:-1]), (raw, "cpu", -4),
            (raw["images"]["cWord"], "binary", "bad"),
            (raw["builds"][3], "block", 4), (raw["images"]["kern"], "command", []),
            (raw["images"]["rustWord"], "compiler", "other"),
            (raw["images"]["oldDirect"], "binary", "b" * 64),
            (raw["builds"][5]["trials"]["direct"], "output", {}),
            (raw["builds"][5]["trials"]["oldBuffer"], "binary", "b" * 64),
            (raw["blocks"][0]["trials"]["cWord"], "output", "a" * 64),
            (raw["blocks"][-1]["trials"]["kern"], "ms", 0),
        ):
            saved, target[key] = target[key], bad
            with self.assertRaises(ValueError):
                focus.analyze(raw)
            target[key] = saved
        raw["wall_ms"]["family_size"] = 0
        with self.assertRaises(ValueError):
            focus.summarize(raw)

    def test_warm_builds(self):
        raw = json.loads(builds.BUILDS.read_bytes())
        self.assertEqual(len(raw["blocks"]), 32)
        self.assertEqual(raw["wall_ms"]["family_size"], 14)
        data = {"cases": {k: {} for k in WORD_VARIANTS}}
        add_builds(data, raw)
        for key, row in data["cases"].items():
            samples = [b["trials"][key] for b in raw["blocks"][2:]]
            self.assertEqual(len(samples), 30)
            for field, metric in (("ms","build"), ("cpu","buildCpu"), ("rss","buildRss")):
                self.assertEqual(row[metric], sorted(s[field] for s in samples)[14])
        self.assertEqual(data["cases"]["kern"]["build"],
                         raw["wall_ms"]["cells"]["rustWord"]["candidate"]["median"])
        with self.assertRaises(ValueError):
            builds.analyze(dict(raw, blocks=raw["blocks"][1:]))
        with self.assertRaises(ValueError):
            builds.analyze(dict(raw, scored=True))
        for target, key, bad in (
            (raw, "runtime", "a"*64), (raw, "cache", "cold"),
            (raw["specs"]["cWord"], "command", ["cc"]), (raw["specs"]["kern"], "source", {}),
            (raw["blocks"][0]["trials"]["kern"], "binary", "b"*64),
            (raw["blocks"][4]["trials"]["cWord"], "cpu", 0),
            (raw["blocks"][-1]["trials"]["rustWord"], "rss", -1),
            (raw["blocks"][-1]["trials"]["rowKern"], "output", {}),
        ):
            saved, target[key] = target[key], bad
            with self.assertRaises(ValueError):
                builds.analyze(raw)
            target[key] = saved
        raw["wall_ms"]["cells"]["rustWord"]["ratio"] = 1
        with self.assertRaises(ValueError):
            add_builds(data, raw)

    def test_oracle_and_compiled_task(self):
        words = ["".join(s) for n in range(5) for s in itertools.product("ab", repeat=n)]
        words += ["sitting", "kitten", "xy" * 65, "z" * 1024, "", "a"]
        for a, b in itertools.combinations(words, 2):
            self.assertEqual(oracle(a, b), matrix(a, b))
        with tempfile.TemporaryDirectory(dir="build") as work:
            program = Path(work) / "distance"
            subprocess.run(["./kern", "build", SRC / "distance.kn", "--io", "-o", program], check=True)
            self.assertEqual(subprocess.check_output([program, *words]), expected(words))
            self.assertNotEqual(subprocess.run([program, "a", "a" * 1025], capture_output=True).returncode, 0)

    def test_report(self):
        report = json.loads(REPORT.read_text())
        summary = summarize(report)
        self.assertEqual(len(summary["cases"]), 19)
        self.assertEqual(summary["large"]["pairs"], 3828)
        self.assertEqual(summary["small"]["pairs"], 2556)
        self.assertEqual(summary["large"]["total"], 1454164)
        self.assertEqual(summary["small"]["total"], 554324)
        for file, fixture in report["fixtures"].items():
            self.assertEqual(fixture["sha256"], FILES[file][1])
        for item in report["cases"].values():
            self.assertEqual(len(item["build"]), 3 if item["bytes"] else 0)
            for samples in item["samples"].values():
                for sample in samples:
                    self.assertTrue(all(sample[key] > 0 for key in ("ms", "cpu", "rss")))

    def test_paired_run(self):
        raw = json.loads(Path("bench/distance-loops.json").read_bytes())
        output = paired(raw, summarize(json.loads(REPORT.read_bytes())))
        self.assertEqual(output["rounds"], 30)
        self.assertEqual(tuple(output["cases"]), VARIANTS)
        self.assertEqual(raw["wall_ms"]["family_size"], 24)
        for size, file in [("large","input.txt"), ("small","levenshtein-words.txt")]:
            for key in VARIANTS[1:]:
                cell = raw["wall_ms"]["cells"][f"{file} / {key}"]
                self.assertEqual(cell["baseline"]["median"], output["cases"][key][size]["ms"])
                self.assertEqual(cell["candidate"]["median"], output["cases"]["kern"][size]["ms"])
        for key, bad in [("output", "f"*64), ("ms", 0), ("cpu", -1), ("rss", 0)]:
            sample = raw["blocks"][0]["trials"]["frame"]
            before, sample[key] = sample[key], bad
            with self.assertRaises(ValueError):
                analyze(raw)
            sample[key] = before
        with self.assertRaises(ValueError):
            analyze(dict(raw, blocks=raw["blocks"][:-1]))
        with self.assertRaises(ValueError):
            analyze(dict(raw, scored=True))
        with self.assertRaises(ValueError):
            analyze(dict(raw, blocks=list(reversed(raw["blocks"]))))

    def test_block_comparison(self):
        raw = json.loads(Path("bench/distance-words.json").read_bytes())
        original = summarize(json.loads(REPORT.read_bytes()))
        data = paired(raw, original, words=True)
        self.assertEqual(tuple(data["cases"]), WORD_VARIANTS)
        self.assertEqual(len(raw["blocks"]), 64)
        self.assertEqual(raw["wall_ms"]["family_size"], 28)
        self.assertEqual(data["cases"]["rowKern"]["tokens"], original["cases"]["kern"]["tokens"])
        add_builds(data, json.loads(builds.BUILDS.read_bytes()))
        sheet = list(csv.DictReader(spreadsheet(data).splitlines()))
        self.assertEqual(len(sheet), 30)
        for row in sheet:
            for metric in ("warm_build_ms", "warm_build_cpu_ms", "warm_build_peak_kib"):
                self.assertGreater(float(row[metric]), 0)
        for file, size in [("input.txt", "large"), ("levenshtein-words.txt", "small")]:
            for key in WORD_VARIANTS[1:]:
                cell = raw["wall_ms"]["cells"][f"{file} / {key}"]
                self.assertEqual(cell["candidate"]["median"], data["cases"]["kern"][size]["ms"])
                self.assertEqual(cell["baseline"]["median"], data["cases"][key][size]["ms"])
        for key in ("cWord", "rustWord", "rowKern"):
            side = raw["blocks"][-1]["trials"][key]
            saved = side["output"]
            side["output"] = "0"*64
            with self.assertRaises(ValueError):
                analyze(raw, words=True)
            side["output"] = saved
        with self.assertRaises(ValueError):
            analyze(dict(raw, seed=0), words=True)
        raw["images"]["kern"]["source"] = raw["images"]["rowKern"]["source"]
        with self.assertRaises(ValueError):
            analyze(raw, words=True)
