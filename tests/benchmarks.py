"""Guard the exploratory comparison and website against stale or misleading output."""
import csv
from hashlib import sha256
from html import unescape
from html.parser import HTMLParser
import json
from pathlib import Path
import re
from statistics import median
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, "bench")
from bridge.report import summarize as scene_times
from bridge.run import cpu_model
from peer_tools import TOKEN_PEERS
from tokens import BRIEFS, ENCODING, IO, score, table, vectors


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids, self.links = set(), []
        self.select, self.options = None, {}

    def handle_endtag(self, tag):
        if tag == "select":
            self.select = None

    def handle_starttag(self, tag, items):
        attrs = dict(items)
        if "id" in attrs:
            if attrs["id"] in self.ids:
                raise ValueError("Duplicate id " + attrs["id"])
            self.ids.add(attrs["id"])
        if tag == "select":
            self.select = attrs.get("id")
            self.options[self.select] = []
        if tag == "option" and self.select and "value" in attrs:
            self.options[self.select].append(attrs["value"])
        self.links.extend(attrs[key] for key in ("href", "src") if key in attrs)


class Pilot(unittest.TestCase):
    def test_query_tokens(self):
        subprocess.run([sys.executable, "-B", "-m", "bench.query_tokens", "--check"],
                       check=True, timeout=30)

    def test_word_checks(self):
        import word_checks

        report = json.loads(Path("bench/word-checks.json").read_bytes())
        self.assertEqual(report["cases"], word_checks.CASES)
        self.assertEqual(report["modes"], word_checks.MODES)
        self.assertEqual(report["files"], word_checks.files())
        self.assertEqual(len(report["rounds"]), 5)
        for block in report["rounds"]:
            for name, modes in block.items():
                for mode, pair in modes.items():
                    old = "verified"
                    if name != "control" and mode == "default":
                        old = "E38"
                    elif name == "toggle":
                        old = "E47"
                    self.assertEqual(pair["before"][1], old)
                    self.assertEqual(pair["after"][1], "verified")
        self.assertIn(word_checks.table(report), Path("docs/word-checks.md").read_text())
        page = Page()
        page.feed(Path("docs/index.html").read_text())
        self.assertTrue({"word-laws", "word-replay", "word-mask", "word-result"} <= page.ids)
        self.assertIn("https://github.com/ParkerrDev/metal-lang/blob/master/docs/word-replay.md", page.links)
        data = json.loads(Path("docs/data.js").read_text().split(" = ", 1)[1].rstrip(";\n"))
        self.assertEqual(data["wordChecks"], [
            {"mask": str(m), "value": str(42 ^ m), "code": None if m else "E35"}
            for m in (0, 1, 5, -(1 << 63))])

    def test_port_sources(self):
        counts = {
            "examples/odd.kn": 57, "examples/odd.laws.kn": 115,
            "examples/raw.kn": 35, "examples/raw-arm.kn": 41,
            "examples/ports/odd-x86_64.kn": 72, "examples/ports/odd-aarch64.kn": 78,
            "proofs/RawPorts.lean": 2084,
            "examples/predict.kn": 56, "examples/specs/predict.kn": 43,
            "examples/ports/predict-x86_64.kn": 87, "examples/ports/predict-aarch64.kn": 95,
            "docs/proofs/Predict.lean": 2987,
            "examples/specs/odd.kn": 60, "docs/proofs/Odd.lean": 3084,
            "bench/compact/clamp.kn": 12, "examples/specs/clamp.kn": 13,
            "bench/compact/between.kn": 14, "examples/specs/between.kn": 15,
            "docs/proofs/Clamp.lean": 1203, "docs/proofs/Interval.lean": 1399,
            "examples/sensors.kn": 46, "examples/specs/median.kn": 44,
            "examples/protected.kn": 62, "examples/specs/protected.kn": 7,
            "docs/proofs/Median.lean": 6105, "docs/proofs/Protected.lean": 7587,
            "examples/vote-bits.kn": 19, "examples/vote-bits.laws.kn": 85,
            "examples/specs/vote-bits.kn": 22,
            "examples/ports/vote-bits-x86_64.kn": 58, "examples/ports/vote-bits-aarch64.kn": 68,
            "examples/replace-bits.kn": 54, "examples/specs/replace-bits.kn": 19,
            "docs/proofs/ReplaceBits.lean": 1546,
            "examples/mask.kn": 18, "examples/specs/mask.kn": 20,
            "examples/ports/mask-x86_64.kn": 54, "examples/ports/mask-aarch64.kn": 63,
            "docs/proofs/Mask.lean": 1326, "docs/proofs/Voter.lean": 1492,
            "proofs/WordProof.lean": 2656, "proofs/WordCode.lean": 1036,
        }
        for path, expected in counts.items():
            with self.subTest(path=path):
                self.assertEqual(len(ENCODING.encode(Path(path).read_bytes().decode())), expected)

        guide = Path("docs/word-replay.md").read_text()
        for label, source, spec, certificate in (
                ("Clamp", "bench/compact/clamp", "clamp", "Clamp"),
                ("Interval", "bench/compact/between", "between", "Interval"),
                ("Selector", "examples/mask", "mask", "Mask"),
                ("Voter", "examples/vote-bits", "vote-bits", "Voter"),
                ("Replace bits", "examples/replace-bits", "replace-bits", "ReplaceBits"),
                ("Predictor", "examples/predict", "predict", "Predict"),
                ("Odd number", "examples/odd", "odd", "Odd"),
                ("Median", "examples/sensors", "median", "Median"),
                ("Protected identity", "examples/protected", "protected", "Protected")):
            sizes = (counts[source + ".kn"], counts[f"examples/specs/{spec}.kn"],
                     counts[f"docs/proofs/{certificate}.lean"])
            self.assertIn(f"| {label} | " + " | ".join(f"{n:,}" for n in sizes) + " |", guide)

    def test_matched_programs(self):
        from copy import deepcopy
        import matched
        raw = json.loads(matched.REPORT.read_bytes())
        summaries = matched.summarize(raw)
        data = json.loads(Path("docs/data.js").read_text().split(" = ", 1)[1].rstrip(";\n"))
        self.assertEqual(summaries, data["matched"])
        sys.path.insert(0, ".")
        self.addCleanup(sys.path.pop, 0)
        intervals = matched.build_intervals(raw)
        self.assertEqual(intervals["family_size"], 9)
        for key, cell in intervals["cells"].items():
            self.assertEqual(data["strictBuilds"][key],
                             [round(v, 2) for v in (cell["ratio"], *cell["simultaneous95"])])
        page = Page()
        page.feed(Path("docs/index.html").read_text())
        self.assertEqual(page.options["program-task"], [*matched.CASES, "original"])
        self.assertEqual(page.options["pair-task"], list(matched.CASES))
        self.assertEqual(len(raw["runs"]), 33 * 3 * 11)
        for task, group in summaries.items():
            self.assertEqual(raw["images"][task]["Kern"], raw["images"][task]["Strict"])
            self.assertEqual(raw["sources"][task]["C"], raw["sources"][task]["Clang"])
            for name, row in group.items():
                trials = [r for r in raw["runs"] if r[1:3] == [task, name] and r[0] >= 0]
                self.assertEqual(len(trials), 31)
                self.assertEqual(median(r[4] for r in trials)/1000, row["process"])
                self.assertEqual(median(r[5] for r in trials[:7]), row["rss"])
                if name in matched.SCRIPTS:
                    self.assertEqual(set(row), {"process", "rss"})
                else:
                    self.assertEqual(median(r[3] for r in trials)/1e6, row["build"])
                    self.assertEqual(row["bytes"], raw["images"][task][name]["bytes"])
        for change in [
            lambda d: d["runs"].pop(),
            lambda d: d["runs"].reverse(),
            lambda d: d["runs"][70].__setitem__(5, None),
            lambda d: d["runs"][-1].__setitem__(4, 0),
            lambda d: d["commands"]["Strict"].remove("--strict"),
            lambda d: d["images"]["median"].pop("Rust"),
            lambda d: d["sources"]["clamp"]["Kern"].clear(),
            lambda d: d.update(scored=True),
        ]:
            changed = deepcopy(raw)
            change(changed)
            with self.assertRaises(ValueError):
                matched.summarize(changed)

    def test_launch_study(self):
        data = json.loads(Path("docs/data.js").read_text().split(" = ", 1)[1].rstrip(";\n"))
        fields = {"ms": "wall_ns", "kib": "maxrss_kib", "build_ms": "build_ns"}
        for study in ("chain-startup", "chain-select", "chain-registers"):
            archive = json.loads(Path(f"bench/{study}.json").read_bytes())
            self.assertFalse(archive["plan"]["scored"])
            with Path(f"docs/{study}.csv").open() as stream:
                rows = list(csv.DictReader(stream))
            cases = {(k, p, m) for k, group in archive["images"].items() for p in group if p != "Kern"
                     for m in ("ms", "kib")}
            if study != "chain-startup":
                cases.update((k, "Previous", "build_ms") for k in archive["images"])
            self.assertEqual(len(rows), len(cases))
            for row in rows:
                case, unit = row["case"], row["metric"]
                cases.remove((case, row["baseline"], unit))
                runs = [r for r in archive["runs"] if r["case"] == case and r["block"] >= 0]
                self.assertEqual((len(runs), row["scored"]), (30, "False"))
                for name, column in [("Kern", "kern_median"), (row["baseline"], "baseline_median")]:
                    if unit == "build_ms":
                        samples = [r["builds"][name] for r in runs]
                    else:
                        samples = [r["measurements"][name][fields[unit]] for r in runs]
                    value = sorted(samples)[14]
                    if unit != "kib":
                        value = round(value/1e6, 3)
                    self.assertEqual(float(row[column]), value)
                    if study == "chain-registers":
                        chart = dict(data["process"][unit][case])
                        self.assertEqual(chart["Prior Kern" if name == "Previous" else name], value)
                        self.assertEqual(data["launchSizes"][case][name], archive["images"][case][name]["bytes"])

    def test_selected_chain(self):
        import subprocess
        import tempfile
        sys.path.insert(0, ".")
        from evaluation.builds import registers, scale
        source = scale.sources(1000)["kn"]
        with tempfile.TemporaryDirectory() as tmp:
            src, exe = Path(tmp)/"input.kn", Path(tmp)/"program"
            src.write_bytes(source)
            subprocess.run(["./kern", "build", src, "--no-solver", "-o", exe], check=True, timeout=10)
            image = exe.read_bytes()
        registers.inspect(image, 1000, source)
        # Key, replacement, condition, return, second group edge, launch load and entry.
        end = int.from_bytes(image[24:32], "little")
        for offset in (178, 185, 191, 720, 1266, end-146+4, 24):
            changed = bytearray(image)
            changed[offset] ^= 1
            with self.assertRaises(ValueError):
                registers.inspect(changed, 1000, source)

    def test_selection_archive(self):
        sys.path.insert(0, ".")
        from evaluation.builds import registers, selection
        for change in [
            lambda d: d["runs"].pop(),
            lambda d: d["runs"][-1]["measurements"]["Kern"].update(output="0"*64),
            lambda d: d["runs"][12]["builds"].update(Kern=0),
            lambda d: d["runs"][39]["order"].reverse(),
            lambda d: d["images"]["BS-BUILD-0074"]["Kern"].update(sha256="0"*64),
            lambda d: d["images"]["BS-BUILD-0070"].pop("GCC"),
            lambda d: d.update(plan=dict(d["plan"], scored=True)),
        ]:
            for driver in (selection, registers):
                changed = json.loads(driver.REPORT.read_bytes())
                change(changed)
                with self.assertRaises(ValueError):
                    driver.analyze(changed)

    def test_no_free_failure(self):
        fail = dict(brief=12, source=8, passed=False)
        self.assertIsNone(score([fail])["result"])
        pair = score([fail, dict(brief=12, source=18, passed=True)])
        self.assertEqual((pair["program"], pair["task"], pair["result"]), (13, 25, 50))

    def test_counts(self):
        report = json.loads(Path("bench/tokens.json").read_text())
        self.assertEqual(report["encoding"], ENCODING.name)
        self.assertEqual(len(report["scores"]), 14)
        peers = json.loads(Path("bench/peer-tokens.json").read_text())
        self.assertEqual(set(peers["scores"]), set(TOKEN_PEERS))
        self.assertFalse(peers["scores"].keys() & report["scores"].keys())
        for key in ("encoding", "tiktoken", "briefs"):
            self.assertEqual(peers[key], report[key])
        all_scores = report["scores"] | peers["scores"]
        self.assertIn(table(all_scores), Path("docs/tokens.md").read_text())
        metrics = json.loads(Path("docs/data.js").read_text().split(" = ", 1)[1].rstrip(";\n"))["metrics"]
        self.assertEqual(metrics.keys(), all_scores.keys())
        for task, text in BRIEFS.items():
            brief = report["briefs"][task]
            self.assertEqual(brief["text"], text + IO)
            self.assertEqual(len(list(vectors(task))), brief["cases"])
        for name, row in all_scores.items():
            for key in ("program", "task", "result"):
                self.assertEqual(metrics[name][key], row[key])
            if name in TOKEN_PEERS:
                self.assertFalse({"build", "process", "rss", "bytes"} & metrics[name].keys())
            with self.subTest(name=name):
                self.assertEqual(set(row["tasks"]), set(BRIEFS))
                self.assertEqual(row["passed"], 3)
                for task, submission in row["tasks"].items():
                    self.assertTrue(submission["passed"])
                    self.assertEqual(metrics[name][task], submission["source"])
                    if name in TOKEN_PEERS:
                        path = f"bench/{task}.{TOKEN_PEERS[name][1]}"
                        self.assertEqual(list(submission["files"]), [path])
                    for path, digest in submission["files"].items():
                        self.assertEqual(sha256(Path(path).read_bytes()).hexdigest(), digest, path)
                    source = sum(len(ENCODING.encode(Path(p).read_bytes().decode())) for p in submission["files"])
                    self.assertEqual(source, submission["source"])
                    self.assertEqual(len(ENCODING.encode(BRIEFS[task]+IO)), submission["brief"])
                self.assertEqual(score(list(row["tasks"].values())),
                                 {key: value for key, value in row.items() if key != "tasks"})

    def test_program_field(self):
        subprocess.run([sys.executable, "-m", "evaluation.field.report", "--check"], check=True)
        subprocess.run([sys.executable, "-m", "unittest", "evaluation.field.test_field"], check=True)

    def test_matched_study(self):
        subprocess.run([sys.executable, "-m", "evaluation.matched.tokens", "--check"], check=True)
        subprocess.run([sys.executable, "-m", "unittest", "evaluation.matched.test_report"], check=True)

    def test_driver_tokens(self):
        subprocess.run([sys.executable, "-m", "evaluation.leaderboard.compact", "--check"], check=True)
        with Path("docs/driver-tokens.csv").open() as table:
            rows = list(csv.DictReader(table))
        for encoding in ("o200k_base", "cl100k_base", "p50k_base"):
            field = {r["implementation"]: int(r["source_tokens"]) for r in rows if r["encoding"] == encoding}
            self.assertEqual(len(field), 15)
            self.assertLessEqual(field["Metal · compact"], field["C"])
            self.assertLess(field["Metal · compact"], field["Go"])
        goals = json.loads(Path("docs/goals.json").read_bytes())
        tokens = next(g for g in goals if g["id"] == "TOKENS")
        self.assertIn("no more tokens than C", tokens["goal"])
        self.assertTrue(Path(tokens["evidence"]).is_file())

    def test_tokenizer_recount(self):
        import recount
        page = Page()
        page.feed(Path("docs/index.html").read_text())
        for menu in ("encoding", "pair-encoding"):
            self.assertEqual(tuple(page.options[menu]), recount.ENCODINGS)
        self.assertIn("tokenizers.csv", page.links)
        self.assertEqual(recount.REPORT.read_bytes(), recount.recount().encode())
        data = json.loads(Path("docs/data.js").read_text().split(" = ", 1)[1].rstrip(";\n"))
        self.assertEqual(recount.charts(data["metrics"]), data["tokenizers"])
        for name, rows in {"o200k_base": data["metrics"], **data["tokenizers"]}.items():
            self.assertEqual(set(rows), set(data["metrics"]))
            first = min(rows, key=lambda label: rows[label]["program"])
            self.assertEqual(first, "Kern" if name == "o200k_base" else "Julia")
            with recount.REPORT.open() as table:
                records = [r for r in csv.DictReader(table) if r["encoding"] == name]
            for label, summary in rows.items():
                trials = [dict(source=int(r["source_tokens"]), brief=int(r["brief_tokens"]), passed=True)
                          for r in records if r["implementation"] == label]
                self.assertEqual(len(trials), 3)
                costs = score(trials)
                for key in ("program", "task", "result"):
                    self.assertEqual(summary[key], costs[key])

    def test_induction(self):
        sys.path.insert(0, ".")
        self.addCleanup(sys.path.pop, 0)
        from evaluation.proof_tasks import addition, list_cost, set_cost
        data = json.loads(Path("docs/data.js").read_text().split(" = ", 1)[1].rstrip(";\n"))
        for topic, stem, suite, pattern, choices in (
            ("induction", "addition", addition, "plus(x,0) == {} by x", ["x", "succ(x)", "0"]),
            ("sequences", "sequences", list_cost, "len(map(xs,f)) == {} by xs", ["len(xs)", "1", "0"]),
            ("sets", "sets", set_cost, "union(xs,xs) == {} by xs", ["xs", "cons(true,xs)", "nil(bool)"]),
        ):
            with self.subTest(topic=topic):
                checks = data[topic]
                self.assertEqual([(r["rhs"], r["error"]) for r in checks["checks"]],
                                 list(zip(choices, [None, "E55", "E56"])))
                for row in checks["checks"]:
                    self.assertIn(pattern.format(row["rhs"]), row["code"])
                archive = json.loads(suite.REPORT.read_bytes())
                if topic == "induction":
                    self.assertFalse(archive["scored"])
                    samples = archive["blocks"]
                else:
                    self.assertFalse(archive["plan"]["scored"])
                    samples = archive["samples"]
                with Path(f"docs/proof-{stem}.csv").open() as stream:
                    sheet = list(csv.DictReader(stream))
                files = {k:v for k,v in suite.modules().items() if k not in ("previous", "current")}
                self.check_proof_sheet(archive, samples, sheet, files, checks)

    def check_proof_sheet(self, archive, samples, sheet, files, checks):
        self.assertEqual([r["checker"] for r in sheet], list(files))
        rows = []
        for row in sheet:
            name = row["checker"]
            trials = [t for b in samples if b["index"] >= 0
                      for t in b["trials"] if t["name"] == name]
            self.assertEqual(len(trials), 30)
            wall, cpu, rss = (sorted(t[k] for t in trials)[14] for k in ("ns", "cpu_ms", "peak_kib"))
            tokens = len(ENCODING.encode(files[name].decode()))
            self.assertEqual(tokens, archive["images"][name]["tokens"])
            self.assertEqual((float(row["wall_ms"]), float(row["cpu_ms"]), int(row["peak_kib"]),
                              int(row["source_bytes"]), int(row["source_tokens"])),
                             (wall / 1e6, cpu, rss, len(files[name]), tokens))
            rows.append([name, wall / 1e6, tokens, cpu, rss])
        self.assertEqual(checks["results"], rows)

    def test_pair_source_tokens(self):
        sys.path.insert(0, ".")
        self.addCleanup(sys.path.pop, 0)
        from evaluation.distance import oriented
        report = json.loads(oriented.REPORT.read_bytes())
        prior = json.loads(oriented.SCANS.read_bytes())["images"]
        for key, _, _, _, source in oriented.sources(prior):
            self.assertEqual(len(ENCODING.encode(source.decode())), report["images"][key]["tokens"])

    def test_cpu(self):
        page = Page()
        page.feed(Path("docs/index.html").read_text())
        data = json.loads(Path("docs/data.js").read_text().split(" = ", 1)[1].rstrip(";\n"))
        self.assertTrue({"cpu-process","cpu-prepared"} <= set(page.options["metric"]))
        self.assertEqual(page.options["cpu-peer"],["Rust","GCC","Clang","Previous"])
        self.assertEqual(page.options["cpu-size"],["1048576","4096","64","sorting","queries","decimal"])
        self.assertIn("cpu-results.csv",page.links)
        with Path("docs/cpu-results.csv").open() as file:
            rows = list(csv.DictReader(file))
        self.assertEqual(len(rows),192)
        cells = json.loads(Path("bench/micro-edges-intervals.json").read_bytes())["cells"]
        self.assertEqual(len(data["cpu"]),24)
        seen = set()
        for row in rows:
            mode,peer,size = row["mode"],row["baseline"],row["input_bytes"]
            key = "/".join((mode,row["case"],peer))
            seen.add(key)
            cell = cells[key]
            self.assertEqual((row["scored"],row["paired_blocks"]),("False","30"))
            values = [cell["baseline"]["median"]/1000,cell["candidate"]["median"]/1000,
                      cell["ratio"],*cell["simultaneous95"]]
            self.assertEqual([float(row[k]) for k in ("baseline_median_us","kern_median_us",
                "geometric_ratio","simultaneous95_low","simultaneous95_high")],values)
            series = data["cpu"][f"cpu-{mode}/{peer}/{size}"]
            self.assertEqual(len(series),8)
            self.assertEqual(series[(int(row["case"][-4:])-1)//3][1:], values)
        self.assertEqual(seen,set(cells))

    def test_sort_inputs(self):
        self.check_distributions("sorting","sort-keys.csv","records","131072",
            ["wide","sparse","two","equal","ascending","descending","reverse_ties"],"sort")

    def test_pattern_programs(self):
        page = Page()
        page.feed(Path("docs/index.html").read_text())
        self.assertIn("pattern-programs.csv", page.links)
        self.assertTrue({"cpu-sizes","pattern-sizes"} <= page.ids)
        data = json.loads(Path("docs/data.js").read_text().split(" = ",1)[1].rstrip(";\n"))
        archive = Path("bench/micro-lex-programs.csv")
        self.assertEqual(Path("docs/pattern-programs.csv").read_bytes(),archive.read_bytes())
        with archive.open() as stream:
            for row,(name,tokens,size,formatted) in zip(csv.DictReader(stream),data["patternPrograms"],strict=True):
                self.assertEqual((int(row["o200k_base"]),int(row["elf_bytes"])),(tokens,size))
                self.assertEqual(row["kernfmt_o200k_base"],str(formatted or ""))
        self.assertEqual(data["patternPrograms"][2:],data["cpuPrograms"][2:])
        self.assertEqual(data["patternPrograms"][0][1:],data["cpuPrograms"][1][1:])

    def test_map_queries(self):
        self.check_distributions("queries","map-queries.csv","records","65536",
                                 ["hits","misses","mixed","updates","clusters"],"queries")

    def test_decimal_widths(self):
        self.check_distributions("decimal","decimal-widths.csv","fields","49152",
                                 ["short","counter","mixed","wide","limits"],"widths")

    def check_distributions(self,study,filename,unit,count,names,trial):
        page = Page()
        page.feed(Path("docs/index.html").read_text())
        self.assertIn(filename,page.links)
        self.assertTrue({"cpu-download",study+"-download"} <= page.ids)
        data = json.loads(Path("docs/data.js").read_text().split(" = ",1)[1].rstrip(";\n"))
        self.assertEqual(len(data[study]),8)
        with (Path("docs")/filename).open() as file:
            rows = list(csv.DictReader(file))
        self.assertEqual(len(rows),8*len(names))
        results = json.loads(Path(f"bench/lex-{trial}-intervals.json").read_bytes())["cells"]
        seen = set()
        for row in rows:
            mode,name,peer = row["mode"],row["distribution"],row["baseline"]
            key = "/".join([mode,name,peer])
            seen.add(key)
            cell = results[key]
            self.assertEqual((row["scored"],row[unit],row["paired_blocks"]),("False",count,"30"))
            if study in ("queries","sorting"):
                self.assertEqual(row["input_bytes"],"1048576")
            values = [cell["baseline"]["median"]/1000,cell["candidate"]["median"]/1000,
                      cell["ratio"],*cell["simultaneous95"]]
            self.assertEqual([float(row[k]) for k in ("baseline_median_us","kern_median_us",
                "geometric_ratio","simultaneous95_low","simultaneous95_high")],values)
            series = data[study][f"cpu-{mode}/{peer}"]
            self.assertEqual(len(series),len(names))
            self.assertEqual(series[names.index(name)][1:],values)
        self.assertEqual(seen,set(results))

    def test_byte_comparison(self):
        page = Page()
        page.feed(Path("docs/index.html").read_text())
        series = json.loads(Path("docs/data.js").read_text().split(" = ",1)[1].rstrip(";\n"))["comparisons"]
        self.assertEqual(page.options["compare-position"],["equal","early","middle","last"])
        self.assertTrue({"compare-Previous","compare-libc"} <= set(page.options["metric"]))
        self.assertIn("compare-batches.csv",page.links)
        cells = json.loads(Path("bench/edges-batch-intervals.json").read_bytes())["cells"]
        labels = {8:"8 B",16:"16 B",31:"31 B",64:"64 B",256:"256 B",4093:"4,093 B",
                  4096:"4 KiB",65536:"64 KiB",1048576:"1 MiB"}
        self.assertEqual(len(series),8)
        with Path("docs/compare-batches.csv").open() as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(len(rows),72)
        for r in rows:
            n,pos,peer = int(r["input_bytes"]),r["first_difference"],r["baseline"]
            self.assertIn(pos,page.options["compare-position"])
            item = cells.pop(f"{n}/{pos}/{peer}")
            values = [item["baseline"]["median"],item["candidate"]["median"],
                      item["ratio"],*item["simultaneous95"]]
            self.assertEqual([float(r[key]) for key in ("baseline_median_ns","kern_median_ns",
                "geometric_ratio","simultaneous95_low","simultaneous95_high")],values)
            group = series[f"compare-{peer}/{pos}"]
            self.assertEqual(len(group),9)
            self.assertEqual(group[list(labels).index(n)],[labels[n],*values])
            index = {"early":3,"middle":n//2,"last":n-1,"equal":n}[pos]
            self.assertEqual(int(r["calls_per_batch"]),min(262144,33554432//(index+1)))
            self.assertEqual((r["scored"],r["paired_blocks"]),("False","30"))
        self.assertFalse(cells)

    def test_repeated_searches(self):
        page = Page()
        page.feed(Path("docs/index.html").read_text())
        charts = json.loads(Path("docs/data.js").read_text().split(" = ",1)[1].rstrip(";\n"))["scans"]
        self.assertEqual(set(charts),{"scan-Previous","scan-libc"})
        self.assertTrue(set(charts) <= set(page.options["metric"]))
        self.assertIn("scan-batches.csv",page.links)
        cells = json.loads(Path("bench/lanes-batch-intervals.json").read_bytes())["cells"]
        with Path("docs/scan-batches.csv").open() as file:
            rows = list(csv.DictReader(file))
        self.assertEqual(len(rows),24)
        seen = set()
        for i,row in enumerate(rows):
            n,pos,peer = int(row["input_bytes"]),row["match"],row["baseline"]
            key = f"{n}/{pos}/{peer}"
            seen.add(key)
            cell = cells[key]
            numbers = [cell["baseline"]["median"],cell["candidate"]["median"],
                       cell["ratio"],*cell["simultaneous95"]]
            self.assertEqual([float(row[field]) for field in ("baseline_median_ns","kern_median_ns",
                "geometric_ratio","simultaneous95_low","simultaneous95_high")],numbers)
            label = {64:"64 B",4096:"4 KiB",65536:"64 KiB",1048576:"1 MiB"}[n]
            self.assertEqual(charts["scan-"+peer][i%12],[f"{label} · {pos}",*numbers])
            self.assertEqual(int(row["calls_per_batch"]),1<<18 if pos=="early" else (1<<24)//n)
            self.assertEqual((row["paired_blocks"],row["scored"]),("30","False"))
        self.assertEqual(seen,set(cells))

    def test_cpu_programs(self):
        page = Page()
        page.feed(Path("docs/index.html").read_text())
        data = json.loads(Path("docs/data.js").read_text().split(" = ", 1)[1].rstrip(";\n"))
        self.assertIn("cpu-programs.csv",page.links)
        self.assertTrue({"cpu-programs","cpu-rows","cpu-formatted"} <= page.ids)
        with Path("docs/cpu-programs.csv").open() as file:
            rows = list(csv.DictReader(file))
        self.assertEqual(len(rows),5)
        for row,chart in zip(rows,data["cpuPrograms"],strict=True):
            source = Path(row["source_path"]).read_bytes()
            self.assertEqual(len(ENCODING.encode(source.decode())),int(row["o200k_base"]))
            formatted = row["kernfmt_o200k_base"]
            self.assertEqual(bool(formatted),row["program"] in ("Previous","Kern"))
            self.assertEqual([int(row["o200k_base"]),int(row["elf_bytes"]),
                              int(formatted) if formatted else None],chart[1:])
            self.assertEqual(row["scored"],"False")
            self.assertEqual(row["elf_interpreter"],str(row["program"] not in ("Previous","Kern")))
        self.assertEqual(rows[-1]["source_sha256"],rows[-2]["source_sha256"])

    def test_walks(self):
        page = Page()
        page.feed(Path("docs/index.html").read_text())
        data = json.loads(Path("docs/data.js").read_text().split(" = ", 1)[1].rstrip(";\n"))
        cells = json.loads(Path("bench/traversal-pool.json").read_bytes())["estimates"]["cells"]
        self.assertEqual(list(data["walks"]), ["walk-wall", "walk-cpu"])
        for choice, rows in data["walks"].items():
            self.assertIn(choice, page.options["metric"])
            metric = choice.removeprefix("walk-")
            self.assertEqual([r[0] for r in rows], ["Library", "Skew", "Single", "Balanced", "Flat", "Broad"])
            for name, *stats in rows:
                entry = cells[f"{name.lower()} / {metric}_ms"]
                self.assertEqual(stats, [entry["baseline"]["median"], entry["candidate"]["median"],
                                         entry["ratio"], *entry["simultaneous95"]])

    def test_utilities(self):
        page = Page()
        page.feed(Path("docs/index.html").read_text())
        data = Path("docs/data.js").read_text().removeprefix("const kernData = ").removesuffix(";\n")
        cases = json.loads(data)["utilities"]
        self.assertEqual(len(cases), 8)
        self.assertEqual(list(cases), page.options["metric"][-8:])
        self.assertEqual(page.options["utility-measure"],
                         ["wall", "cpu", "pss", "rss", "bytes", "wall-limit", "cpu-limit"])
        limits = json.loads(data)["limits"]
        self.assertEqual(list(limits), list(cases))
        paired = json.loads(data)["pairedTimes"]
        for key in cases:
            self.assertEqual(len(cases[key]), 6)
            for mode in ("tools","limits"):
                self.assertEqual(len(paired[key][mode]),3)
                if mode == "tools":
                    study, source = "lanes", "kern"
                else:
                    study = "widths" if key in ("files", "paths", "jpg", "links") else "search-limits"
                    source = "16"
                cells = json.loads(Path(f"bench/blood-{study}-intervals.json").read_bytes())["cells"]
                for peer, (estimate, low, high) in paired[key][mode].items():
                    self.assertTrue(0 < low <= estimate <= high)
                    name = peer.removeprefix("-j").lower()
                    cell = cells[f"{key} / {source} / {name}"]
                    self.assertEqual([estimate, low, high], [cell["ratio"], *cell["simultaneous95"]])
        with Path("docs/worker-limits.csv").open(newline="") as f:
            sweep = list(csv.DictReader(f))
        self.assertEqual(len(sweep), 64)
        for row in sweep:
            entry = limits[row["case"]]["-j"+row["worker_limit"]]
            self.assertEqual(entry, dict(wall=float(row["wall_ms"]), cpu=float(row["cpu_ms"])))
        self.assertIn("utility-results.csv", page.links)
        with Path("docs/utility-results.csv").open(newline="") as f:
            table = list(csv.DictReader(f))
        self.assertEqual(len(table), 48)
        self.assertEqual([(row["case"],row["tool"]) for row in table],
                         [(case, tool) for case, tools in cases.items() for tool in tools])
        for row in table:
            missing = row["tool"] == "Kern" and int(row["max_processes_seen"]) == 1
            for key in ("pss","rss"):
                self.assertEqual(row[f"sampled_tree_{key}_kib"] == "", missing)
                self.assertEqual(cases[row["case"]][row["tool"]][key] is None, missing)

    def test_build_scaling(self):
        page = Page()
        page.feed(Path("docs/index.html").read_text())
        self.assertIn("scale-builds.csv", page.links)
        self.assertIn("chain-builds.csv", page.links)
        self.assertIn("chain-registers.csv", page.links)
        self.assertIn("chain-select.csv", page.links)
        options = ["BS-BUILD-0074", "BS-BUILD-0070", "BS-BUILD-0066", "fast", "optimized"]
        self.assertEqual(page.options["scale-case"], options)
        data = Path("docs/data.js").read_text().removeprefix("const kernData = ").removesuffix(";\n")
        plots = json.loads(data)["scale"]
        self.assertEqual(set(plots), set(options))
        raw = json.loads(Path("bench/chain-builds.json").read_bytes())
        with Path("docs/chain-builds.csv").open() as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(len(rows), 19)
        for row in rows:
            case, peer = row["case"], row["baseline"]
            self.assertEqual(row["output"], "KTM" if case.startswith("lfetch/") else "ELF")
            for engine, label in [(peer, "baseline"), ("Kern", "kern")]:
                size = raw["images"][case][engine]["image"]["bytes"]
                self.assertEqual(int(row[label+"_bytes"]), size)
                self.assertEqual(json.loads(data)["scaleSizes"][case][engine], size)
            trials = [r["ns"] for r in raw["runs"] if r["case"] == case and r["block"] >= 0]
            self.assertEqual((len(trials), row["scored"]), (30, "False"))
            if case in options:
                values = dict(plots[case])
                before = values["Prior Kern" if peer == "Previous" else peer]
                after = values["Kern"]
            else:
                app, profile = case.split("/")
                (before, after), = [(a, b) for name, a, b in plots[profile] if name == app]
            for engine, key, value in [(peer, "baseline", before), ("Kern", "kern", after)]:
                ms = round(sorted(t[engine] for t in trials)[14]/1e6, 3)
                self.assertEqual((ms, ms), (value, float(row[key+"_median_ms"])))
        self.assertNotIn("Prior Kern", dict(plots["BS-BUILD-0074"]))
        for key in options[:3]:
            self.assertEqual(len(plots[key]), 4 if key == "BS-BUILD-0074" else 5)
            self.assertEqual(plots[key], sorted(plots[key], key=lambda row: row[1]))

    def test_order_plot(self):
        page = Page()
        page.feed(Path("docs/index.html").read_text())
        self.assertIn("order-builds.csv", page.links)
        self.assertEqual(page.options["order-state"], ["empty","existing"])
        data = Path("docs/data.js").read_text().removeprefix("const kernData = ").removesuffix(";\n")
        plots = json.loads(data)["orders"]
        raw = json.loads(Path("bench/order-builds.json").read_bytes())
        with Path("docs/order-builds.csv").open() as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(len(rows),10)
        for state in page.options["order-state"]:
            names = ["Full clamp","Clamp","Median","Between"]
            self.assertEqual([name for name,*_ in plots[state]["rows"]],names)
            for row in [r for r in rows if r["output"]==state]:
                self.assertEqual(row["scored"], "False")
                case = row["program"]
                trials = [x["runs"] for x in raw["trials"] if x["case"]==case
                          and x["state"]==state and x["block"]>=0]
                self.assertEqual(len(trials),30)
                label = "Full clamp" if case=="contracts" else case.title()
                _, z3, native = plots[state]["rows"][names.index(label)]
                compare = z3 if row["baseline"]=="z3" else plots[state]["rust"]
                for key,engine,value in [("order","order",native),("baseline",row["baseline"],compare)]:
                    expected = round(sorted(t[engine]["wall_ns"] for t in trials)[14]/1e6,3)
                    self.assertEqual((value,float(row[key+"_median_ms"])),(expected,expected))

    def test_incremental_plot(self):
        sys.path.insert(0, ".")
        self.addCleanup(sys.path.pop, 0)
        from evaluation.builds import incremental as study
        import subprocess
        subprocess.run(["node", "tests/session_plot.cjs"], check=True, timeout=10)
        data = json.loads(study.ARCHIVE.read_bytes())
        public = json.loads(Path("docs/data.js").read_text().split(" = ", 1)[1].rstrip(";\n"))
        summary, sheet = study.export()
        self.assertEqual(summary, public["incremental"])
        self.assertEqual(sheet, Path("docs/incremental.csv").read_text())
        self.assertEqual(len(data["samples"]), 224)
        self.assertEqual(data["intervals"]["family_size"], 14)
        for key in study.CASES:
            self.assertEqual(study.digest(study.edited(key)), study.PINS["inputs"][key])
            blocks = [x for x in data["samples"] if x["case"]==key and x["block"]>=2]
            self.assertEqual(len(blocks), 30)
            for phase in ("edit", "combined"):
                title, *values = summary[phase][list(study.CASES).index(key)]
                self.assertEqual(title, study.CASES[key][0])
                for side, plotted in zip(("baseline", "candidate"), values, strict=True):
                    times = [x[side]["edit_ns"]+(x[side]["prime_ns"] if phase=="combined" else 0)
                             for x in blocks]
                    self.assertEqual(plotted, round(sorted(times)[14]/1e6, 3))
        for name, value in (("acceptance", "PASS"), ("revision", "other"), ("pins", {}),
                            ("samples", data["samples"][1:])):
            with self.assertRaises(ValueError):
                study.compute({**data, name: value})
        trial = data["samples"][0]
        for bad in ({"artifact": "old"}, {"reply": {}}, {"edit_ns": 0}):
            with self.assertRaises(ValueError):
                study.validate_trial(trial["case"], "candidate", {**trial["candidate"], **bad})

    def test_proof_dependencies(self):
        sys.path.insert(0, ".")
        self.addCleanup(sys.path.pop, 0)
        from evaluation.builds import dependencies as study
        for comparison, counts in (
            (study.DEPENDENCIES, {"owner": (2,20), "row": (0,75), "progress": (18,90)}),
            (study.DISPATCH, {"row": (75,99), "progress": (90,122)}),
        ):
            with self.subTest(study=comparison.archive):
                self.check_proof_comparison(study, comparison, counts)

    def check_proof_comparison(self, study, comparison, changes):
        result = json.loads(comparison.archive.read_bytes())
        public = json.loads(Path("docs/data.js").read_text().split(" = ", 1)[1].rstrip(";\n"))
        rows, sheet = study.export(comparison)
        self.assertEqual(rows, public[comparison.archive.stem])
        self.assertEqual(sheet, Path("docs", comparison.archive.stem+".csv").read_text())
        self.assertEqual(len(result["samples"]), 320)
        self.assertEqual(result["intervals"]["family_size"], 20)
        for name, path in (("view", study.VIEW), ("laws", study.LAWS)):
            self.assertEqual(study.study.digest(path.read_bytes()), study.PINS[name])
        for idx, key in enumerate(study.CASES):
            if key in study.TODO:
                self.assertEqual(study.study.digest(study.edited(key)), study.PINS[key])
            samples = [r for r in result["samples"] if r["case"] == key and r["block"] >= 2]
            self.assertEqual(len(samples), 30)
            for phase in ("recheck", "total"):
                title, a, b = rows[phase][idx]
                self.assertEqual(title, study.CASES[key][0])
                for mode, shown in (("baseline", a), ("candidate", b)):
                    times = [r[mode]["edit_ns"] + (r[mode]["prime_ns"] if phase == "total" else 0)
                             for r in samples]
                    self.assertEqual(shown, round(sorted(times)[14]/1e6, 3))
        for name, value in (("acceptance", "PASS"), ("prior", "other"), ("revision", "unverified"),
                            ("pins", {}), ("samples", result["samples"][:-1])):
            with self.assertRaises(ValueError):
                study.compute({**result, name: value}, comparison)
        for key, counts in changes.items():
            trial = next(x for x in result["samples"] if x["case"] == key)
            self.assertEqual((trial["baseline"]["reply"]["reused"], trial["candidate"]["reply"]["reused"]), counts)
            for bad in ({"reply": trial["baseline"]["reply"]}, {"artifact": "wrong"}, {"prime_ns": 0}):
                with self.assertRaises(ValueError):
                    study.validate(key, "candidate", {**trial["candidate"], **bad}, comparison)

    def test_session_plot(self):
        page = Page()
        page.feed(Path("docs/index.html").read_text())
        self.assertIn("session-results.csv", page.links)
        self.assertIn("dependencies.csv", page.links)
        self.assertIn("dispatch.csv", page.links)
        self.assertEqual(page.options["session-phase"],
                         ["literal", "startup", "recheck", "total", "edit", "combined", "pair", "check", "build"])
        pilot = json.loads(Path("evaluation/builds/session-pairs.json").read_bytes())
        data = Path("docs/data.js").read_text().removeprefix("const kernData = ").removesuffix(";\n")
        plot = json.loads(data)["sessions"]
        with Path("docs/session-results.csv").open() as fh:
            rows = list(csv.DictReader(fh))
        self.assertEqual(len(rows), 18)
        for phase in ("pair", "check", "build"):
            names = [name for name, *_ in plot[phase]]
            self.assertEqual(names, ["lfetch", "clamp", "sum", "lfind", "lgrep", "lls"])
            for name, first, second in plot[phase]:
                trials = [r for r in pilot["observations"] if r["name"] == name]
                self.assertEqual(len(trials), 30)
                item, = [r for r in rows if r["phase"] == phase and r["program"] == name]
                self.assertEqual(item["scored"], "False")
                reuse = phase != "check" and all(t["session"]["proof"][1] == "hit" for t in trials)
                self.assertEqual(item["session_reused"], str(reuse))
                for side,value in (("standalone", first), ("session", second)):
                    expected = round(median(r[side][phase+"_ns"] for r in trials)/1e6, 3)
                    self.assertEqual((value, float(item[side+"_median_ms"])), (expected, expected))

    def test_pair_measures(self):
        page = Page()
        page.feed(Path("docs/index.html").read_text())
        general = ["wall", "cpu", "rss"]
        self.assertEqual(page.options["pair-measure"], general + ["sumrss", "pss"])
        data = json.loads(Path("docs/data.js").read_text().split(" = ", 1)[1].rstrip(";\n"))
        tasks = data["utilities"] | data["cli"]
        for key in ("literal", "empty", "apparent", "project", "sum"):
            for peer in ("Kern", "Blood"):
                for metric in general:
                    self.assertGreater(tasks[key][peer][metric], 0)

    def test_blood_scorecard(self):
        sys.path.insert(0, ".")
        self.addCleanup(sys.path.pop, 0)
        from evaluation.cli import scorecard
        table, csv_text = scorecard.summarize()
        self.assertEqual(Path("docs/blood.csv").read_text(), csv_text)
        self.assertEqual(len(table), 24)
        data = json.loads(Path("docs/data.js").read_text().split(" = ", 1)[1].rstrip(";\n"))
        self.assertEqual(data["blood"], table)
        page = Page()
        page.feed(Path("docs/index.html").read_text())
        self.assertEqual(page.options["blood-rows"], ["summary", "utilities", "walk", "lookup", "previous", "all", "glyphs", "annotations", "packed", "lexicon", "catalog", "survey", "indexed", "wide", "multiple", "triples", "streams", "phrases", "folding", "guards", "codec", "zstandard", "choices", "recursive", "lookaround", "backrefs", "runs", "regex", "subtrees", "branches", "settled", "ranked", "scale", "space", "awk", "updates", "compound", "groups", "objects", "queries", "thresholds", "columns", "words", "fields", "focus", "original", "search", "followups"])
        script = Path("docs/workloads.js").read_text()
        for key in table:
            self.assertIn(f'["{key}",', script)
        for metric, count in (("wall", 18), ("cpu", 21), ("rss", 24)):
            self.assertEqual(sum(row["SlopLang"][metric] < row["Blood"][metric]
                                 for row in table.values()), count)
        self.assertIn("Previous", table["empty"])

    def test_blood_suffix_replay(self):
        sys.path.insert(0, ".")
        self.addCleanup(sys.path.pop, 0)
        from evaluation.cli import scorecard, suffix
        original = json.loads(scorecard.FILES.read_bytes())
        latest = json.loads(Path("bench/cli-suffix.json").read_bytes())
        self.assertEqual(latest["acceptance"], "NOT_RUN")
        self.assertEqual(latest["warmup"], 2)
        self.assertEqual(latest["rounds"], suffix.ROUNDS)
        self.assertEqual(latest["sha256"], original["cases"]["suffix"]["sha256"])
        self.assertEqual(latest["sources"]["previous"], original["sources"]["lfind"])
        self.assertEqual(latest["compiler"], original["compiler"])
        for old, new in (("lfind", "previous"), ("bfd", "bfd"), ("measure", "measure")):
            self.assertEqual(latest["binaries"][new], original["binaries"][old])
        scores = scorecard.checked(latest["samples"], suffix.NAMES, suffix.ROUNDS)
        self.assertEqual([round(scores[k]["wall"], 2) for k in suffix.NAMES], [253.97, 267.12, 276.41])
        for name, counts in (("Previous", [21, 29, 11]), ("Blood", [19, 21, 30])):
            self.assertEqual([sum(row["SlopLang"][i] < row[name][i] for row in latest["samples"][2:])
                              for i in range(3)], counts)

    def test_blood_listing_replay(self):
        sys.path.insert(0, ".")
        self.addCleanup(sys.path.pop, 0)
        from evaluation.cli import listing, suffix
        data = json.loads(Path("bench/cli-listing.json").read_bytes())
        medians, intervals = listing.summarize(data)
        self.assertEqual((medians, intervals), (data["medians"], data["intervals"]))
        self.assertEqual(intervals["family_size"], 42)
        self.assertEqual(data["fixture"]["paths"], data["fixture"]["unrestricted"])
        self.assertEqual(data["commands"]["paths"]["SlopLang"], data["commands"]["unrestricted"]["SlopLang"])
        self.assertNotEqual(data["commands"]["paths"]["Blood"], data["commands"]["unrestricted"]["Blood"])
        self.assertEqual(data["observation"]["samples"], 236)
        self.assertIn("cpu_throttle_counter_increased", data["observation"]["risks"])
        for metric, count in (("wall", 5), ("cpu", 7), ("rss", 7)):
            self.assertEqual(sum(r["SlopLang"][metric] < r["Blood"][metric] for r in medians.values()), count)
        lower = {key for key in listing.KEYS if
                 intervals["cells"][key + "/Blood/wall_ms"]["simultaneous95"][1] < 1}
        self.assertEqual(lower, {"links", "suffix"})
        expected = dict(count=3, sha256=listing.digest([b"big/a", b"big/a", b"big/b"]))
        listing.verify_output(b"./big/b/\nbig/a\nbig/a\n", expected)
        for bad in (b"big/a\nbig/b\n", b"big/a\nbig/a\nbig/b", b"big/a\nbig/b\nbig/b\n"):
            with self.assertRaises(ValueError):
                listing.verify_output(bad, expected)
        samples = data["samples"][:]
        samples[3] = dict(reversed(list(samples[3].items())))
        for bad in ({"samples": samples}, {"samples": samples[:-1]}, {"acceptance": "PASS"},
                    {"commands": {**data["commands"], "empty": {}}}, {"cpus": [1, 1]}):
            with self.assertRaises(ValueError):
                listing.checked({**data, **bad})
        with tempfile.TemporaryDirectory(dir="build") as folder:
            wrong = Path(folder) / "wrong.kn"
            wrong.write_text("task { proc main() { return 0; } }")
            with self.assertRaisesRegex(ValueError, "wrong source"):
                suffix.sources(Path(folder), wrong, wrong)

    def test_blood_batch_replay(self):
        sys.path.insert(0, ".")
        self.addCleanup(sys.path.pop, 0)
        from evaluation.cli import listing
        data = json.loads(Path("bench/cli-batches.json").read_bytes())
        earlier = json.loads(Path("bench/cli-listing.json").read_bytes())
        self.assertEqual(data["compiler"], "97a2621241072d79122449e3fa90c8bb3e2f5a5179114a5e2275544830f451a3")
        for key in ("commands", "fixture", "rounds", "seed", "warmup", "columns", "cpus"):
            self.assertEqual(data[key], earlier[key])
        self.assertEqual(data["sources"]["previous"], earlier["sources"]["lfind"])
        medians, intervals = listing.summarize(data)
        self.assertEqual(data["medians"], medians)
        self.assertEqual(data["intervals"], intervals)
        self.assertEqual(intervals["family_size"], 42)
        self.assertEqual(sum(len(row) for block in data["samples"] for row in block.values()), 672)
        self.assertGreater(data["observation"]["samples"], 0)
        self.assertRegex(data["observation"]["sha256"], r"^[a-f0-9]{64}$")
        public = json.loads(Path("docs/data.js").read_text().split(" = ", 1)[1].rstrip(";\n"))
        self.assertEqual(public["bloodListing"], listing.comparisons())
        for key, row in medians.items():
            name = "listing-" + key
            self.assertEqual(public["bloodFollowups"][name], row)
            summary = public["bloodListing"][name]
            self.assertEqual(summary["count"], data["fixture"][key]["count"])
            blocks = data["samples"][data["warmup"]:]
            self.assertEqual(summary["rounds"], len(blocks))
            self.assertEqual(summary["sooner"], sum(
                block[key]["SlopLang"][0] < block[key]["Blood"][0] for block in blocks))
            for field, unit in zip(("wall", "cpu", "rss"), data["columns"], strict=True):
                self.assertEqual(summary[field], intervals["cells"][key + "/Blood/" + unit]["simultaneous95"])
        for bad in ({"revision": listing.FIRST}, {"compiler": "invalid"},
                    {"sources": earlier["sources"]}, {"binaries": earlier["binaries"]},
                    {"fixture": {**data["fixture"], "jpg": dict(count=16000, sha256="0" * 64)}}):
            with self.assertRaises(ValueError):
                listing.checked({**data, **bad})

    def test_blood_scan_replay(self):
        sys.path.insert(0, ".")
        self.addCleanup(sys.path.pop, 0)
        from evaluation.cli import scans
        study = json.loads(scans.ARCHIVE.read_bytes())
        medians, intervals = scans.summarize(study)
        self.assertEqual(medians, study["medians"])
        self.assertEqual(intervals, study["intervals"])
        self.assertEqual(intervals["family_size"], 36)
        self.assertEqual(sum(len(row) for block in study["samples"] for row in block.values()), 576)
        self.assertEqual(sum("/Blood/" in k and cell["simultaneous95"][1] < 1
                             for k, cell in intervals["cells"].items()), 18)
        earlier = [k for k, v in intervals["cells"].items()
                   if "/Previous/" in k and v["simultaneous95"][1] < 1]
        self.assertEqual(sum(k.endswith("wall_ms") for k in earlier), 3)
        self.assertEqual(sum(k.endswith("cpu_ms") for k in earlier), 4)
        self.assertEqual(study["observation"]["samples"], 28)
        self.assertIn("cpu_throttle_counter_increased", study["observation"]["risks"])
        summary, csv_table = scans.export()
        public = json.loads(Path("docs/data.js").read_text().split(" = ", 1)[1].rstrip(";\n"))
        self.assertEqual(summary, public["bloodSearch"])
        self.assertEqual(csv_table, Path("docs/blood-search.csv").read_text())
        self.assertEqual(summary["scores"], medians)
        for key in scans.KEYS:
            row = summary["detail"][key]
            self.assertEqual(row["count"], study["fixture"][key]["count"])
            self.assertEqual(row["sooner"], sum(b[key]["SlopLang"][0] < b[key]["Blood"][0]
                                                for b in study["samples"][study["warmup"]:]))
            for field, unit in zip(("wall", "cpu", "rss"), study["columns"], strict=True):
                self.assertEqual(row[field], intervals["cells"][key + "/Blood/" + unit]["simultaneous95"])
        expected = dict(count=3, sha256=scans.listing.digest([b"a", b"a", b"b"]),
                        ordered=scans.sha256(b"a\nb\na\n").hexdigest())
        scans.verify_output(b"a\nb\na\n", "literal", "Previous", expected)
        scans.verify_output(b"a\na\nb\n", "literal", "Blood", expected)
        for bad in (b"a\na\nb\n", b"a\nb\na", b"a\nb\n", b"a\nb\nb\n"):
            with self.assertRaises(ValueError):
                scans.verify_output(bad, "literal", "SlopLang", expected)
        for bad in ({"acceptance": "PASS"}, {"tree": ["0" * 64, 3725]}, {"zstd": "other"},
                    {"binaries": {}}, {"samples": study["samples"][:-1]}, {"commands": {}},
                    {"revisions": {}}, {"flags": []}, {"fixture": {}}):
            with self.assertRaises(ValueError):
                scans.checked({**study, **bad})

    def test_sprint_options(self):
        page = Page()
        page.feed(Path("docs/index.html").read_text())
        subprocess.run(["node", "tests/sprint.cjs"], check=True, timeout=20, text=True,
                       input=json.dumps(page.options["sprint-task"]))

    def test_disk_process_totals(self):
        sys.path.insert(0, ".")
        self.addCleanup(sys.path.pop, 0)
        from unittest.mock import patch
        from evaluation.cli import group_memory
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tool = root / "program"
            tool.touch()
            for pid, rss, pss in [(3, 120, 70), (4, 150, 100), (5, 35, 28)]:
                folder = root / str(pid)
                folder.mkdir()
                (folder / "exe").symlink_to(tool)
                (folder / "smaps_rollup").write_text(
                    f"Rss: {rss} kB\nPss: {pss} kB\nPss_Anon: 20 kB\nSwapPss: 2 kB\n")
            with patch.object(group_memory, "Path", return_value=root):
                self.assertEqual(group_memory.snapshot({3, 4, 5}, tool.stat()), (305, 198))
                with self.assertRaises(ValueError):
                    group_memory.snapshot({4}, (root / "4/smaps_rollup").stat())
                with self.assertRaises(FileNotFoundError):
                    group_memory.snapshot({3, 6}, tool.stat())

    def test_blood_run_replay(self):
        sys.path.insert(0, ".")
        self.addCleanup(sys.path.pop, 0)
        from evaluation.cli import listing, paired, regex, runs
        study = json.loads(runs.ARCHIVE.read_bytes())
        original = json.loads(regex.ARCHIVE.read_bytes())
        scores = runs.checked(study)
        self.assertEqual(scores, study["medians"])
        self.assertEqual(len(scores), 8)
        self.assertEqual(study["inputs"], original["inputs"])
        self.assertEqual(study["sources"]["previous"], original["sources"]["lgrep"])
        self.assertNotEqual(study["sources"]["lgrep"], study["sources"]["previous"])
        self.assertEqual(study["flags"], original["flags"])
        for program in ("measure", "bgrep", "rg"):
            self.assertEqual(study["binaries"][program], original["binaries"][program])
        for key, args in study["commands"].items():
            self.assertEqual(args["SlopLang"][1:], args["Previous"][1:])
            self.assertEqual({args[side][-1] for side in runs.NAMES}, {runs.JOBS[key][1]})
        samples = study["samples"]
        self.assertEqual(sum(len(p) for b in samples for p in b.values()), 1024)
        for peer, count in zip(runs.NAMES[1:], [239, 240, 240], strict=True):
            self.assertEqual(sum(row["SlopLang"][0] < row[peer][0]
                                 for b in samples[study["warmup"]:] for row in b.values()), count)
        intervals = listing.intervals(study, tuple(runs.JOBS), runs.NAMES)
        self.assertEqual(intervals, study["intervals"])
        self.assertEqual(intervals["family_size"], 72)
        for peer, count in zip(runs.NAMES[1:], [24, 24, 16], strict=True):
            cells = [v["simultaneous95"] for k, v in intervals["cells"].items() if k.split("/")[1] == peer]
            self.assertEqual(len(cells), 24)
            self.assertEqual(sum(hi < 1 for lo, hi in cells), count)
        public = json.loads(Path("docs/data.js").read_text().split(" = ", 1)[1].rstrip(";\n"))
        summary, sheet = runs.export()
        self.assertEqual(summary, public["bloodRuns"])
        self.assertEqual(sheet, Path("docs/blood-runs.csv").read_text())
        self.assertEqual(len(list(csv.DictReader(sheet.splitlines()))), 72)
        page = Page()
        page.feed(Path("docs/index.html").read_text())
        options = [v for v in page.options["sprint-task"] if v.startswith("runs-")]
        self.assertEqual(options, ["runs-" + k for k in scores])
        reordered = [dict(reversed(list(samples[0].items()))), *samples[1:]]
        for bad in ({"acceptance": "PASS"}, {"samples": samples[1:]}, {"samples": reordered},
                    {"cpus": [22, 22]}, {"flags": []}, {"revision": "other"},
                    *({key: {}} for key in runs.PINS)):
            with self.assertRaises(ValueError):
                runs.checked({**study, **bad})
        with tempfile.TemporaryDirectory() as root:
            (Path(root)/"t").write_bytes(b"1234\n5\n12345\n\x80\xff\xfa\nABCDEF\n!!!\nEND...!")
            _, expected = runs.study.inputs(Path(root), ["t"])
            for key, line in (("digits", b"12345"), ("bytes", b"\x80\xff\xfa"), ("upper", b"ABCDEF"),
                              ("punct", b"!!!"), ("tail", b"END...!")):
                paired.verify(b"t:" + line + b"\n", key, expected[key])

    def check_search_replay(self, runner, group_name, data_key, counts, wins, clear):
        from evaluation.cli import listing
        study = json.loads(runner.ARCHIVE.read_bytes())
        scores = runner.checked(study)
        self.assertEqual(scores, study["medians"])
        self.assertEqual(list(scores), list(runner.JOBS))
        samples = study["samples"]
        self.assertEqual(sum(len(row) for block in samples for row in block.values()), 32 * len(runner.NAMES) * len(counts))
        if group_name in ("codec", "zstandard"):
            self.assertEqual({k: v["files"] for k, v in study["inputs"].items()}, runner.FILES)
            for left, right in (("numbered", "joined"), ("source", "shards")):
                self.assertEqual(study["inputs"][left]["sha256"], study["inputs"][right]["sha256"])
                self.assertEqual(study["fixture"][left], study["fixture"][right])
        elif group_name in ("annotations", "glyphs"):
            self.assertEqual(study["commands"], runner.commands())
            self.assertEqual({k: (v["size"], v["rows"]) for k, v in study["inputs"].items()},
                             {"annotations": (3451283, 46752)})
        elif group_name == "packed":
            self.assertEqual(study["commands"], runner.commands())
            self.assertEqual(len(study["fixture"]), 34)
        elif group_name in ("catalog", "lexicon"):
            self.assertEqual(study["commands"], runner.commands())
            self.assertEqual({k: (v["size"], v["rows"]) for k, v in study["inputs"].items()},
                             {"ucd": (2175362, 40116), "locales": (649030, 19167)})
        elif group_name in ("wide", "indexed", "survey"):
            self.assertEqual(study["commands"], runner.commands())
            sizes = {"log": (159306, 2000), "project": (214988, 5109),
                     "rune": (205605, 5544), "later": (160117, 2000)}
            if group_name in ("indexed", "survey"):
                sizes.update(packages=(812069, 18937), stock=(607132, 10000))
            self.assertEqual({k: (v["size"], v["rows"]) for k, v in study["inputs"].items()}, sizes)
        elif group_name == "multiple":
            self.assertEqual(study["commands"], runner.commands())
            self.assertEqual({k: (v["size"], v["rows"]) for k, v in study["inputs"].items()},
                             {'log': (933082, 12000), 'project': (1030642, 24521), 'other': (1026009, 24521), 'later': (955351, 12000)})
        elif group_name in ("phrases", "streams", "triples"):
            for key, size, lines in (("log", 7155158, 90000), ("near", 3186688, 12288), ("source", 73000322, 2118903)):
                self.assertEqual((study["inputs"][key]["size"], study["inputs"][key]["rows"]), (size, lines))
            self.assertEqual(study["commands"], runner.commands())
        elif group_name == "folding":
            self.assertEqual((study["inputs"]["log"]["size"], runner.ROWS), (9741794, 115000))
            self.assertEqual(study["commands"], runner.commands())
        else:
            tree = study["inputs"]["tree"]
            self.assertEqual((tree["files"], tree["size"], tree["rows"]), (3725, 73000241, 2118903))
        self.assertEqual([study["fixture"][key]["count"] for key in scores], counts)
        for key, group in study["commands"].items():
            for name in runner.NAMES:
                if group_name in ("codec", "zstandard"):
                    paths = [f"{j:02}.zst" for j in range(runner.FILES[key])]
                    self.assertEqual(group[name][-len(paths):], paths)
                    self.assertEqual(group[name][-len(paths)-1], "fn ")
                    if name == "Previous" and group_name == "zstandard":
                        self.assertIn("pipefail", group[name])
                    else:
                        self.assertIn("-z", group[name])
                        self.assertIn("-j1", group[name])
                elif group_name == "packed":
                    argv = group[name]
                    self.assertEqual("--unicode" in argv, name in ("SlopLang", "Previous"))
                    self.assertNotIn("--no-unicode", argv)
                    self.assertIn("-j1", argv)
                    self.assertEqual("-v" in argv, key == "exclude")
                    count = study["fixture"][key].get("patterns", argv.count("-e"))
                    self.assertEqual(count, runner.JOBS[key][1])
                elif group_name in ("annotations", "glyphs", "catalog", "lexicon"):
                    argv = group[name]
                    suffix = ["-v"] if key == "exclude" else []
                    self.assertEqual(argv[argv.index("-j1"):], ["-j1", "-Fi", *suffix, "-f", "/patterns/" + key])
                    self.assertEqual("--unicode" in argv, name in ("SlopLang", "Previous"))
                    self.assertNotIn("--no-unicode", argv)
                elif group_name in ("multiple", "wide", "indexed", "survey"):
                    argv = group[name]
                    patterns = runner.JOBS[key][1]
                    self.assertEqual(argv[argv.index("-Fi")+1:], [x for w in patterns for x in ("-e", w)])
                    self.assertIn("-j1", argv)
                    self.assertEqual("--unicode" in argv, name in ("SlopLang", "Previous"))
                    self.assertNotIn("--no-unicode", argv)
                elif group_name in ("phrases", "folding", "streams", "triples"):
                    self.assertEqual(group[name][-1], runner.JOBS[key][1])
                    self.assertIn("-Fi", group[name])
                    self.assertEqual("--unicode" in group[name], name in ("SlopLang", "Previous"))
                    self.assertNotIn("--no-unicode", group[name])
                elif group_name == "recursive":
                    self.assertEqual(group[name][-1], runner.JOBS[key][0])
                    self.assertIn("-j1", group[name])
                    if name == "SlopLang":
                        self.assertEqual(group[name][1], "-r")
                    else:
                        self.assertEqual(group[name][3:5], ["--sort", "path"])
                elif group_name == "choices":
                    self.assertEqual(group[name][-1], runner.JOBS[key][1])
                    self.assertIn("-j1", group[name])
                    if name in ("SlopLang", "Previous"):
                        self.assertEqual(group[name][1], "-E")
                        self.assertEqual(group[name][1:], group["SlopLang"][1:])
                    else:
                        self.assertEqual(group[name][3:5], ["--sort", "path"])
                else:
                    self.assertEqual(group[name][1], "-P")
                    self.assertEqual(group[name][-1], runner.JOBS[key][1])
                if name in ("Blood", "ripgrep") and group_name not in ("phrases", "folding", "streams", "triples", "multiple", "wide", "indexed", "survey", "catalog", "lexicon", "packed", "annotations", "glyphs"):
                    self.assertIn("--no-unicode", group[name])
        intervals = listing.intervals(study, tuple(runner.JOBS), runner.NAMES)
        self.assertEqual(intervals, study["intervals"])
        self.assertEqual(intervals["family_size"], 3 * (len(runner.NAMES) - 1) * len(counts))
        if group_name in ("triples", "packed"):
            self.assertEqual(intervals["draws"], 10_000)
            self.assertTrue(all(c["simultaneous95"] is None for c in intervals["cells"].values()))
            intervals = runner.study.local_intervals(study)
            self.assertEqual(intervals, study["supplemental"])
            self.assertEqual(intervals["draws"], 61_200 if group_name == "packed" else 50_400)
            self.assertEqual(intervals["family_size"], 306 if group_name == "packed" else 252)
        for peer, faster, lower in zip(runner.NAMES[1:], wins, clear, strict=True):
            self.assertEqual(sum(row["SlopLang"][0] < row[peer][0]
                                 for block in samples[study["warmup"]:] for row in block.values()), faster)
            self.assertEqual(sum(c["simultaneous95"][1] < 1 for key, c in intervals["cells"].items()
                                 if f"/{peer}/" in key), lower)
        public = json.loads(Path("docs/data.js").read_text().split(" = ", 1)[1].rstrip(";\n"))
        summary, sheet = runner.export()
        self.assertEqual(summary, public[data_key])
        self.assertEqual(sheet, Path(f"docs/blood-{group_name}.csv").read_text())
        rows = list(csv.DictReader(sheet.splitlines()))
        self.assertEqual(len(rows), 3 * (len(runner.NAMES) - 1) * len(counts))
        for row in rows:
            key = row["workload"]
            if group_name == "recursive":
                import shlex
                root, args = runner.JOBS[key]
                self.assertEqual(shlex.split(row["arguments"]), [*args, root])
                self.assertEqual(row["output_unit"], "paths" if "--files" in args or "-Fl" in args else "matching lines")
                self.assertEqual(int(row["output_count"]), study["fixture"][key]["count"])
            elif group_name in ("catalog", "lexicon", "packed", "annotations", "glyphs"):
                self.assertEqual(int(row["patterns"]), runner.JOBS[key][1])
                self.assertEqual(int(row["returned_lines"]), study["fixture"][key]["count"])
                self.assertEqual(int(row["inverted"]), int(key == "exclude"))
                cell = intervals["cells"][f"{key}/{row['baseline']}/{row['metric']}"]
                for col, value in zip(("low", "high"), cell["simultaneous95"], strict=True):
                    self.assertEqual(row["simultaneous_95_" + col], format(value, ".12g"))
            elif group_name in ("multiple", "wide", "indexed", "survey"):
                self.assertEqual(json.loads(row["patterns"]), list(runner.JOBS[key][1]))
                self.assertEqual(int(row["matching_lines"]), study["fixture"][key]["count"])
                if group_name in ("wide", "indexed", "survey"):
                    field = "reserved_first_run" if group_name in ("indexed", "survey") else "reserved"
                    self.assertEqual(int(row[field]), int(key in runner.RESERVED))
                    cell = intervals["cells"][f"{key}/{row['baseline']}/{row['metric']}"]
                    for col, value in zip(("low", "high"), cell["simultaneous95"], strict=True):
                        self.assertEqual(row["simultaneous_95_" + col], format(value, ".12g"))
                else:
                    self.assertEqual(int(row["added_in_second_run"]), int(key in runner.ADDED))
            else:
                self.assertEqual(row["pattern"], runner.JOBS[key][1])
                self.assertEqual(int(row["matching_lines"]), study["fixture"][key]["count"])
                if group_name == "triples":
                    self.assertEqual(int(row["supplemental_bootstrap_draws"]), intervals["draws"])
                    self.assertEqual(int(row["reserved"]), int(key in runner.RESERVED))
                    cell = intervals["cells"][f"{key}/{row['baseline']}/{row['metric']}"]
                    for col, value in zip(("low", "high"), cell["simultaneous95"], strict=True):
                        self.assertEqual(row["simultaneous_95_" + col], format(value, ".12g"))
        page = Page()
        page.feed(Path("docs/index.html").read_text())
        options = [v for v in page.options["sprint-task"] if v.startswith(group_name + "-")]
        self.assertEqual(options, [group_name + "-" + k for k in scores])
        reordered = [dict(reversed(list(samples[0].items()))), *samples[1:]]
        for bad in ({"acceptance": "PASS"}, {"samples": samples[1:]}, {"samples": reordered},
                    {"cpus": [22, 22]}, {"flags": []}, {"revision": "other"},
                    *({key: {}} for key in runner.PINS)):
            with self.assertRaises(ValueError):
                runner.checked({**study, **bad})

    def test_codec_replay(self):
        sys.path.insert(0, ".")
        self.addCleanup(sys.path.pop, 0)
        from evaluation.cli import codec, zstandard
        self.check_search_replay(codec, "codec", "bloodCodec",
                                 [11960, 11960, 3037, 3037, 4096, 256],
                                 [178, 179, 180], [18, 18, 13])
        study = json.loads(codec.ARCHIVE.read_bytes())
        original = json.loads(zstandard.ARCHIVE.read_bytes())
        for field in ("inputs", "fixture"):
            self.assertEqual(study[field], original[field])
        for field in ("binaries", "sources"):
            self.assertEqual(study[field]["previous"], original[field]["lgrep"])
        for key, group in study["commands"].items():
            self.assertEqual(group["Previous"], ["/previous", *group["SlopLang"][1:]])
            for peer in ("SlopLang", "Blood", "ripgrep"):
                self.assertEqual(group[peer], original["commands"][key][peer])

    def test_zstandard_replay(self):
        sys.path.insert(0, ".")
        self.addCleanup(sys.path.pop, 0)
        from evaluation.cli import choices, zstandard
        self.check_search_replay(zstandard, "zstandard", "bloodZstandard",
                                 [11960, 11960, 3037, 3037, 4096, 256],
                                 [14, 117, 59], [6, 14, 9])
        study = json.loads(zstandard.ARCHIVE.read_bytes())
        previous = json.loads(choices.ARCHIVE.read_bytes())
        self.assertEqual(study["binaries"]["previous"], previous["binaries"]["lgrep"])
        self.assertEqual(study["sources"]["previous"], previous["sources"]["lgrep"])

    def test_blood_choices_replay(self):
        sys.path.insert(0, ".")
        self.addCleanup(sys.path.pop, 0)
        from evaluation.cli import choices, paired, recursive
        self.check_search_replay(choices, "choices", "bloodChoices",
                                 [1368, 2590, 2153, 14939, 78859, 6382, 3743, 62896, 21184, 2672, 10500, 4515],
                                 [359, 360, 313], [36, 36, 18])
        study = json.loads(choices.ARCHIVE.read_bytes())
        previous = json.loads(recursive.ARCHIVE.read_bytes())
        self.assertEqual(study["binaries"]["previous"], previous["binaries"]["lgrep"])
        self.assertEqual(study["sources"]["previous"], previous["sources"]["lgrep"])
        with tempfile.TemporaryDirectory() as root:
            (Path(root)/"t").write_bytes(b"FIXME TODO\n# HACK\nabc_u8 i16 u80\nmod abc;\n \t//! Hello")
            _, expected = choices.study.inputs(Path(root), ["t"])
            paired.verify(b"t:FIXME TODO\nt:# HACK\n", "todos", expected["todos"])
            paired.verify(b"t:abc_u8 i16 u80\n", "types", expected["types"])
            paired.verify(b"t:mod abc;\n", "imports", expected["imports"])
            paired.verify(b"t: \t//! Hello\n", "docs", expected["docs"])

    def test_blood_recursive_replay(self):
        sys.path.insert(0, ".")
        self.addCleanup(sys.path.pop, 0)
        from evaluation.cli import recursive, paired
        self.check_search_replay(recursive, "recursive", "bloodRecursive",
                                 [3623, 3725, 292, 1305, 5521, 49855, 242, 11184, 1606, 3734, 17, 20194, 3076, 8, 274, 2511],
                                 [474, 479], [48, 48])
        with tempfile.TemporaryDirectory() as root:
            files = ["tree/a.rs", "tree/a/z", "tree/tests/x.rs", "tree/.dot", "tree/vendor/mod.rs",
                     "tree/core/src/num/mod.rs", "tree/n/README.md", "tree/n/hidden.md"]
            for file in files:
                path = Path(root)/file
                path.parent.mkdir(exist_ok=True, parents=True)
                path.write_bytes(b"x\nTODO pub struct A")
            _, expected = recursive.inputs(Path(root), files)
            paired.verify(b"project/demo/keep.skip\nproject/demo/plain\nproject/src/a/z\nproject/src/a.rs\n"
                          b"project/src/core/src/num/mod.rs\nproject/src/n/README.md\n", "project", expected["project"])
            paired.verify(b"tree/a.rs:TODO pub struct A\ntree/core/src/num/mod.rs:TODO pub struct A\n"
                          b"tree/vendor/mod.rs:TODO pub struct A\n", "filter", expected["filter"])
            self.assertEqual(expected["hidden"]["count"], 8)
            self.assertEqual(expected["projectall"]["count"], 17)
            self.assertEqual(expected["numbered"]["count"], 7)

    def test_blood_annotations_replay(self):
        sys.path.insert(0, ".")
        self.addCleanup(sys.path.pop, 0)
        from evaluation.cli import annotations, glyphs
        first = json.loads(annotations.ARCHIVE.read_bytes())
        retest = json.loads(glyphs.ARCHIVE.read_bytes())
        for field in ("inputs", "commands", "fixture", "columns", "seed", "cpus", "flags"):
            self.assertEqual(first[field], retest[field])
        self.assertEqual(first["binaries"]["lgrep"], retest["binaries"]["previous"])
        self.assertEqual(first["sources"]["lgrep"], retest["sources"]["previous"])
        for name in ("measure", "bgrep", "rg"):
            self.assertEqual(first["binaries"][name], retest["binaries"][name])
        counts = [first["fixture"][key]["count"] for key in annotations.JOBS]
        self.check_search_replay(annotations, "annotations", "bloodAnnotations", counts, [298, 211, 290], [36, 28, 11])
        self.check_search_replay(glyphs, "glyphs", "bloodGlyphs", counts, [479, 456, 423], [48, 44, 27])
        probe = json.loads(Path("bench/cli-annotations-probe.json").read_bytes())
        self.assertEqual(list(probe), list(annotations.JOBS))
        self.assertEqual(probe["ta"]["Previous"]["probeExact"], 1_577_127)
        self.assertEqual(probe["ta"]["SlopLang"]["probeExact"], 3_647)
        self.assertEqual(probe["small"]["SlopLang"]["probeIndexed"], 0)
        for key in ("hi", "th", "ta", "ka", "mixed", "exclude"):
            self.assertGreaterEqual(probe[key]["SlopLang"]["probeIndexed"], 40)
            self.assertEqual(probe[key]["SlopLang"]["probeFallback"], 0)

    def test_blood_packed_replay(self):
        sys.path.insert(0, ".")
        self.addCleanup(sys.path.pop, 0)
        from evaluation.cli import lexicon, packed, survey
        joint = json.loads(packed.ARCHIVE.read_bytes())
        catalogs = json.loads(lexicon.ARCHIVE.read_bytes())
        projects = json.loads(survey.ARCHIVE.read_bytes())
        for field in ("inputs", "commands", "fixture"):
            self.assertEqual(joint[field], catalogs[field] | projects[field])
        for previous in (catalogs, projects):
            self.assertEqual(joint["compiler_image"], previous["compiler_image"])
            self.assertEqual(joint["binaries"]["previous"], previous["binaries"]["lgrep"])
            for name in ("measure", "bgrep", "rg"):
                self.assertEqual(joint["binaries"][name], previous["binaries"][name])
        counts = [joint["fixture"][key]["count"] for key in packed.JOBS]
        self.check_search_replay(packed, "packed", "bloodPacked", counts, [1013, 1020, 717], [102, 102, 44])
        probe = json.loads(Path("bench/cli-packed-probe.json").read_bytes())
        self.assertEqual(list(probe), list(survey.JOBS))
        self.assertEqual(probe["actions"]["Previous"]["probeIndexed"], 56)
        self.assertEqual(probe["actions"]["SlopLang"]["probeIndexed"], 64)
        self.assertEqual(probe["actions"]["SlopLang"]["probeHits"], 0)

    def test_blood_catalog_replay(self):
        sys.path.insert(0, ".")
        self.addCleanup(sys.path.pop, 0)
        from evaluation.cli import catalog, indexed, lexicon, survey
        first = json.loads(catalog.ARCHIVE.read_bytes())
        retest = json.loads(lexicon.ARCHIVE.read_bytes())
        repeat = json.loads(survey.ARCHIVE.read_bytes())
        prior = json.loads(indexed.ARCHIVE.read_bytes())
        self.assertEqual(first["binaries"], prior["binaries"])
        self.assertEqual(retest["sources"]["previous"], first["sources"]["lgrep"])
        self.assertEqual(retest["binaries"], repeat["binaries"])
        self.assertEqual(retest["compiler_image"], repeat["compiler_image"])
        for key in ("inputs", "commands", "fixture"):
            self.assertEqual(first[key], retest[key])
            self.assertEqual(prior[key], repeat[key])
        for name in ("measure", "bgrep", "rg"):
            self.assertEqual(first["binaries"][name], retest["binaries"][name])
        counts = [81, 711, 1397, 5953, 68, 319, 728, 74, 89, 76, 447, 19060]
        self.check_search_replay(catalog, "catalog", "bloodCatalog", counts, [181, 279, 291], [24, 30, 16])
        self.check_search_replay(lexicon, "lexicon", "bloodLexicon", counts, [358, 360, 314], [36, 36, 20])
        self.check_search_replay(survey, "survey", "bloodSurvey",
                                 [4, 4, 4, 24, 236, 241, 643, 977, 17, 64, 256, 938, 1172, 99, 1205, 128,
                                  5631, 4701, 103, 353, 52, 353], [641, 660, 264], [64, 66, 5])
        probes = json.loads(Path("bench/cli-catalog-probe.json").read_bytes())
        self.assertEqual(list(probes), list(catalog.JOBS))
        self.assertEqual(probes["codes4096"]["Previous"]["probeFallback"], 28)
        self.assertEqual(probes["codes4096"]["SlopLang"]["probeFallback"], 0)
        self.assertEqual(probes["exclude"]["Previous"]["probeIndexed"], 0)
        self.assertGreaterEqual(probes["exclude"]["SlopLang"]["probeIndexed"], 40)

    def test_blood_indexed_replay(self):
        sys.path.insert(0, ".")
        self.addCleanup(sys.path.pop, 0)
        from evaluation.cli import indexed, indexed_before, wide
        first = json.loads(indexed_before.ARCHIVE.read_bytes())
        study = json.loads(indexed.ARCHIVE.read_bytes())
        prior = json.loads(wide.ARCHIVE.read_bytes())
        self.assertEqual(indexed_before.checked(first), first["medians"])
        self.assertEqual(first["sources"]["previous"], prior["sources"]["lgrep"])
        self.assertEqual(study["sources"]["previous"], first["sources"]["lgrep"])
        self.assertEqual(study["binaries"]["previous"], first["binaries"]["lgrep"])
        for name in ("inputs", "commands", "fixture"):
            self.assertEqual(study[name], first[name])
            for key, value in prior[name].items():
                self.assertEqual(study[name][key], value)
        losses = {k for k, v in first["intervals"]["cells"].items()
                  if "/Blood/" in k and v["simultaneous95"][0] > 1}
        self.assertEqual(losses, {f"{k}/Blood/{metric}_ms" for k in ("actions", "inventory")
                                  for metric in ("wall", "cpu")})
        self.check_search_replay(indexed, "indexed", "bloodIndexed",
                                 [4, 4, 4, 24, 236, 241, 643, 977, 17, 64, 256, 938, 1172, 99, 1205, 128,
                                  5631, 4701, 103, 353, 52, 353], [650, 659, 415], [66, 66, 14])
        detail = indexed.export()[0]["detail"]
        self.assertEqual([key for key, row in detail.items() if row["reservedFirstRun"]],
                         ["actions", "geometry", "options", "python", "inventory", "depots"])
        counts = json.loads(Path("bench/cli-indexed-probe.json").read_bytes())
        before = json.loads(Path("bench/cli-indexed-before-probe.json").read_bytes())
        self.assertEqual(list(counts), list(indexed.JOBS))
        for key, row in detail.items():
            self.assertEqual(row["patterns"], list(indexed.JOBS[key][1]))
            self.assertEqual(counts[key]["Previous"], before[key]["SlopLang"])
        for key in ("inventory", "depots"):
            self.assertEqual(before[key]["SlopLang"]["probeFallback"], 10)
            self.assertLess(counts[key]["SlopLang"]["probeFallback"], 10)

    def test_blood_wide_replay(self):
        sys.path.insert(0, ".")
        self.addCleanup(sys.path.pop, 0)
        from evaluation.cli import multiple, wide
        study = json.loads(wide.ARCHIVE.read_bytes())
        prior = json.loads(multiple.ARCHIVE.read_bytes())
        self.assertEqual(study["sources"]["previous"], prior["sources"]["lgrep"])
        self.check_search_replay(wide, "wide", "bloodWide",
                                 [4, 4, 4, 24, 236, 241, 643, 977, 17, 64, 256, 938, 1172, 99, 1205, 128],
                                 [472, 480, 446], [47, 48, 28])
        detail = wide.export()[0]["detail"]
        self.assertEqual([key for key, row in detail.items() if row["reserved"]],
                         ["syntax", "layout", "extensions", "scripts", "tasks"])
        for key, row in detail.items():
            self.assertEqual(row["patterns"], list(wide.JOBS[key][1]))
        cells = study["intervals"]["cells"]
        for peer in ("Blood", "ripgrep"):
            unresolved = [k for k, v in cells.items() if f"/{peer}/" in k and v["simultaneous95"][1] >= 1]
            self.assertEqual(unresolved, ["words64/Blood/wall_ms"] if peer == "Blood" else [])

    def test_blood_multiple_replay(self):
        sys.path.insert(0, ".")
        self.addCleanup(sys.path.pop, 0)
        from evaluation.cli import listing, multiple, multiple_before, multiple_middle, triples
        older = json.loads(multiple_before.ARCHIVE.read_bytes())
        middle = json.loads(multiple_middle.ARCHIVE.read_bytes())
        data = json.loads(multiple.ARCHIVE.read_bytes())
        self.assertEqual(multiple_middle.checked(middle), middle["medians"])
        self.assertEqual(listing.intervals(middle, tuple(multiple.JOBS), multiple.NAMES), middle["intervals"])
        for field in ("inputs", "fixture", "commands"):
            self.assertEqual(middle[field], data[field])
        for field in ("sources", "binaries"):
            self.assertEqual(middle[field]["previous"], older[field]["lgrep"])
            self.assertEqual(data[field]["previous"], middle[field]["lgrep"])
        self.assertEqual(multiple_before.checked(older), older["medians"])
        self.assertEqual(listing.intervals(older, tuple(multiple_before.JOBS), multiple_before.NAMES),
                         older["intervals"])
        self.assertEqual(older["sources"]["previous"], json.loads(triples.ARCHIVE.read_bytes())["sources"]["lgrep"])
        self.assertEqual(tuple(multiple.JOBS), (*multiple_before.JOBS, *multiple.ADDED))
        for field in ("inputs", "fixture", "commands"):
            for key, expected in older[field].items():
                self.assertEqual(data[field][key], expected)
        self.check_search_replay(multiple, "multiple", "bloodMultiple",
                                 [1151, 2008, 91, 404, 1011, 12000, 168, 559, 70, 105, 139, 124,
                                  43, 12000, 43, 99, 121, 186, 1213, 3052, 1013, 3123], [654, 656, 336], [66, 66, 3])
        detail = multiple.export()[0]["detail"]
        self.assertEqual([k for k, row in detail.items() if row["added_in_second_run"]], list(multiple.ADDED))
        for k, row in detail.items():
            self.assertEqual(row["patterns"], list(multiple.JOBS[k][1]))
        cells = data["intervals"]["cells"]
        for peer, count in zip(multiple.NAMES[1:], [18, 18, 3], strict=True):
            self.assertEqual(sum(c["simultaneous95"][1] < 1 for k, c in cells.items()
                                 if k.split("/")[0] in multiple.ADDED and f"/{peer}/" in k), count)

    def test_blood_triples_replay(self):
        sys.path.insert(0, ".")
        self.addCleanup(sys.path.pop, 0)
        from evaluation.cli import streams, triples
        older = json.loads(streams.ARCHIVE.read_bytes())
        data = json.loads(triples.ARCHIVE.read_bytes())
        counts = [older["fixture"][k]["count"] for k in streams.JOBS]
        self.check_search_replay(triples, "triples", "bloodTriples",
                                 counts + [58, 57, 52, 50, 126, 10], [835, 838, 407], [84, 84, 4])
        self.assertEqual(older["sources"]["lgrep"], data["sources"]["previous"])
        self.assertEqual(older["binaries"]["lgrep"], data["binaries"]["previous"])
        self.assertEqual(tuple(triples.JOBS), (*streams.JOBS, *triples.RESERVED))
        for field in ("inputs", "fixture", "commands"):
            for key, expected in older[field].items():
                self.assertEqual(expected, data[field][key])
        repeat = data["inputs"]["repeat"]
        self.assertEqual((repeat["size"], repeat["rows"]), (3040936, 16384))
        self.assertEqual(repeat["sha256"], "7ac6a84626e21e7728b9d611ce16a1924e8e0d5be875d20b633ed33d4195fa11")
        detail = triples.export()[0]["detail"]
        self.assertEqual([k for k, row in detail.items() if row["reserved"]], list(triples.RESERVED))
        cells = data["supplemental"]["cells"]
        for peer, count in zip(triples.NAMES[1:], [18, 18, 2], strict=True):
            self.assertEqual(sum(c["simultaneous95"][1] < 1 for k, c in cells.items()
                                 if k.split("/")[0] in triples.RESERVED and f"/{peer}/" in k), count)

    def test_blood_streams_replay(self):
        sys.path.insert(0, ".")
        self.addCleanup(sys.path.pop, 0)
        from evaluation.cli import phrases, streams
        self.check_search_replay(streams, "streams", "bloodStreams",
                                 [348, 364, 348, 379, 374, 344, 371, 337, 62, 58, 57, 628, 1312, 142, 15, 245,
                                  514, 579, 3445, 7, 7, 22], [655, 660, 582], [66, 66, 40])
        data = json.loads(streams.ARCHIVE.read_bytes())
        older = json.loads(phrases.ARCHIVE.read_bytes())
        self.assertEqual(older["sources"]["lgrep"], data["sources"]["previous"])
        self.assertEqual(tuple(streams.JOBS), (*phrases.JOBS, *streams.RESERVED))
        for key in ("log", "near", "source"):
            self.assertEqual(older["inputs"][key], data["inputs"][key])
        for key in phrases.JOBS:
            self.assertEqual(older["fixture"][key], data["fixture"][key])
            self.assertEqual(older["commands"][key], data["commands"][key])
        source = data["inputs"]["project"]
        self.assertEqual((source["size"], source["rows"]), (10260125, 245208))
        self.assertEqual(source["sha256"], "c07269835e348a1fae9438ef8f676c3ac4fe5b5e873b0a343995075dfa269955")
        detail = streams.export()[0]["detail"]
        self.assertEqual([k for k, row in detail.items() if row["reserved"]], list(streams.RESERVED))
        cells = data["intervals"]["cells"]
        for peer, count in zip(streams.NAMES[1:], [18, 18, 12], strict=True):
            self.assertEqual(sum(c["simultaneous95"][1] < 1 for k, c in cells.items()
                                 if k.split("/")[0] in streams.RESERVED and f"/{peer}/" in k), count)

    def test_blood_phrases_replay(self):
        sys.path.insert(0, ".")
        self.addCleanup(sys.path.pop, 0)
        from evaluation.cli import phrases, listing
        self.check_search_replay(phrases, "phrases", "bloodPhrases",
                                 [348, 364, 348, 379, 374, 344, 371, 337, 62, 58, 57, 628, 1312, 142, 15, 245],
                                 [418, 478, 478], [42, 48, 32])
        data = json.loads(phrases.ARCHIVE.read_bytes())
        with tempfile.TemporaryDirectory() as tmp:
            files, fixture = phrases.inputs(Path(tmp), source=False)
            self.assertEqual(files, {k: v for k, v in data["inputs"].items() if k != "source"})
            self.assertEqual(fixture, {k: v for k, v in data["fixture"].items() if phrases.JOBS[k][0] != "source"})
        first = json.loads(phrases.before.archive.read_bytes())
        self.assertEqual(phrases.before.checked(first), first["medians"])
        self.assertEqual(listing.intervals(first, tuple(phrases.JOBS), phrases.NAMES), first["intervals"])
        for key in ("commands", "inputs", "fixture", "seed", "flags", "cpus", "nice"):
            self.assertEqual(first[key], data[key])
        for tool in ("measure", "bgrep", "rg"):
            self.assertEqual(first["binaries"][tool], data["binaries"][tool])
        self.assertEqual(first["sources"]["previous"], data["sources"]["previous"])
        self.assertNotEqual(first["compiler_image"], data["compiler_image"])
        for study, wins in ((first, 36), (data, 42)):
            cells = study["intervals"]["cells"]
            self.assertEqual(sum(c["simultaneous95"][1] < 1 for k, c in cells.items() if "/Blood/" in k), wins)
        for key, (source, _) in phrases.JOBS.items():
            if source == "source":
                for metric in ("wall_ms", "cpu_ms"):
                    self.assertGreater(first["intervals"]["cells"][f"{key}/Blood/{metric}"]["simultaneous95"][0], 1)
        losses = {k for k, c in cells.items() if "/Blood/" in k and c["simultaneous95"][0] > 1}
        self.assertEqual(losses, {"config/Blood/cpu_ms", "config/Blood/wall_ms", "prefix/Blood/cpu_ms"})

    def test_blood_folding_replay(self):
        sys.path.insert(0, ".")
        self.addCleanup(sys.path.pop, 0)
        from evaluation.cli import folding, listing
        self.check_search_replay(folding, "folding", "bloodFolding",
                                 [249, 253, 242, 216, 281, 237, 235, 258, 516, 11287, 250, 232, 238, 242, 248],
                                 [447, 448], [45, 45])
        data = json.loads(folding.ARCHIVE.read_bytes())
        with tempfile.TemporaryDirectory() as tmp:
            files, fixture = folding.inputs(Path(tmp))
            self.assertEqual((files, fixture), (data["inputs"], data["fixture"]))
        first = json.loads(folding.before.archive.read_bytes())
        self.assertEqual(folding.before.checked(first), first["medians"])
        self.assertEqual(listing.intervals(first, tuple(folding.JOBS), folding.NAMES), first["intervals"])
        for key in ("commands", "inputs", "fixture", "seed", "compiler_image", "flags", "cpus", "nice"):
            self.assertEqual(first[key], data[key])
        for tool in ("measure", "bgrep", "rg"):
            self.assertEqual(first["binaries"][tool], data["binaries"][tool])
        self.assertNotEqual(first["binaries"]["lgrep"], data["binaries"]["lgrep"])
        cells = first["intervals"]["cells"]
        self.assertGreater(cells["element/Blood/cpu_ms"]["simultaneous95"][0], 1)
        self.assertEqual(sum(c["simultaneous95"][1] < 1 for k, c in cells.items() if "/Blood/" in k), 39)

    def test_blood_guards_replay(self):
        sys.path.insert(0, ".")
        self.addCleanup(sys.path.pop, 0)
        from evaluation.cli import guards, paired
        self.check_search_replay(guards, "guards", "bloodGuards",
                                 [1162, 70, 111, 4754, 347, 373, 188, 127, 4755, 180, 6463, 3835, 41, 901, 37],
                                 [450, 450], [45, 45])
        with tempfile.TemporaryDirectory() as root:
            (Path(root)/"t").write_bytes(b"f::f()\nx::x\n name: name,\na..b 42..42")
            _, expected = guards.study.inputs(Path(root), ["t"])
            paired.verify(b"t:f::f()\n", "call", expected["call"])
            paired.verify(b"t:f::f()\nt:x::x\n", "scope", expected["scope"])
            paired.verify(b"t: name: name,\n", "struct", expected["struct"])
            paired.verify(b"t:a..b 42..42\n", "range", expected["range"])

    def test_blood_lookaround_replay(self):
        sys.path.insert(0, ".")
        self.addCleanup(sys.path.pop, 0)
        from evaluation.cli import lookaround, paired
        self.check_search_replay(lookaround, "lookaround", "bloodLookaround",
                               [91827, 30407, 61481, 70097, 11184, 5631, 273, 267632, 41936, 2354, 36990, 49829],
                               [350, 360], [36, 36])
        with tempfile.TemporaryDirectory() as root:
            (Path(root)/"t").write_bytes(b"pub fn a()\nfn b(&self)\n// TODO\nunsafe fn first()")
            _, expected = lookaround.study.inputs(Path(root), ["t"])
            paired.verify(b"t:pub fn a()\n", "public", expected["public"])
            paired.verify(b"t:fn b(&self)\n", "methods", expected["methods"])
            paired.verify(b"t:fn b(&self)\nt:unsafe fn first()\n", "nonpub", expected["nonpub"])

    def test_blood_backrefs_replay(self):
        sys.path.insert(0, ".")
        self.addCleanup(sys.path.pop, 0)
        from evaluation.cli import backrefs, paired
        self.check_search_replay(backrefs, "backrefs", "bloodBackrefs",
                               [242, 9084, 347, 7542, 10175, 65, 5092, 123], [240, 240], [24, 24])
        with tempfile.TemporaryDirectory() as root:
            (Path(root)/"t").write_bytes(b"xyzabc == abcdef\nxabc abc!\nx x\nx\tx1\n\x80x:x\nq == q")
            _, expected = backrefs.study.inputs(Path(root), ["t"])
            paired.verify(b"t:xyzabc == abcdef\nt:q == q\n", "equality", expected["equality"])
            paired.verify(b"t:xabc abc!\nt:x x\n", "doubled", expected["doubled"])
            paired.verify(b"t:x x\n", "words", expected["words"])

    def test_blood_regex_replay(self):
        sys.path.insert(0, ".")
        self.addCleanup(sys.path.pop, 0)
        from evaluation.cli import listing, paired, regex
        study = json.loads(regex.ARCHIVE.read_bytes())
        scores = regex.checked(study)
        self.assertEqual(scores, study["medians"])
        self.assertEqual(len(scores), 8)
        self.assertEqual(sum(len(p) for b in study["samples"] for p in b.values()), 768)
        tree = study["inputs"]["tree"]
        self.assertEqual((tree["files"], tree["size"], tree["rows"]), (3725, 73000241, 2118903))
        self.assertEqual(study["fixture"]["fn"]["count"], 49855)
        intervals = listing.intervals(study, tuple(regex.JOBS), regex.NAMES)
        self.assertEqual(intervals, study["intervals"])
        self.assertEqual(intervals["family_size"], 48)
        self.assertTrue(all(c["simultaneous95"][1] < 1 for c in intervals["cells"].values()))
        self.assertIn("cpu_throttle_counter_increased", study["observation"]["risks"])
        public = json.loads(Path("docs/data.js").read_text().split(" = ", 1)[1].rstrip(";\n"))
        summary, sheet = regex.export()
        self.assertEqual(summary, public["bloodRegex"])
        self.assertEqual(sheet, Path("docs/blood-regex.csv").read_text())
        self.assertEqual(len(list(csv.DictReader(sheet.splitlines()))), 48)
        self.assertEqual(sum(d["sooner"] for d in summary["detail"].values()), 235)
        samples = study["samples"]
        self.assertEqual(sum(row["SlopLang"][0] < row["ripgrep"][0]
                             for b in samples[study["warmup"]:] for row in b.values()), 239)
        page = Page()
        page.feed(Path("docs/index.html").read_text())
        options = [v for v in page.options["sprint-task"] if v.startswith("regex-")]
        self.assertEqual(options, ["regex-" + k for k in scores])
        reordered = [dict(reversed(list(samples[0].items()))), *samples[1:]]
        for bad in ({"acceptance": "PASS"}, {"samples": samples[1:]}, {"samples": reordered},
                    {"cpus": [22, 22]}, {"flags": []}, {"revision": "other"},
                    *({key: {}} for key in regex.PINS)):
            with self.assertRaises(ValueError):
                regex.checked({**study, **bad})
        with tempfile.TemporaryDirectory() as root:
            (Path(root)/"a").write_bytes(b"fn a(\r\nFn B(\nfn bb(")
            (Path(root)/"b").write_bytes(b"fn \xff(\nfn c(\n")
            _, expected = regex.inputs(Path(root), ["a", "b"])
            paired.verify(b"a:fn a(\r\na:fn bb(\nb:fn c(\n", "fn", expected["fn"])
            for wrong in (b"a:fn a(\na:fn bb(\nb:fn c(\n", b"b:fn c(\na:fn a(\r\na:fn bb(\n"):
                with self.assertRaises(ValueError):
                    paired.verify(wrong, "fn", expected["fn"])

    def test_blood_scale_replay(self):
        sys.path.insert(0, ".")
        self.addCleanup(sys.path.pop, 0)
        from evaluation.cli import group_memory, listing, paired, scale
        study = json.loads(scale.ARCHIVE.read_bytes())
        scores = scale.checked(study)
        self.assertEqual(scores, study["medians"])
        self.assertEqual(len(scores), 4)
        for phase in ("samples", "memory"):
            self.assertEqual(sum(len(row) for b in study[phase] for row in b.values()), 256)
        tree = study["inputs"]["big"]
        self.assertEqual(tree["rows"], tree["directories"] + tree["symlinks"] + tree["files"])
        self.assertEqual((tree["rows"], tree["linked"], tree["identities"]), (395601, 298000, 3725))
        self.assertEqual(study["sources"]["sampler"], paired.digest(scale.SAMPLER))
        for key, (_, mode, workers) in scale.JOBS.items():
            amount = tree["size"] if mode == "bytes" else (tree["allocated"] + 1023) // 1024
            paired.verify(b"%d\ttree\n" % amount, key, study["fixture"][key])
            pair = study["commands"][key]
            self.assertEqual(pair["SlopLang"][1:], pair["Blood"][1:])
            self.assertEqual(pair["Blood"][1:4], ["-s", "-j", str(workers)])
        self.assertEqual(listing.intervals(study, tuple(scale.JOBS), scale.NAMES), study["intervals"])
        self.assertEqual(scale.memory_intervals(study), study["group_intervals"])
        public = json.loads(Path("docs/data.js").read_text().split(" = ", 1)[1].rstrip(";\n"))
        report, sheet = scale.export()
        self.assertEqual(report, public["bloodScale"])
        self.assertEqual(sheet, Path("docs/blood-scale.csv").read_text())
        self.assertEqual(len(list(csv.DictReader(sheet.splitlines()))), 20)
        samples = study["memory"]
        reordered = [dict(reversed(list(samples[0].items()))), *samples[1:]]
        for bad in ({"memory": samples[1:]}, {"memory": reordered}, {"group_medians": {}},
                    {"acceptance": "PASS"}, {"flags": []}, {"samples": study["samples"][1:]},
                    *({key: {}} for key in scale.PINS)):
            with self.assertRaises(ValueError):
                scale.checked({**study, **bad})
        target = Path("utilities/ldu.pig").stat()
        launcher = scale.SAMPLER.stat()
        self.assertFalse(group_memory.ready(launcher, target, launcher))
        self.assertTrue(group_memory.ready(target, target, launcher))
        with self.assertRaises(ValueError):
            group_memory.ready(scale.ARCHIVE.stat(), target, launcher)
        prior = study["previous_limit"]
        original = json.loads(scale.space.ARCHIVE.read_bytes())
        self.assertEqual(prior["revision"], original["revision"])
        self.assertEqual(prior["binary"], original["binaries"]["ldu"])
        self.assertEqual(set(prior["controls"]), {"disk1", "bytes1"})
        for k, result in prior["controls"].items():
            self.assertEqual(result, dict(command=study["commands"][k]["SlopLang"], status=2,
                                          stdout="", stderr="ldu: traversal failed\n"))
        trials, incomplete = study["incomplete_attempts"]
        self.assertEqual(len(trials["samples"]), 32)
        self.assertEqual(len(incomplete["memory"]), 24)
        for attempt in (trials, incomplete):
            self.assertIn("command_failed_or_incomplete", attempt["observation"]["risks"])
        first = samples[0]["disk2"]["SlopLang"]
        for change in ({"counts": {"1": 100}}, {"counts": {"3": 9}}, {"counts": {"4": 20}},
                       {"missed": -1}, {"starting": 101}, {"pss": 0}, {"pss": first["rss"]+1}):
            with self.assertRaises(ValueError):
                scale.check_memory({**first, **change}, 3)
        subprocess.run(["node", "tests/disk_comparison.cjs"], check=True, timeout=20)

    def test_blood_subtree_replay(self):
        sys.path.insert(0, ".")
        self.addCleanup(sys.path.pop, 0)
        from evaluation.cli import subtrees
        self.check_directory_reports(subtrees, "subtrees", "bloodSubtrees", 1)

    def test_blood_branches_replay(self):
        sys.path.insert(0, ".")
        self.addCleanup(sys.path.pop, 0)
        from evaluation.cli import branches, paired, scale, subtrees
        self.check_directory_reports(branches, "branches", "bloodBranches", 2)
        study = json.loads(branches.ARCHIVE.read_bytes())
        prior = json.loads(subtrees.ARCHIVE.read_bytes())
        for key in ("fixture", "inputs"):
            self.assertEqual(study[key], prior[key])
        self.assertEqual(study["binaries"]["bdu"], prior["binaries"]["bdu"])
        self.assertEqual(study["sources"]["sampler"], paired.digest(branches.study.sampler))
        workers = branches.study.memory_workers
        self.assertEqual(workers, {k: 2 for k in branches.JOBS if k.startswith("big-")})
        self.assertEqual(sum(len(p) for b in study["memory"] for p in b.values()), 256)
        self.assertEqual(scale.memory_stats(study, workers), study["group_medians"])
        self.assertEqual(scale.memory_intervals(study, workers), study["group_intervals"])
        with self.assertRaises(ValueError):
            branches.checked({**study, "memory": study["memory"][1:]})

    def test_blood_settled_replay(self):
        sys.path.insert(0, ".")
        self.addCleanup(sys.path.pop, 0)
        from evaluation.cli import listing, paired, ranked, scale, settled
        study = json.loads(settled.ARCHIVE.read_bytes())
        prior = json.loads(ranked.ARCHIVE.read_bytes())
        for key in ("inputs", "fixture", "compiler_image", "flags"):
            self.assertEqual(study[key], prior[key])
        for group in ("sources", "binaries"):
            self.assertEqual(study[group]["previous"], prior[group]["ldu"])
        self.assertEqual(study["binaries"]["bdu"], prior["binaries"]["bdu"])
        self.assertEqual(study["sources"]["sampler"], paired.digest(settled.study.sampler))
        self.assertEqual(settled.checked(study), study["medians"])
        self.assertEqual(tuple(study["medians"]), tuple(ranked.JOBS))
        self.assertEqual(sum(len(p) for b in study["samples"] for p in b.values()), 2232)
        self.assertEqual(sum(len(p) for b in study["memory"] for p in b.values()), 256)
        self.assertEqual(listing.intervals(study, tuple(ranked.JOBS), settled.NAMES), study["intervals"])
        self.assertEqual(study["intervals"]["family_size"], 72)
        workers = ranked.study.memory_workers
        self.assertEqual(scale.memory_stats(study, workers), study["group_medians"])
        self.assertEqual(scale.memory_intervals(study, workers), study["group_intervals"])
        self.assertEqual(study["group_intervals"]["family_size"], 8)
        # Reference-host transfers from the separate pre-timing probes.
        # Enumeration order on other filesystems can affect these counts.
        self.assertEqual({k: (v["SlopLang"], v["Previous"]) for k, v in study["transfers"].items()}, {
            "source-auto": (7098, 77018), "source-disk": (20938, 83962), "source-deep": (115672, 115672),
            "mixed-bytes": (13379, 13379), "mixed-links": (12924, 12924),
            "big-bytes": (933668, 7042314), "big-disk": (933662, 7042308), "big-level": (932836, 7039994),
        })
        summary, sheet = settled.export()
        public = json.loads(Path("docs/data.js").read_text().split(" = ", 1)[1].rstrip(";\n"))
        self.assertEqual(dict(summary, transfers=study["transfers"]), public["bloodSettled"])
        self.assertEqual(sheet, Path("docs/blood-settled.csv").read_text())
        table = list(csv.DictReader(sheet.splitlines()))
        self.assertEqual(len(table), 80)
        for row in table:
            group = row["metric"].startswith("sampled_group_")
            self.assertEqual(row["rounds"], "30" if group else "60")
            self.assertIn(row["baseline"], ("Blood",) if group else ("Blood", "Previous"))
        for key, (_, width, *_) in ranked.JOBS.items():
            self.assertEqual(key in study["transfers"], width == 2)
            pair = study["commands"][key]
            for label in ("SlopLang", "Blood"):
                self.assertEqual(pair[label], prior["commands"][key][label])
            self.assertEqual(pair["Previous"][1:], pair["SlopLang"][1:])
            detail = summary["detail"][key]
            self.assertEqual(detail["sooner"], sum(b[key]["SlopLang"][0] < b[key]["Blood"][0]
                                                  for b in study["samples"][study["warmup"]:]))
        page = Page()
        page.feed(Path("docs/index.html").read_text())
        self.assertEqual([v for v in page.options["sprint-task"] if v.startswith("settled-")],
                         ["settled-" + k for k in ranked.JOBS])
        for bad in ({"memory": study["memory"][1:]}, {"samples": study["samples"][1:]},
                    {"rounds": 30}, {"transfers": {}}, {"acceptance": "PASS"}, {"flags": []},
                    *({"transfers": {**study["transfers"], "source-disk": {"Previous": 1, "SlopLang": v}}}
                      for v in (0, True, 100663297)), *({key: {}} for key in settled.PINS)):
            with self.assertRaises(ValueError):
                settled.checked({**study, **bad})

    def test_blood_ranked_replay(self):
        sys.path.insert(0, ".")
        self.addCleanup(sys.path.pop, 0)
        from evaluation.cli import branches, listing, paired, ranked, scale
        study = json.loads(ranked.ARCHIVE.read_bytes())
        prior = json.loads(branches.ARCHIVE.read_bytes())
        self.assertEqual(study["inputs"], prior["inputs"])
        self.assertEqual(study["binaries"]["bdu"], prior["binaries"]["bdu"])
        self.assertEqual(study["sources"]["sampler"], paired.digest(ranked.study.sampler))
        self.assertEqual(ranked.checked(study), study["medians"])
        self.assertEqual(list(study["medians"]), list(ranked.JOBS))
        self.assertEqual(sum(len(p) for b in study["samples"] for p in b.values()), 768)
        self.assertEqual(sum(len(p) for b in study["memory"] for p in b.values()), 256)
        workers = ranked.study.memory_workers
        self.assertEqual(workers, {"big-bytes": 2, "big-disk": 2, "big-level": 2, "big-one": 0})
        self.assertEqual(scale.memory_stats(study, workers), study["group_medians"])
        self.assertEqual(scale.memory_intervals(study, workers), study["group_intervals"])
        self.assertEqual(listing.intervals(study, tuple(ranked.JOBS), ranked.NAMES), study["intervals"])
        self.assertEqual(study["intervals"]["family_size"], 36)
        self.assertEqual(study["group_intervals"]["family_size"], 8)
        public = json.loads(Path("docs/data.js").read_text().split(" = ", 1)[1].rstrip(";\n"))
        summary, sheet = ranked.export()
        self.assertEqual(summary, public["bloodRanked"])
        self.assertEqual(sheet, Path("docs/blood-ranked.csv").read_text())
        self.assertEqual(len(list(csv.DictReader(sheet.splitlines()))), 44)
        for key, (_, width, _, limit, *_) in ranked.JOBS.items():
            detail = summary["detail"][key]
            self.assertEqual((detail["cpus"], detail["count"]), (width, limit))
            self.assertEqual("pss" in detail, key in workers)
            self.assertEqual(detail["sooner"], sum(b[key]["SlopLang"][0] < b[key]["Blood"][0]
                                                  for b in study["samples"][study["warmup"]:]))
        page = Page()
        page.feed(Path("docs/index.html").read_text())
        options = [v for v in page.options["sprint-task"] if v.startswith("ranked-")]
        self.assertEqual(options, ["ranked-" + k for k in ranked.JOBS])
        for bad in ({"memory": study["memory"][1:]}, {"group_medians": {}}, {"samples": study["samples"][1:]},
                    {"acceptance": "PASS"}, {"flags": []}, *({key: {}} for key in ranked.PINS)):
            with self.assertRaises(ValueError):
                ranked.checked({**study, **bad})

    def check_directory_reports(self, reports, group, public_key, width):
        from evaluation.cli import listing
        study = json.loads(reports.ARCHIVE.read_bytes())
        scores = reports.checked(study)
        self.assertEqual(scores, study["medians"])
        self.assertEqual(list(scores), list(reports.JOBS))
        samples = study["samples"]
        self.assertEqual(sum(len(pair) for block in samples for pair in block.values()), 640)
        self.assertEqual(study["inputs"]["big"]["linked"], 298000)
        self.assertEqual(study["inputs"]["mixed"]["aliases"], 2116)
        self.assertEqual([study["fixture"][key]["count"] for key in scores],
                         [26, 557, 969, 70, 70, 70, 2161, 81, 2161, 77601])
        self.assertNotEqual(study["fixture"]["mixed-bytes"], study["fixture"]["mixed-links"])
        for key, (name, mode, depth) in reports.JOBS.items():
            self.assertTrue(study["fixture"][key]["unordered"])
            pair = study["commands"][key]
            self.assertEqual(pair["source"], name)
            self.assertEqual(pair["SlopLang"][1:], pair["Blood"][1:])
            self.assertEqual(pair["Blood"][1:3], ["-j", str(width)])
            self.assertEqual(pair["Blood"][-3:], ["-d", str(depth), "tree"])
            self.assertEqual("-l" in pair["Blood"], mode == "links")
            self.assertIn("-k" if mode == "disk" else "-b", pair["Blood"])
        intervals = listing.intervals(study, tuple(reports.JOBS), reports.NAMES)
        self.assertEqual(intervals, study["intervals"])
        self.assertEqual(intervals["family_size"], 30)
        self.assertEqual(intervals["draws"], 10000)
        public = json.loads(Path("docs/data.js").read_text().split(" = ", 1)[1].rstrip(";\n"))
        summary, sheet = reports.export()
        self.assertEqual(summary, public[public_key])
        self.assertEqual(sheet, Path(f"docs/blood-{group}.csv").read_text())
        self.assertEqual(len(list(csv.DictReader(sheet.splitlines()))), 38 if width == 2 else 30)
        for key, row in summary["detail"].items():
            self.assertEqual(row["count"], study["fixture"][key]["count"])
            self.assertEqual(row["sooner"], sum(b[key]["SlopLang"][0] < b[key]["Blood"][0]
                                                for b in samples[study["warmup"]:]))
        page = Page()
        page.feed(Path("docs/index.html").read_text())
        options = [v for v in page.options["sprint-task"] if v.startswith(group + "-")]
        self.assertEqual(options, [group + "-" + k for k in scores])
        for bad in ({"acceptance": "PASS"}, {"samples": samples[1:]}, {"flags": []},
                    *({key: {}} for key in reports.PINS)):
            with self.assertRaises(ValueError):
                reports.checked({**study, **bad})

    def test_blood_space_replay(self):
        sys.path.insert(0, ".")
        self.addCleanup(sys.path.pop, 0)
        from evaluation.cli import listing, space
        study = json.loads(space.ARCHIVE.read_bytes())
        scores = space.checked(study)
        self.assertEqual(scores, study["medians"])
        self.assertEqual(len(scores), 12)
        self.assertEqual(sum(len(p) for b in study["samples"] for p in b.values()), 768)
        self.assertEqual(study["inputs"]["source"]["rows"], 4694)
        self.assertEqual(study["inputs"]["mixed"]["aliases"], 2112)
        self.assertEqual(study["inputs"]["mixed"]["symlinks"], 128)
        for key, (name, mode, workers) in space.JOBS.items():
            info = study["inputs"][name]
            amount = info["size"] if mode == "bytes" else (info["allocated"] + 1023) // 1024
            result = sha256(b"%d\ttree\n" % amount).hexdigest()
            self.assertEqual(study["fixture"][key], dict(count=1, sha256=result))
            pair = study["commands"][key]
            self.assertEqual(pair["SlopLang"][1:], pair["Blood"][1:])
            self.assertEqual(pair["SlopLang"][1:4], ["-s", "-j", str(workers)])
        intervals = listing.intervals(study, tuple(space.JOBS), space.NAMES)
        self.assertEqual(intervals, study["intervals"])
        self.assertEqual(intervals["family_size"], 36)
        self.assertTrue(all(c["simultaneous95"][1] < 1 for c in intervals["cells"].values()))
        self.assertIn("cpu_pressure_over_5pct", study["observation"]["risks"])
        public = json.loads(Path("docs/data.js").read_text().split(" = ", 1)[1].rstrip(";\n"))
        summary, sheet = space.export()
        self.assertEqual(summary, public["bloodSpace"])
        self.assertEqual(sheet, Path("docs/blood-space.csv").read_text())
        self.assertEqual(len(list(csv.DictReader(sheet.splitlines()))), 36)
        detail = summary["detail"]
        self.assertEqual(sum(d["sooner"] for d in detail.values()), 353)
        self.assertEqual({k: d["sooner"] for k, d in detail.items() if d["sooner"] < 30},
                         {"source-disk-1": 29, "source-bytes-2": 29, "mixed-disk-1": 29,
                          "mixed-disk-2": 27, "mixed-local-2": 29})
        page = Page()
        page.feed(Path("docs/index.html").read_text())
        options = [v for v in page.options["sprint-task"] if v.startswith("space-")]
        self.assertEqual(options, ["space-" + k for k in scores])
        samples = study["samples"]
        reordered = [dict(reversed(list(samples[0].items()))), *samples[1:]]
        for bad in ({"acceptance": "PASS"}, {"samples": samples[1:]}, {"samples": reordered},
                    {"cpus": [22, 22]}, {"flags": []}, {"compiler": "unknown"}, {"revision": "other"},
                    *({key: {}} for key in space.PINS)):
            with self.assertRaises(ValueError):
                space.checked({**study, **bad})

    def test_blood_awk_replay(self):
        sys.path.insert(0, ".")
        self.addCleanup(sys.path.pop, 0)
        from evaluation.cli import awk, fields, listing, paired
        study = json.loads(awk.ARCHIVE.read_bytes())
        scores = awk.checked(study)
        self.assertEqual(scores, study["medians"])
        self.assertEqual(len(scores), 18)
        self.assertEqual(sum(len(p) for b in study["samples"] for p in b.values()), 1152)
        self.assertEqual(sum(awk.JOBS[k] == fields.JOBS.get(k) for k in scores), 7)
        self.assertEqual(sum(x["SlopLang"][0] == "/lfields" for x in study["commands"].values()), 16)
        self.assertEqual(study["fixture"]["mandel"]["count"], 300)
        self.assertEqual(study["fixture"]["loop"]["sha256"], sha256(b"99999990000000\n").hexdigest())
        self.assertEqual(study["inputs"]["empty"]["size"], 0)
        for k in ("table", "text", "sheet", "csv"):
            self.assertEqual(study["inputs"][k]["size"], 57 * 1024**2)
        intervals = listing.intervals(study, tuple(awk.JOBS), awk.NAMES)
        self.assertEqual(intervals, study["intervals"])
        self.assertEqual(intervals["family_size"], 54)
        self.assertTrue(all(c["simultaneous95"][1] < 1 for c in intervals["cells"].values()))
        self.assertIn("memory_pressure_over_5pct", study["observation"]["risks"])
        public = json.loads(Path("docs/data.js").read_text().split(" = ", 1)[1].rstrip(";\n"))
        summary, sheet = awk.export()
        self.assertEqual(summary, public["bloodAwk"])
        self.assertEqual(sheet, Path("docs/blood-awk.csv").read_text())
        self.assertEqual(len(list(csv.DictReader(sheet.splitlines()))), 54)
        detail = summary["detail"]
        self.assertEqual(sum(d["sooner"] for d in detail.values()), 533)
        self.assertEqual({k: d["sooner"] for k, d in detail.items() if d["sooner"] < 30},
                         dict(replace=26, project=29, loop=29, filter=29))
        page = Page()
        page.feed(Path("docs/index.html").read_text())
        options = [v for v in page.options["sprint-task"] if v.startswith("awk-")]
        self.assertEqual(options, ["awk-" + k for k in scores])
        samples = study["samples"]
        reordered = [dict(reversed(list(samples[0].items()))), *samples[1:]]
        for bad in ({"acceptance": "PASS"}, {"samples": samples[1:]}, {"samples": reordered},
                    {"cpus": [22, 22]}, {"flags": []}, {"compiler": "unknown"}, {"revision": "other"},
                    *({key: {}} for key in awk.PINS)):
            with self.assertRaises(ValueError):
                awk.checked({**study, **bad})
        expected = dict(count=2, sha256=sha256(b"a\t2\nb\t3\n").hexdigest(), unordered=True)
        paired.verify(b"b\t3\na\t2\n", "groupby", expected)
        for wrong in (b"a\t3\nb\t2\n", b"a\t2\na\t2\n", b"a\t2\nb\t3"):
            with self.assertRaises(ValueError):
                paired.verify(wrong, "groupby", expected)

    def test_blood_update_replay(self):
        sys.path.insert(0, ".")
        self.addCleanup(sys.path.pop, 0)
        from evaluation.cli import updates
        study, table = self.check_json_replay(updates, "updates", [270, 270], [27, 27])
        self.assertEqual(study["inputs"]["sparse"]["rows"], 8193)
        for key, (source, op, path, value) in updates.JOBS.items():
            pair = study["commands"][key]
            expected = ["/ljson", op, path]
            if op != "del":
                expected.append(json.dumps(value, separators=(",", ":")))
            self.assertEqual(pair["SlopLang"], expected)
            self.assertEqual(pair["Blood"][1:-1], ["-c"])
            self.assertEqual(study["fixture"][key]["count"], study["inputs"][source]["rows"])
        for row in table:
            self.assertEqual(int(row["records"]), study["fixture"][row["workload"]]["count"])

    def test_update_oracle(self):
        sys.path.insert(0, ".")
        self.addCleanup(sys.path.pop, 0)
        from evaluation.cli.updates import reference
        for old in (0, False, "", None, [], {}):
            want = 2 if old is False or old is None else old
            self.assertEqual(reference({"x": old}, "default", "x", 2), {"x": want})
        self.assertEqual(reference({"a": None}, "del", "a.k", None), {"a": None})
        self.assertEqual(reference({}, "add", "a.k", [1]), {"a": {"k": [1]}})
        self.assertEqual(reference({"k": [1]}, "add", "k", [2]), {"k": [1, 2]})
        self.assertEqual(reference({"k": "a"}, "add", "k", "!"), {"k": "a!"})
        self.assertEqual(reference({"k": 11}, "sub", "k", 8), {"k": 3})
        self.assertEqual(reference({"k": -3}, "mul", "k", -2), {"k": 6})
        self.assertEqual(reference({"k": 3}, "set", "k", None), {"k": None})
        self.assertEqual(reference({"k": 3, "l": 2}, "del", "k", None), {"l": 2})

    def test_blood_compound_replay(self):
        sys.path.insert(0, ".")
        self.addCleanup(sys.path.pop, 0)
        from evaluation.cli import compound
        study, table = self.check_json_replay(compound, "compound", [270, 270], [27, 27])
        self.assertEqual(study["inputs"]["mixed"]["rows"], 8193)
        self.assertEqual([study["fixture"][k]["elements"] for k in compound.JOBS],
                         [35, 35, 24665, 65536, 59203, 489, 8193, 489, 489])
        for peer, selected in (("Blood", "array"), ("jq", "stream")):
            totals = {}
            for spelling, block in study["pilot"].items():
                self.assertEqual(list(block), list(compound.JOBS))
                totals[spelling] = sum(row[peer][0] for row in block.values())
            self.assertEqual(set(totals), {"array", "stream"})
            self.assertEqual(min(totals, key=totals.get), selected)
        for key, (_, op, paths) in compound.JOBS.items():
            pair = study["commands"][key]
            self.assertEqual(pair["SlopLang"], ["/ljson", op, *paths])
            self.assertEqual(pair["Blood"][:3], ["/bjq", "-c", "-s"])
            self.assertEqual(pair["jq"][:3], ["/jq", "-c", "-s"])
            args = ",".join("."+p for p in paths)
            fn = {"group":"group_by", "histogram":"group_by", "unique":"unique_by", "order":"sort_by"}[op]
            self.assertEqual(pair["Blood"][-1].split(" | ")[0], f"{fn}([{args}])")
            self.assertEqual(pair["jq"][-1].split(" | ")[0], f"{fn}({args})")
        for row in table:
            key = row["workload"]
            self.assertEqual(int(row["output_elements"]), study["fixture"][key]["elements"])
            self.assertEqual(row["jq_query"], study["commands"][key]["jq"][-1])
            self.assertEqual(row["sloplang_args"].split(), study["commands"][key]["SlopLang"][1:])

    def test_compound_oracle(self):
        sys.path.insert(0, ".")
        self.addCleanup(sys.path.pop, 0)
        from evaluation.cli import groups
        rows = [{"a":1, "b":{"v":False}}, {"a":0}, {"a":1, "b":{"v":0}},
                {"a":1}, {"a":1, "b":{"v":False}, "n":5}, {"b":{"v":2}}]
        fields = ("a", "b.v")
        self.assertEqual(groups.reference(rows, "group", fields),
                         [[rows[5]], [rows[1]], [rows[3]], [rows[0],rows[4]], [rows[2]]])
        self.assertEqual(groups.reference(rows, "unique", fields), [rows[i] for i in [5,1,3,0,2]])
        self.assertEqual(groups.reference(rows, "order", fields[::-1]), [rows[i] for i in [1,3,0,4,2,5]])
        hist = groups.reference(rows, "histogram", fields)
        self.assertEqual(json.dumps(hist[3]), '{"key": [1, false], "count": 2}')
        self.assertEqual(json.dumps(hist[4]), '{"key": [1, 0], "count": 1}')
        with self.assertRaises(ValueError):
            groups.reference([{"a":1, "b":{"v":[]}}], "group", fields)

    def test_blood_group_replay(self):
        sys.path.insert(0, ".")
        self.addCleanup(sys.path.pop, 0)
        from evaluation.cli import groups
        study, table = self.check_json_replay(groups, "groups", [270, 270], [27, 27])
        self.assertEqual(study["inputs"]["mixed"]["rows"], 8193)
        self.assertEqual([study["fixture"][k]["elements"] for k in groups.JOBS],
                         [7, 5, 56781, 65536, 73, 17, 8193, 17, 17])
        for key, (source, op, path) in groups.JOBS.items():
            pair = study["commands"][key]
            self.assertEqual(pair["SlopLang"], ["/ljson", op, path])
            self.assertEqual(pair["Blood"][1:3], ["-c", "-s"])
        for row in table:
            key = row["workload"]
            self.assertEqual(int(row["output_elements"]), study["fixture"][key]["elements"])

    def check_json_replay(self, runner, name, elapsed, lower_bounds):
        from evaluation.cli import listing, queries
        study = json.loads(runner.ARCHIVE.read_bytes())
        scores = runner.checked(study)
        self.assertEqual(scores, study["medians"])
        self.assertEqual(list(scores), list(runner.JOBS))
        samples = study["samples"]
        self.assertEqual(sum(len(row) for block in samples for row in block.values()), 864)
        self.assertEqual(study["commands"], runner.commands())
        earlier = json.loads(queries.ARCHIVE.read_bytes())
        for source in ("access", "sensor"):
            self.assertEqual(study["inputs"][source], earlier["inputs"][source])
        for key, (source, *_) in runner.JOBS.items():
            pair = study["commands"][key]
            self.assertEqual(pair["stdin"], source)
            if name == "compound":
                self.assertEqual(pair["Blood"][1:-1], pair["jq"][1:-1])
            else:
                self.assertEqual(pair["Blood"][1:], pair["jq"][1:])
        intervals = listing.intervals(study, tuple(runner.JOBS), runner.NAMES)
        self.assertEqual(intervals, study["intervals"])
        self.assertEqual(intervals["family_size"], 54)
        for peer, wins, lower in zip(runner.NAMES[1:], elapsed, lower_bounds, strict=True):
            self.assertEqual(sum(row["SlopLang"][0] < row[peer][0]
                                 for block in samples[study["warmup"]:] for row in block.values()), wins)
            self.assertEqual(sum(c["simultaneous95"][1] < 1 for k, c in intervals["cells"].items()
                                 if f"/{peer}/" in k), lower)
        public = json.loads(Path("docs/data.js").read_text().split(" = ", 1)[1].rstrip(";\n"))
        summary, sheet = runner.export()
        self.assertEqual(summary, public["blood" + name.title()])
        self.assertEqual(sheet, Path(f"docs/blood-{name}.csv").read_text())
        table = list(csv.DictReader(sheet.splitlines()))
        self.assertEqual(len(table), 54)
        for row in table:
            key = row["workload"]
            self.assertEqual(row["query"], study["commands"][key]["Blood"][-1])
        page = Page()
        page.feed(Path("docs/index.html").read_text())
        self.assertEqual([k for k in page.options["sprint-task"] if k.startswith(name + "-")],
                         [name + "-" + k for k in scores])
        for bad in ({"acceptance": "PASS"}, {"samples": samples[1:]}, {"cpus": [22, 22]},
                    {"revision": "other"}, *({key: {}} for key in runner.PINS)):
            with self.assertRaises(ValueError):
                runner.checked({**study, **bad})
        return study, table

    def test_group_oracle(self):
        sys.path.insert(0, ".")
        self.addCleanup(sys.path.pop, 0)
        from evaluation.cli import groups
        rows = [{"k": 1}, {"k": True}, {}, {"k": False}, {"k": None}, {"k": 1, "other": 1}, {"k": 0}]
        self.assertEqual(groups.reference(rows, "group", "k"), [
            [{}, {"k": None}], [{"k": False}], [{"k": True}], [{"k": 0}], [{"k": 1}, {"k": 1, "other": 1}]])
        self.assertEqual(groups.reference(rows, "unique", "k"), [rows[i] for i in [2, 3, 1, 6, 0]])
        self.assertEqual(groups.reference(rows, "order", "k"), [rows[i] for i in [2, 4, 3, 1, 6, 0, 5]])
        self.assertEqual([x["count"] for x in groups.reference(rows, "histogram", "k")], [2, 1, 1, 1, 2])
        with self.assertRaises(ValueError):
            groups.reference([{"k": [5]}], "order", "k")

    def test_blood_object_replay(self):
        sys.path.insert(0, ".")
        self.addCleanup(sys.path.pop, 0)
        from evaluation.cli import objects, listing
        study = json.loads(objects.ARCHIVE.read_bytes())
        scores = objects.checked(study)
        self.assertEqual(scores, study["medians"])
        self.assertEqual(len(scores), 7)
        self.assertEqual(sum(len(p) for b in study["samples"] for p in b.values()), 672)
        self.assertEqual(study["previous"]["revision"], objects.PREVIOUS)
        self.assertEqual(study["inputs"]["access"]["size"], 22705322)
        self.assertEqual(study["inputs"]["entries"]["size"], 142781)
        self.assertEqual(study["inputs"]["repeat"]["size"], 433619)
        self.assertEqual(study["commands"]["ordered"]["Blood"], ["/bjq", "-S", "-r", ".user.name"])
        self.assertEqual(study["fixture"]["ordered"], study["fixture"]["name"])
        self.assertEqual(len({row["sha256"] for row in study["fixture"].values()}), 6)
        for pair in study["commands"].values():
            self.assertEqual(pair["SlopLang"][1:], pair["Previous"][1:])
        intervals = listing.intervals(study, tuple(objects.JOBS), objects.NAMES)
        self.assertEqual(intervals, study["intervals"])
        self.assertEqual(intervals["family_size"], 42)
        for metric in ("cpu_ms", "wall_ms", "peak_kib"):
            for key in scores:
                self.assertLess(intervals["cells"][f"{key}/Blood/{metric}"]["simultaneous95"][1], 1)
                lo, hi = intervals["cells"][f"{key}/Previous/{metric}"]["simultaneous95"]
                self.assertEqual(hi < 1, key in ("compact", "sorted", "repeat") and metric != "peak_kib")
                self.assertLessEqual(lo, 1)
        self.assertTrue({"cpu_throttle_counter_increased", "cpu_pressure_over_5pct", "io_pressure_over_5pct"}
                        <= set(study["observation"]["risks"]))
        public = json.loads(Path("docs/data.js").read_text().split(" = ", 1)[1].rstrip(";\n"))
        summary, sheet = objects.export()
        self.assertEqual(summary, public["bloodObjects"])
        self.assertEqual(sheet, Path("docs/blood-objects.csv").read_text())
        table = list(csv.DictReader(sheet.splitlines()))
        self.assertEqual(len(table), 42)
        self.assertEqual({r["baseline"] for r in table}, {"Previous", "Blood"})
        for row in table:
            field = dict(wall_ms="wall", cpu_ms="cpu", peak_kib="rss")[row["metric"]]
            value = scores[row["workload"]][row["baseline"]][field]
            self.assertAlmostEqual(float(row["baseline_median"]), value)
        self.assertEqual(sum(d["sooner"] for d in summary["detail"].values()), 210)
        page = Page()
        page.feed(Path("docs/index.html").read_text())
        options = [v for v in page.options["sprint-task"] if v.startswith("objects-")]
        self.assertEqual(options, ["objects-" + k for k in scores])
        samples = study["samples"]
        reordered = [dict(reversed(list(samples[0].items()))), *samples[1:]]
        for bad in ({"acceptance": "PASS"}, {"samples": samples[1:]}, {"samples": reordered},
                    {"cpus": [22, 22]}, {"flags": []}, {"compiler": "unknown"}, {"revision": "other"},
                    *({key: {}} for key in objects.PINS)):
            with self.assertRaises(ValueError):
                objects.checked({**study, **bad})

    def test_blood_query_replay(self):
        sys.path.insert(0, ".")
        self.addCleanup(sys.path.pop, 0)
        from evaluation.cli import listing, paired, queries
        study = json.loads(queries.ARCHIVE.read_bytes())
        scores = queries.checked(study)
        self.assertEqual(len(scores), 12)
        self.assertEqual(scores, study["medians"])
        self.assertEqual(sum(len(p) for b in study["samples"] for p in b.values()), 768)
        self.assertEqual(study["commands"]["last"]["Blood"], ["/bjq", "-s", ".[-1].id"])
        intervals = listing.intervals(study, tuple(queries.JOBS), queries.NAMES)
        self.assertEqual(intervals, study["intervals"])
        self.assertEqual(intervals["family_size"], 36)
        self.assertTrue(all(cell["simultaneous95"][1] < 1 for cell in intervals["cells"].values()))
        self.assertIn("cpu_throttle_counter_increased", study["observation"]["risks"])
        self.assertIn("cpu_pressure_over_5pct", study["observation"]["risks"])
        self.assertEqual(study["inputs"]["access"]["size"], 22705322)
        self.assertEqual(study["inputs"]["sensor"]["rows"], 65536)
        public = json.loads(Path("docs/data.js").read_text().split(" = ", 1)[1].rstrip(";\n"))
        summary, sheet = queries.export()
        self.assertEqual(summary, public["bloodQueries"])
        self.assertEqual(sheet, Path("docs/blood-queries.csv").read_text())
        self.assertEqual(len(list(csv.DictReader(sheet.splitlines()))), 36)
        self.assertEqual(sum(d["sooner"] for d in summary["detail"].values()), 360)
        page = Page()
        page.feed(Path("docs/index.html").read_text())
        options = [v for v in page.options["sprint-task"] if v.startswith("queries-")]
        self.assertEqual(options, ["queries-" + k for k in scores])
        for key, values in scores.items():
            source = study["inputs"][queries.JOBS[key][0]]
            row = summary["detail"][key]
            self.assertEqual((row["rows"], row["bytes"]), (source["rows"], source["size"]))
            for field, unit in zip(("wall", "cpu", "rss"), study["columns"], strict=True):
                self.assertLess(values["SlopLang"][field], values["Blood"][field])
                self.assertEqual(row[field], intervals["cells"][key + "/Blood/" + unit]["simultaneous95"])
        samples = study["samples"]
        reordered = [dict(reversed(list(samples[0].items()))), *samples[1:]]
        for bad in ({"acceptance": "PASS"}, {"samples": samples[1:]}, {"samples": reordered},
                    {"cpus": [22, 22]}, {"flags": []}, {"compiler": "unknown"}, {"revision": "other"},
                    *({key: {}} for key in queries.PINS)):
            with self.assertRaises(ValueError):
                queries.checked({**study, **bad})
        expected = dict(count=2, sha256=sha256(b"A\nB\n").hexdigest())
        paired.verify(b"A\nB\n", "name", expected)
        for bad in (b"B\nA\n", b"A\nA\n", b"A\nB", b"A\nB\nC\n"):
            with self.assertRaises(ValueError):
                paired.verify(bad, "name", expected)

    def test_blood_field_pairs_replay(self):
        sys.path.insert(0, ".")
        self.addCleanup(sys.path.pop, 0)
        from evaluation.cli import field_pairs, thresholds
        old = self.check_column_study(field_pairs, "bloodFieldPairs", "field-pairs", 20, 2560, 180,
                                      {"Blood", "Previous", "Scan"})
        new = self.check_column_study(thresholds, "bloodThresholds", "thresholds", 28, 2688, 168,
                                      {"Blood", "Previous"})
        self.assertEqual(old["inputs"], new["inputs"])
        self.assertEqual(old["binaries"]["lfields"], new["binaries"]["previous"])
        self.assertEqual(old["sources"]["lfields"], new["sources"]["previous"])
        for key, value in old["fixture"].items():
            self.assertEqual(value, new["fixture"][key])
            self.assertEqual(old["commands"][key]["Blood"], new["commands"][key]["Blood"])
            self.assertEqual(old["commands"][key]["SlopLang"], new["commands"][key]["SlopLang"])

    def check_column_study(self, pairs, public_key, slug, count, launches, family, baselines):
        from evaluation.cli import listing
        data = json.loads(pairs.ARCHIVE.read_bytes())
        scores = pairs.study.checked(data)
        self.assertEqual(len(scores), count)
        self.assertEqual(scores, data["medians"])
        self.assertEqual(sum(len(p) for b in data["samples"] for p in b.values()), launches)
        intervals = listing.intervals(data, tuple(pairs.JOBS), pairs.NAMES)
        self.assertEqual(intervals, data["intervals"])
        self.assertEqual(intervals["family_size"], family)
        public = json.loads(Path("docs/data.js").read_text().split(" = ", 1)[1].rstrip(";\n"))
        summary, sheet = pairs.study.export()
        self.assertEqual(summary, public[public_key])
        self.assertEqual(sheet, Path(f"docs/blood-{slug}.csv").read_text())
        rows = list(csv.DictReader(sheet.splitlines()))
        self.assertEqual(len(rows), family)
        self.assertEqual({row["baseline"] for row in rows}, baselines)
        for key, (source, _, _) in pairs.JOBS.items():
            self.assertEqual(summary["detail"][key]["rows"], data["inputs"][source]["rows"])
            for metric, unit in zip(("wall", "cpu", "rss"), data["columns"], strict=True):
                bounds = intervals["cells"][key + "/Blood/" + unit]["simultaneous95"]
                self.assertEqual(summary["detail"][key][metric], bounds)
        samples = data["samples"]
        reordered = [dict(reversed(list(samples[0].items()))), *samples[1:]]
        for bad in ({"acceptance": "PASS"}, {"samples": samples[1:]}, {"samples": reordered},
                    {"cpus": [22, 22]}, {"flags": []}, {"revision": "other"},
                    *({key: {}} for key in pairs.PINS)):
            with self.assertRaises(ValueError):
                pairs.study.checked({**data, **bad})
        return data

    def test_blood_words_replay(self):
        sys.path.insert(0, ".")
        self.addCleanup(sys.path.pop, 0)
        from evaluation.cli import words, listing
        study = json.loads(words.ARCHIVE.read_bytes())
        scores = words.checked(study)
        self.assertEqual(len(scores), 15)
        self.assertEqual(scores, study["medians"])
        self.assertEqual(sum(len(p) for b in study["samples"] for p in b.values()), 960)
        intervals = listing.intervals(study, tuple(words.JOBS), words.NAMES)
        self.assertEqual(intervals, study["intervals"])
        self.assertEqual(intervals["family_size"], 45)
        self.assertTrue(all(cell["simultaneous95"][1] < 1 for cell in intervals["cells"].values()))
        self.assertIn("io_pressure_over_5pct", study["observation"]["risks"])
        self.assertEqual({k: v["rows"] for k, v in study["inputs"].items()}, words.word_inputs.ROWS)
        public = json.loads(Path("docs/data.js").read_text().split(" = ", 1)[1].rstrip(";\n"))
        summary, sheet = words.export()
        self.assertEqual(summary, public["bloodWords"])
        self.assertEqual(sheet, Path("docs/blood-words.csv").read_text())
        self.assertEqual(len(list(csv.DictReader(sheet.splitlines()))), 45)
        self.assertEqual(sum(d["sooner"] for d in summary["detail"].values()), 439)
        page = Page()
        page.feed(Path("docs/index.html").read_text())
        options = [v for v in page.options["sprint-task"] if v.startswith("words-")]
        self.assertEqual(options, ["words-" + k for k in scores])
        for key, values in scores.items():
            source = study["inputs"][words.JOBS[key][0]]
            self.assertEqual(summary["detail"][key]["rows"], source["rows"])
            for field, unit in zip(("wall", "cpu", "rss"), study["columns"], strict=True):
                self.assertLess(values["SlopLang"][field], values["Blood"][field])
                bounds = intervals["cells"][key + "/Blood/" + unit]["simultaneous95"]
                self.assertEqual(summary["detail"][key][field], bounds)
        samples = study["samples"]
        reordered = [dict(reversed(list(samples[0].items()))), *samples[1:]]
        for bad in ({"acceptance": "PASS"}, {"samples": samples[1:]}, {"samples": reordered},
                    {"cpus": [22, 22]}, {"flags": []}, {"compiler": "unknown"}, {"revision": "other"},
                    *({key: {}} for key in words.PINS)):
            with self.assertRaises(ValueError):
                words.checked({**study, **bad})

    def test_blood_field_replay(self):
        sys.path.insert(0, ".")
        self.addCleanup(sys.path.pop, 0)
        from evaluation.cli import fields, listing
        study = json.loads(fields.ARCHIVE.read_bytes())
        scores = fields.checked(study)
        self.assertEqual(len(scores), 10)
        self.assertEqual(scores, study["medians"])
        self.assertEqual(sum(len(p) for b in study["samples"] for p in b.values()), 640)
        intervals = listing.intervals(study, tuple(fields.JOBS), fields.NAMES)
        self.assertEqual(intervals, study["intervals"])
        self.assertEqual(intervals["family_size"], 30)
        self.assertTrue(all(cell["simultaneous95"][1] < 1 for cell in intervals["cells"].values()))
        self.assertIn("memory_pressure_over_5pct", study["observation"]["risks"])
        self.assertEqual({k: v["size"] for k, v in study["inputs"].items()}, fields.SIZES)
        public = json.loads(Path("docs/data.js").read_text().split(" = ", 1)[1].rstrip(";\n"))
        summary, sheet = fields.export()
        self.assertEqual(summary, public["bloodFields"])
        self.assertEqual(sheet, Path("docs/blood-fields.csv").read_text())
        self.assertEqual(len(list(csv.DictReader(sheet.splitlines()))), 30)
        self.assertEqual(sum(d["sooner"] for d in summary["detail"].values()), 297)
        page = Page()
        page.feed(Path("docs/index.html").read_text())
        options = [v for v in page.options["sprint-task"] if v.startswith("fields-")]
        self.assertEqual(options, ["fields-" + k for k in scores])
        for key, values in scores.items():
            source = study["inputs"][fields.JOBS[key][0]]
            self.assertEqual(summary["detail"][key]["rows"], source["rows"])
            for field, unit in zip(("wall", "cpu", "rss"), study["columns"], strict=True):
                self.assertLess(values["SlopLang"][field], values["Blood"][field])
                bounds = intervals["cells"][key + "/Blood/" + unit]["simultaneous95"]
                self.assertEqual(summary["detail"][key][field], bounds)
        samples = study["samples"]
        reordered = [dict(reversed(list(samples[0].items()))), *samples[1:]]
        for bad in ({"acceptance": "PASS"}, {"samples": samples[1:]}, {"samples": reordered},
                    {"cpus": [22, 22]}, {"flags": []}, {"compiler": "unknown"}, {"revision": "other"},
                    *({key: {}} for key in fields.PINS)):
            with self.assertRaises(ValueError):
                fields.checked({**study, **bad})
        expected = dict(count=2, sha256=sha256(b"a\t2\nb\t3\n").hexdigest())
        fields.verify(b"b\t3\na\t2\n", "count", expected)
        for bad in (b"a\t2\nb\t3", b"a\t2\nb\t3\nb\t3\n", b"a\t2\na\t2\n", b"a\t2\nb\t4\n"):
            with self.assertRaises(ValueError):
                fields.verify(bad, "count", expected)
        with self.assertRaises(ValueError):
            fields.verify(b"b\t3\na\t2\n", "project", expected)

    def check_directory_build(self, current, previous, group, table, changed, source_changes=None):
        from evaluation.cli import joint, listing
        study = json.loads(current.archive.read_bytes())
        earlier = json.loads(previous.archive.read_bytes())
        self.assertEqual(joint.checked(study, current), study["medians"])
        self.assertEqual(study["rounds"], 60)
        self.assertEqual(sum(len(p) for b in study["samples"] for p in b.values()), 2976)
        for field in ("commands", "inputs", "fixture", "system", "flags", "rounds", "warmup", "seed"):
            self.assertEqual(study[field], earlier[field])
        for field in ("sources", "binaries"):
            self.assertEqual(set(study[field]), set(earlier[field]))
            expected = changed if field == "binaries" else (source_changes or {"lfind"})
            self.assertEqual({k for k, v in study[field].items() if v != earlier[field][k]}, expected)
        self.assertEqual([k for k, c in study["commands"].items() if c["Blood"][0] == "/bfd"],
                         list(listing.KEYS))
        self.assertEqual(listing.intervals(study, joint.KEYS, joint.PEERS), study["intervals"])
        self.assertEqual(study["intervals"]["family_size"], 72)
        public = json.loads(Path("docs/data.js").read_text().split(" = ", 1)[1].rstrip(";\n"))
        summary, sheet = joint.export(current)
        self.assertEqual(summary, public[group])
        self.assertEqual(sheet, Path(table).read_text())
        self.assertEqual(len(list(csv.DictReader(sheet.splitlines()))), 72)
        for old in ("sources", "binaries", "revision"):
            self.assertRaises(ValueError, joint.checked, {**study, old: earlier[old]}, current)
        self.assertRaises(ValueError, joint.checked, earlier, current)

    def test_deferred_directory_lookup(self):
        sys.path.insert(0, ".")
        self.addCleanup(sys.path.pop, 0)
        from evaluation.cli import lookup, utilities
        self.check_directory_build(lookup.DESIGN, utilities.DESIGN, "bloodLookup",
                                   "docs/blood-lookup.csv", {"lfind"})

    def test_type_restricted_size(self):
        sys.path.insert(0, ".")
        self.addCleanup(sys.path.pop, 0)
        from evaluation.cli import lookup, typed, utilities
        self.check_directory_build(typed.DESIGN, lookup.DESIGN, "bloodTyped",
                                   "docs/blood-typed.csv", set(utilities.PROGRAMS))

    def test_current_utility_replay(self):
        sys.path.insert(0, ".")
        self.addCleanup(sys.path.pop, 0)
        from evaluation.cli import recheck, typed, utilities
        changed = set(utilities.PROGRAMS)
        self.check_directory_build(recheck.DESIGN, typed.DESIGN, "bloodUtilities",
                                   "docs/blood-recheck.csv", changed, changed)
        study = json.loads(recheck.DESIGN.archive.read_bytes())
        self.assertEqual(study["conditions"]["acceptance"], "NOT_RUN")
        self.assertEqual(study["compiler"], "fb0c80ff46edc5daadbf9672677172802378ee93c1755bb0f35e20517f6c84d4")

    def test_blood_utility_replay(self):
        sys.path.insert(0, ".")
        self.addCleanup(sys.path.pop, 0)
        from evaluation.cli import joint, listing, utilities
        study = json.loads(utilities.ARCHIVE.read_bytes())
        earlier = json.loads(joint.ARCHIVE.read_bytes())
        scores = joint.checked(study, utilities.DESIGN)
        self.assertEqual(scores, study["medians"])
        self.assertEqual(study["rounds"], 60)
        self.assertEqual(sum(len(p) for b in study["samples"] for p in b.values()), 2976)
        for field in ("inputs", "fixture", "system"):
            self.assertEqual(study[field], earlier[field])
        for name in (*joint.BLOOD, "measure"):
            self.assertEqual(study["binaries"][name], earlier["binaries"][name])
        for name, side in (("SlopLang", utilities.PROGRAMS), ("Blood", joint.BLOOD)):
            self.assertEqual({p[name][0].lstrip("/") for p in study["commands"].values()}, set(side))
        for key, pair in study["commands"].items():
            if key != "apparent":
                self.assertEqual(pair["Blood"], earlier["commands"][key]["Blood"])
        disk = study["commands"]["apparent"]
        self.assertEqual(disk["Blood"][1:], disk["SlopLang"][1:])
        compressed = study["commands"]["compressed"]
        for peer in joint.PEERS:
            self.assertIn("-z", compressed[peer])
            self.assertEqual(compressed[peer][-40:], [f"{i:02}.zst" for i in range(40)])
        intervals = listing.intervals(study, joint.KEYS, joint.PEERS)
        self.assertEqual(intervals, study["intervals"])
        self.assertEqual(intervals["family_size"], 72)
        public = json.loads(Path("docs/data.js").read_text().split(" = ", 1)[1].rstrip(";\n"))
        summary, sheet = joint.export(utilities.DESIGN)
        self.assertEqual(summary, public["bloodPrevious"])
        self.assertEqual(sheet, Path("docs/blood-utilities.csv").read_text())
        self.assertEqual(len(list(csv.DictReader(sheet.splitlines()))), 72)
        page = Page()
        page.feed(Path("docs/index.html").read_text())
        choices = [v for v in page.options["sprint-task"] if v.startswith("utilities-")]
        self.assertCountEqual(choices, ["utilities-" + k for k in scores])
        for key, pair in study["commands"].items():
            self.assertEqual(summary["detail"][key]["tool"], pair["SlopLang"][0][1:])
            self.assertEqual(summary["detail"][key]["peer"], pair["Blood"][0][1:])
        self.assertRaises(ValueError, joint.checked, study)
        for bad in ({"samples": study["samples"][:-1]}, {"rounds": 30}, {"revision": earlier["revision"]},
                    {"flags": earlier["flags"]}, {"acceptance": "PASS"},
                    *({key: {}} for key in utilities.PINS)):
            with self.assertRaises(ValueError):
                joint.checked({**study, **bad}, utilities.DESIGN)

    def test_blood_joint_replay(self):
        sys.path.insert(0, ".")
        self.addCleanup(sys.path.pop, 0)
        from evaluation.cli import joint, listing
        study = json.loads(joint.ARCHIVE.read_bytes())
        scores = joint.checked(study)
        self.assertEqual(len(scores), 24)
        self.assertEqual(scores, study["medians"])
        self.assertEqual(sum(len(p) for b in study["samples"] for p in b.values()), 1536)
        intervals = listing.intervals(study, joint.KEYS, joint.PEERS)
        self.assertEqual(intervals, study["intervals"])
        self.assertEqual(intervals["family_size"], 72)
        uncertain = {k for k, cell in intervals["cells"].items() if cell["simultaneous95"][1] >= 1}
        self.assertEqual(uncertain, {key + "/Blood/wall_ms" for key in ("jpg", "links", "suffix")})
        self.assertTrue(all(intervals["cells"][k]["simultaneous95"][0] < 1 for k in uncertain))
        self.assertEqual(study["observation"]["samples"], 204)
        self.assertIn("cpu_throttle_counter_increased", study["observation"]["risks"])
        public = json.loads(Path("docs/data.js").read_text().split(" = ", 1)[1].rstrip(";\n"))
        summary, sheet = joint.export()
        self.assertEqual(summary, public["bloodJoint"])
        self.assertEqual(sheet, Path("docs/blood-joint.csv").read_text())
        self.assertEqual(len(list(csv.DictReader(sheet.splitlines()))), 72)
        page = Page()
        page.feed(Path("docs/index.html").read_text())
        choices = [v for v in page.options["sprint-task"] if v.startswith("joint-")]
        self.assertCountEqual(choices, ["joint-" + k for k in scores])
        for key, values in scores.items():
            for field, unit in zip(("wall", "cpu", "rss"), study["columns"], strict=True):
                self.assertLess(values["SlopLang"][field], values["Blood"][field])
                bounds = intervals["cells"][key + "/Blood/" + unit]["simultaneous95"]
                self.assertEqual(summary["detail"][key][field], bounds)
        samples = study["samples"]
        reversed_order = [dict(reversed(list(samples[0].items()))), *samples[1:]]
        for bad in ({"acceptance": "PASS"}, {"samples": samples[1:]}, {"samples": reversed_order},
                    {"cpus": [22, 22]}, {"flags": {}}, {"compiler": "unknown"}, {"revision": "other"},
                    *({key: {}} for key in joint.PINS)):
            with self.assertRaises(ValueError):
                joint.checked({**study, **bad})
        expected = dict(count=2, sha256=sha256(b"1 3\n2 5").hexdigest())
        joint.verify_records(b"2 5\n1 3\n", "count", expected)
        for bad in (b"2 5\n1 3", b"2 5\n1 3\n1 3\n", b"1 3\n1 3\n", b"2 5\r\n1 3\n"):
            with self.assertRaises(ValueError):
                joint.verify_records(bad, "count", expected)

    def test_three_close_queries(self):
        sys.path.insert(0, ".")
        self.addCleanup(sys.path.pop, 0)
        from evaluation.cli import listing, joint
        data = json.loads(Path("bench/cli-tail.json").read_bytes())
        prior = json.loads(joint.ARCHIVE.read_bytes())
        selected = {k for k in joint.KEYS if
                    prior["intervals"]["cells"][k + "/Blood/wall_ms"]["simultaneous95"][1] >= 1}
        self.assertEqual(set(listing.CLOSE), selected)
        self.assertEqual(data["rounds"], 60)
        self.assertEqual(data["revision"], listing.TAIL)
        self.assertEqual(data["sources"]["previous"], prior["sources"]["lfind"])
        self.assertEqual(data["binaries"]["bfd"], prior["binaries"]["bfd"])
        self.assertEqual(sum(len(p) for b in data["samples"] for p in b.values()), 558)
        medians, intervals = listing.summarize(data)
        self.assertEqual(medians, data["medians"])
        self.assertEqual(intervals, data["intervals"])
        self.assertEqual(intervals["family_size"], 18)
        self.assertEqual(set(medians), selected)
        supported = {k for k, cell in intervals["cells"].items() if cell["simultaneous95"][1] < 1}
        self.assertEqual(supported, {f"{k}/Blood/{unit}" for k in selected for unit in listing.UNITS}
                         | {"jpg/Previous/cpu_ms", "suffix/Previous/cpu_ms"})
        self.assertFalse(any(c["simultaneous95"][0] > 1 for c in intervals["cells"].values()))
        self.assertEqual(data["observation"]["samples"], 137)
        self.assertIn("cpu_throttle_counter_increased", data["observation"]["risks"])
        summary, csv_text = listing.tail_comparisons()
        self.assertEqual(Path("docs/blood-tail.csv").read_text(), csv_text)
        self.assertEqual(len(list(csv.DictReader(csv_text.splitlines()))), 18)
        public = json.loads(Path("docs/data.js").read_text().split(" = ", 1)[1].rstrip(";\n"))
        self.assertEqual(public["bloodTail"], summary)
        for key in selected:
            self.assertEqual(data["fixture"][key], prior["fixture"][key])
            for name in joint.PEERS:
                self.assertEqual(data["commands"][key][name], prior["commands"][key][name])
            for field, unit in zip(("wall", "cpu", "rss"), listing.UNITS, strict=True):
                bounds = intervals["cells"][key + "/Blood/" + unit]["simultaneous95"]
                self.assertEqual(summary["detail"][key][field], bounds)
        for bad in ({"rounds": 30}, {"commands": listing.commands()}, {"samples": data["samples"][2:]},
                    {"revision": listing.BATCH}, {"cpus": [1, 2, 1]}):
            with self.assertRaises(ValueError):
                listing.checked({**data, **bad})

    def test_disk_study(self):
        sys.path.insert(0, ".")
        self.addCleanup(sys.path.pop, 0)
        from evaluation.cli import disk
        study = json.loads(Path("bench/cli-disk.json").read_bytes())
        medians, intervals = disk.summarize(study)
        self.assertEqual(study["medians"], medians)
        self.assertEqual(study["intervals"], intervals)
        self.assertEqual(intervals["family_size"], 15)
        self.assertEqual(study["fixture"]["total"], 73000241)
        self.assertEqual(study["fixture"]["names"],
                         "b402fc7051dd81fc0eb0644c1c1f9193f5dda82d780b111f0549b71c7af15f80")
        scores, sheet = disk.followups()
        data = json.loads(Path("docs/data.js").read_text().split(" = ", 1)[1].rstrip(";\n"))
        self.assertEqual(scores, data["bloodFollowups"])
        self.assertEqual(sheet, Path("docs/blood-followups.csv").read_text())
        self.assertEqual(scores["apparent"], medians)
        for peer, wins in (("Blood-2", [58, 60, 60]), ("Previous", [60, 6, 35])):
            self.assertEqual([sum(row["SlopLang"][i] < row[peer][i] for row in study["samples"][2:])
                              for i in range(3)], wins)
        damaged = study["samples"][:]
        damaged[2] = dict(reversed(list(damaged[2].items())))
        for bad in ({"acceptance": "PASS"}, {"samples": damaged}, {"samples": damaged[:-1]},
                    {"commands": {**study["commands"], "Blood": ["/bdu"]}}):
            with self.assertRaises(ValueError):
                disk.summarize({**study, **bad})

    def test_cli_groups(self):
        sys.path.insert(0, ".")
        self.addCleanup(sys.path.pop, 0)
        from evaluation.cli import measure
        report = json.loads(Path("bench/cli.json").read_text())
        data = json.loads(Path("docs/data.js").read_text().split(" = ", 1)[1].rstrip(";\n"))
        self.assertFalse(data["utilities"].keys() & data["cli"].keys())
        self.assertEqual(set(data["cli"]), {case[1] for case in measure.cases()})
        for group, key, file, commands in measure.cases():
            case = report["cases"][key]
            self.assertEqual((case["group"], case["file"], case["commands"]), (group, file, commands))
            self.assertEqual(set(commands), set(data["cli"][key]))
            for tool, samples in case["samples"].items():
                self.assertEqual(len(samples), measure.ROUNDS)
                row = data["cli"][key][tool]
                for column, field in (("wall", "ms"), ("cpu", "cpu"), ("rss", "rss")):
                    self.assertEqual(row[column], median(s[field] for s in samples))

    def test_quorum(self):
        subprocess.run([sys.executable, "-B", "-m", "unittest", "evaluation.quorum.test_quorum"],
                       check=True, timeout=60)

    def test_field_medians(self):
        report = json.loads(Path("bench/distance-field.json").read_text())
        with Path("docs/levenshtein-field.csv").open() as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(len(rows), 44)
        self.assertTrue({"pomar", "kova"} <= report["cases"].keys())
        for case in report["cases"].values():
            for name, samples in case["samples"].items():
                fixture = report["fixtures"][name]
                row, = [r for r in rows if r["implementation"] == case["name"]
                        and int(r["words"]) == fixture["words"]]
                self.assertEqual(len(samples), 3)
                self.assertEqual(int(row["pairs"]), fixture["pairs"])
                for column, field in (("wall_ms", "ms"), ("cpu_ms", "cpu"), ("peak_kib", "rss")):
                    self.assertEqual(float(row[column]), median(s[field] for s in samples))

    def test_compact_programs(self):
        from compact import TASKS, cases, source
        page = Page()
        page.feed(Path("docs/index.html").read_text())
        self.assertEqual(page.options["compact-metric"], ["source", "laws", "x86_64", "aarch64"])
        self.assertIn("compact.json", page.links)
        study = json.loads(Path("docs/compact.json").read_bytes())
        data = json.loads(Path("docs/data.js").read_text().split(" = ", 1)[1].rstrip(";\n"))
        self.assertEqual(set(study["programs"]), set(TASKS))
        self.assertEqual(set(data["compact"]), set(TASKS))
        for task, (expanded, compact, laws) in TASKS.items():
            row = study["programs"][task]
            self.assertEqual(row["laws"], source(laws))
            chart = data["compact"][task]
            for index, (kind, path) in enumerate((("expanded", expanded), ("compact", compact))):
                inputs = source(path)
                for key, value in inputs.items():
                    self.assertEqual(row[kind][key], value)
                self.assertEqual(chart["source"][index], inputs["tokens"])
                self.assertEqual(chart["laws"][index], inputs["tokens"] + row["laws"]["tokens"])
                for target in ("x86_64", "aarch64"):
                    self.assertEqual(row[kind][target]["cases"], len(list(cases(task))))
                    self.assertEqual(chart[target][index], row[kind][target]["bytes"])

    def test_build_checks(self):
        html = Path("docs/index.html").read_text()
        report = Path("bench/guardrails/results.md").read_text()
        table = report.split("| --- |", 1)[1].split("## Equal priority replay")[0]
        records = [line.strip("| ").split(" | ") for line in table.splitlines()[1:] if line.startswith("|")]
        self.assertEqual(len(records), 20)
        for original, repair in zip(records[:10], records[10:], strict=True):
            self.assertEqual(repair[0], original[0] + " (fixed)")
            self.assertLessEqual(set(repair[1:]), {"pass", "n/a"})
        rows = re.findall(r'<tr data-checks="([^"]+)">.*?<td>(\w+)</td><td>(\w+)</td>', html)
        self.assertEqual(len(rows), 6)
        for (settings, kern, rust), record in zip(rows, records[:6], strict=True):
            expected = [{"pass": "Built", "warn": "Warning"}.get(status, "Blocked")
                        for status in record[3:7]]
            self.assertEqual(settings.split(), expected)
            self.assertEqual(rust, expected[0])
            self.assertRegex(record[1], r"^E\d+$")
            self.assertEqual(kern, "Blocked")
        self.assertEqual([sum(row[0].split()[i] == "Blocked" for row in rows) for i in range(4)],
                         [0, 2, 5, 6])
        for record in records[6:10]:
            self.assertEqual((record[1], record[3], record[7]), ("pass", "pass", "blocked"))
        self.assertEqual((records[6][2], records[7][2], records[7][8]), ("E34", "E69", "pass"))
        self.assertIn("| 7 then 12 | 7 | 7 |", report)
        self.assertIn("| 12 then 7 | 12 | 7 |", report)

    def test_source_aliases(self):
        for folder in (Path("examples"), Path("docs/bank")):
            for source in folder.glob("*.metl"):
                if folder == Path("examples"):
                    self.assertEqual(source.read_bytes(), source.with_suffix(".mlang").read_bytes())
                old = source.with_suffix(".pig")
                self.assertEqual(source.read_bytes(), old.read_bytes(), source)

    def test_launch_examples(self):
        version = Path("packaging/manifest").read_text().splitlines()[0].split()[2]
        home = Path("docs/index.html").read_text()
        self.assertIn(f'v{version} <span>In development</span>', home)
        self.assertIn(f'Metal v{version}', Path("docs/bank/index.html").read_text())
        for name in ("round0", "cart", "search", "measurements", "recent"):
            self.assertIn(f'download="{name}.metl"', home)
        subprocess.run(["node", "--check", "docs/sprint.js"], check=True, timeout=10)
        cases = {"clamp": [(-7, 0), (42, 42), (145, 100)],
                 "abs": [(-1, 1), (0, 0), (-1000000, 1000000), (1000001, 0)]}
        with tempfile.TemporaryDirectory() as folder:
            for name, samples in cases.items():
                binary = Path(folder) / name
                flags = ["--no-solver"] if name == "clamp" else ["--spec", "examples/abs.spec.metl"]
                subprocess.run(["./metallang", "build", f"examples/{name}.metl", *flags, "-o", binary],
                               check=True, timeout=10)
                for value, expected in samples:
                    result = subprocess.check_output([binary, str(value)], timeout=5)
                    self.assertEqual(int(result), expected)

    def test_homepage_examples(self):
        base = Path("docs/examples")
        html = Path("docs/index.html").read_text()
        shown = html.split('<code id="cart-source">', 1)[1].split("</code>", 1)[0]
        cart = (base / "cart.kn").read_text()
        self.assertEqual(unescape(re.sub(r"<[^>]+>", "", shown)) + "\n", cart)
        subprocess.run(["node", "--check", "docs/examples.js"], check=True, timeout=10)
        for name in ("cart", "search", "measurements"):
            subprocess.run(["./kern", "check", base / (name + ".kn"), "--order"],
                           check=True, capture_output=True, timeout=10)
        with tempfile.TemporaryDirectory() as temp:
            over = Path(temp, "over.kn")
            over.write_text(cart.replace("<= 50", "<= 40"))
            result = subprocess.run(["./kern", "check", over, "--order"],
                                    capture_output=True, timeout=10)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(b"E34", result.stdout + result.stderr)

    def test_homepage_measurements(self):
        sys.path.insert(0, ".")
        self.addCleanup(sys.path.pop, 0)
        from forms import source

        tables, _ = source.read(Path("docs/examples/search.kn"))
        rows = tables["trials"].value.rows
        self.assertEqual([r[:2] for r in rows], [(i, j) for i in range(8) for j in range(901, 925)])
        self.assertTrue(all(v in (0, 1) for r in rows for v in r[2:]))
        transitions = [r[2:] for r in rows]
        self.assertEqual((transitions.count((0, 1)), transitions.count((1, 0))), (46, 26))
        for col, expected in [(2, [16, 14, 18, 0, 16, 15, 16, 4]), (3, [21, 11, 19, 0, 19, 22, 23, 4])]:
            self.assertEqual([sum(r[col] for r in rows if r[0] == i) for i in range(8)], expected)

        tables, _ = source.read(Path("docs/examples/measurements.kn"))
        self.assertEqual(list(tables["distance"].value.rows),
                         [(0, 102, 825, 1028), (1, 46, 736, 888), (2, 42, 737, 892)])
        times = {(r[0], r[1]): r[3] for r in tables["runtime9"].value.rows}
        self.assertEqual(len(times), 80)
        ratio = median(times[9, i] / times[0, i] for i in range(40))
        self.assertEqual(round((1 - ratio) * 100, 1), 9.6)
        self.assertAlmostEqual(ratio, tables["runtime9_summary"].value.rows[0][2] / 1e6, delta=1e-6)

    def test_recent_studies(self):
        results = json.loads(Path("docs/recent.json").read_bytes())
        self.assertIs(results["scored"], False)
        self.assertEqual({k: sum(v.values()) for k, v in results["proofs"].items()},
                         {"Original": 23, "First round": 56, "Third, fixed": 48, "Third, recursive": 49})
        self.assertEqual(results["scan"]["libc"], {"lower": 10, "inconclusive": 2, "higher": 0})
        self.assertEqual(results["compare"]["libc"], {"lower": 28, "inconclusive": 6, "higher": 2})
        self.assertEqual(results["rolling_sums"], dict(lead=59, tie=5, uncertain=190, loss=2))
        self.assertEqual(results["arm_columns"], dict(fewer=19, same=2, more=4,
                         column=[7271, 419], first=[17, 31]))
        scans = results["field_scans"]
        self.assertEqual([scans[k]["launches"] for k in ("first", "grouped")], [1152, 3072])
        self.assertEqual(scans["first"]["wall"]["Blood"], dict(faster=11, unclear=0, slower=1))
        for peer, count in (("Blood", 24), ("Previous", 22), ("Scan", 16)):
            self.assertEqual(scans["grouped"]["wall"][peer], dict(faster=count, unclear=24-count, slower=0))
        self.assertEqual(results["json_decode"], dict(pairs=1740, faster_than_blood=1731,
                         faster_than_prior=30, slower_than_prior=0, comparisons=58))
        self.assertEqual(results["rune"]["events_x86_64"],
                         dict(scenes_per_suite=500, reports=3387, tooltip_frames=19622))
        maps = results["map_insertion"]
        for caller, faster, slower, clang, gcc in (("Slop", 19, 1, 10, 1), ("Batch", 22, 4, 2, 0)):
            prepared = maps["prepared"][caller]
            self.assertEqual(prepared["previous"], dict(faster=faster, open=49-faster-slower, slower=slower))
            self.assertEqual(prepared["Clang"]["slower"], clang)
            self.assertEqual(prepared["GCC"]["slower"], gcc)
            for peer in ("Clang", "GCC", "Rust"):
                self.assertEqual(maps["process"][caller][peer]["faster"], 49)
        self.assertEqual(results["geometry"]["proposals"], 10361)
        prefix = results["prefix"]
        self.assertEqual(prefix["prepared"]["peers"], dict(faster=47, open=6, slower=1))
        self.assertEqual(prefix["helpers"]["prior"], dict(faster=564, open=1588, slower=24))
        self.assertEqual(prefix["helpers"]["libc"], dict(faster=268, open=747, slower=1161))
        single = results["single"]
        self.assertEqual(single["process"]["prior"], dict(faster=0, open=27, slower=0))
        self.assertEqual(single["prepared"]["prior"], dict(faster=19, open=8, slower=0))
        self.assertEqual(single["prepared"]["peers"], dict(faster=78, open=3, slower=0))
        self.assertEqual(single["helpers"]["prior"], dict(faster=331, open=374, slower=0))
        self.assertEqual(single["helpers"]["libc"], dict(faster=3, open=111, slower=591))
        self.assertEqual(results["repeated"]["prepared"]["peers"], dict(faster=15, open=6, slower=0))
        fields = results["adjacent"]
        self.assertEqual(fields["process"]["peers"], dict(faster=21, open=0, slower=0))
        self.assertEqual(fields["prepared"]["peers"], dict(faster=16, open=5, slower=0))
        self.assertEqual(fields["helpers"]["prior"], dict(faster=126, open=1341, slower=149))
        self.assertEqual(fields["helpers"]["libc"], dict(faster=25, open=166, slower=1425))
        rune = results["rune"]
        self.assertEqual((rune["traces"], rune["events"]), (83, 7629))
        self.assertEqual((rune["layouts_per_profile"], rune["transitions_per_profile"]), (441, 315534))
        self.assertEqual(rune["contrast_per_target"], dict(fills=18, text=36, multi=5220))
        self.assertEqual(rune["accents_per_profile"], dict(layouts=872, fields=340, transitions=184140))
        for name in ("index", "status"):
            page = Page()
            page.feed(Path(f"docs/{name}.html").read_text())
            self.assertIn("recent.json", page.links)
            self.assertIn("examples/recent.kn", page.links)

    def test_lookup_medians_match_both_studies(self):
        lookups = json.loads(Path("docs/recent.json").read_bytes())["lookups"]
        self.assertEqual([(row["study"], row["shape"]) for row in lookups],
                         [(s, f) for s in ("swizzle", "q15") for f in ("scene", "wide")])
        for run in lookups:
            report = Path(f'bench/web/{run["study"]}.md').read_text()
            header = next(line for line in report.splitlines() if line.startswith("| Frame | Engine |"))
            labels = header.strip("| ").split(" | ")[2:]
            self.assertEqual(len(run["cases"]), 4)
            for row in run["cases"]:
                values = row["median_ms"]
                names = labels[:len(values)]
                self.assertEqual(set(names), set(values))
                cells = [run["shape"], row["engine"], *(f"{values[k]:.5f}" for k in names)]
                self.assertIn("| " + " | ".join(cells) + " |", report)
                if run["study"] == "q15":
                    for name in ("Halfwords", "Relaxed"):
                        self.assertEqual(values["Q15"] < values[name], row["engine"] == "webkit")
        latest = lookups[2]["cases"][-1]["median_ms"]
        self.assertEqual(round(100 * (1 - latest["Q15"] / latest["Halfwords"]), 1), 15.2)
        released = lookups[0]["cases"][-1]["median_ms"]
        self.assertEqual(round(100 * (released["Relaxed"] / released["Halfwords"] - 1), 1), 7.1)

    def test_recent_tables(self):
        sample = Path("docs/examples/recent.kn")
        subprocess.run(["./kern", "check", sample], capture_output=True, check=True, timeout=10)
        with tempfile.TemporaryDirectory() as temp:
            changed = Path(temp, "reversed.kn")
            changed.write_text(sample.read_text().replace("rune_quoted[0]<", "rune_quoted[0]>"))
            result = subprocess.run(["./kern", "check", changed], capture_output=True, timeout=10)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(b"E34", result.stdout + result.stderr)

    def test_renderer_matches_published_report(self):
        results = json.loads(Path("docs/recent.json").read_bytes())["renderer"]
        report = Path("bench/web/README.md").read_text().split("## Four-vector results\n")[1]
        table = [r.strip("| ").split(" | ") for r in report.split("###")[0].splitlines() if r.startswith("|")]
        self.assertEqual(len(results["cases"]), 16)
        expected = ["lower", "lower", "tied", "tied"] * 4
        expected[11] = "higher"  # WebKit, 2400 × 160
        self.assertEqual([r["result"] for r in results["cases"]], expected)
        self.assertEqual((results["bytes"], results["previous_bytes"]), (2738, 2161))
        self.assertEqual(len(results["cases"][2]["best_peers"]), 6)
        self.assertEqual(results["cases"][11]["best_peers"], ["AssemblyScript"])
        demo = results["cases"][1]["median_ms"]
        self.assertEqual(round(100 * (demo["Kern SIMD"] / demo["15bc956"] - 1), 1), 0.8)
        for case in results["cases"]:
            self.assertEqual(len(case["median_ms"]), 22)
            if case["engine"] == "webkit":
                self.assertLess(case["median_ms"]["Kern SIMD"], case["median_ms"]["15bc956"])
        for case, cells in zip(results["cases"], table[2:], strict=True):
            row = dict(zip(table[0], cells, strict=True))
            self.assertEqual(row["Size"], f'{case["width"]} × {case["height"]}')
            self.assertEqual(row["Engine"].lower(), case["engine"])
            for name, value in case["median_ms"].items():
                self.assertEqual(row[name], f"{value:.4f}")
            self.assertEqual(row["Kern SIMD vs fastest peer"], case["result"])

    def test_metal_lang_pages(self):
        for name in ("index.html", "web/index.html", "status.html", "leaderboard.html"):
            html = Path("docs", name).read_text()
            self.assertNotIn("ParkerrDev/kern", html)
            self.assertIn(">Metal</a>", html)
            self.assertNotIn("SlopLang", html)
            self.assertNotIn("ParkerrDev/slop-lang", html)
            self.assertNotRegex(html, r">[^<]*\bKern\b")
        for asset in ("metallang.svg", "die.svg", "mark.svg"):
            self.assertNotIn("kern", Path("docs", asset).read_text().lower())
        self.assertIn("loadMetal", Path("docs/web/demo.mjs").read_text())
        self.assertIn("./metal check", Path("docs/index.html").read_text())

    def test_wordmark_preload(self):
        page = Path("docs/index.html").read_text()
        widths = (440, 768, 1100, 1760)
        files = [f"metal-{w}.webp" for w in widths]
        variants = []
        for file, width in zip(files, widths):
            data = Path("docs", file).read_bytes()
            variants.append(f"{file}?v={sha256(data).hexdigest()[:12]} {width}w")
        sources = ", ".join(variants)
        self.assertIn(f' imagesrcset="{sources}"', page)
        self.assertIn(f' srcset="{sources}"', page)
        sizes = re.search(r' imagesizes="([^"]+)"', page)[1]
        self.assertIn(f' sizes="{sizes}"', page)

    def test_page_assets(self):
        # Keep the shared theme, artwork and scripts in sync across cached pages.
        pages = {
            "index.html": ("site.css", "mark.svg", "examples.js", "race-data.js", "race.js", "languages.js",
                           "field.js", "player.js", "launch.js", "site.js", "data.js", "workloads.js", "standings.js", "charts.js", "search.js",
                           "bank.js", "sprint.css", "sprint.js", "picker.js", "metal-1760.webp", "polish.js", "measurements.js"),
            "bank/index.html": ("../site.css", "../bank.js", "../mark.svg"),
            "research.html": ("site.css", "status.css", "research.css", "mark.svg"),
            "status.html": ("site.css", "status.css", "mark.svg", "languages.js", "status.js"),
            "web/index.html": ("../site.css", "web.css", "demo.mjs", "../mark.svg"),
            "leaderboard.html": ("leaderboard.css", "mark.svg", "languages.js", "matched-data.js", "matched-pairs.js", "index-math.js", "leaderboard.js"),
            "index-archive.html": ("archive.css", "mark.svg", "languages.js", "leaderboard-data.js", "archive.js", "matched.js", "matched.css", "matched-data.js", "matched-utilities.js"),
        }
        for name, assets in pages.items():
            path = Path("docs", name)
            page = Page()
            page.feed(path.read_text())
            root = "../" if "/" in name else ""
            for asset in (*assets, root + "finish.css", root + "finish.js"):
                digest = sha256((path.parent / asset).read_bytes()).hexdigest()[:12]
                expected = f"{asset}?v={digest}"
                links = [link for link in page.links if link.partition("?")[0] == asset]
                if asset.endswith("mark.svg"):
                    self.assertEqual(set(links), {expected}, name)
                else:
                    self.assertEqual(links, [expected], name)

        for script, resources in {
            "polish.js": ("effects/header.wasm", "effects/header-scalar.wasm", "web/library.mjs", "web/header.mjs"),
            "finish.js": ("effects/motion.wasm",),
        }.items():
            code = Path("docs", script).read_text()
            for asset in resources:
                digest = sha256(Path("docs", asset).read_bytes()).hexdigest()[:12]
                self.assertIn(f"{asset}?v={digest}", code)
        logo = sha256(Path("docs/mark.svg").read_bytes()).hexdigest()[:12]
        self.assertIn(f"mark.svg?v={logo}", Path("docs/sprint.css").read_text())
        for source, assets in {
            "index.html": ("share.png",),
            "bank/index.html": ("share.png",),
        }.items():
            content = Path("docs", source).read_text()
            for asset in assets:
                digest = sha256(Path("docs/bank", asset).read_bytes()).hexdigest()[:12]
                self.assertIn(f"bank/{asset}?v={digest}", content, source)

    def test_page(self):
        page = Page()
        page.feed(Path("docs/index.html").read_text())
        repo = "https://github.com/ParkerrDev/metal-lang"
        raw = "https://raw.githubusercontent.com/ParkerrDev/metal-lang/master/"
        home = "https://metal-lang.org/"
        self.assertEqual(page.links.count(home), 1)
        for link in page.links:
            if link.startswith("#"):
                self.assertIn(link[1:], page.ids)
            elif link.startswith("?compare="):
                name, sep, anchor = link.removeprefix("?compare=").partition("#")
                self.assertEqual((sep, anchor), ("#", "compare"))
                self.assertIn(anchor, page.ids)
                with Path("docs/cli.csv").open() as stream:
                    self.assertIn(name, {r["implementation"] for r in csv.DictReader(stream)})
            elif link == "web/index.html#header":
                self.assertIn('href="#header"', Path("docs/web/index.html").read_text())
            elif link == home:
                self.assertIn(f'<link rel="canonical" href="{home}">', Path("docs/index.html").read_text())
            elif link == "https://language-index.parkerrhunt.workers.dev/":
                self.assertEqual(page.links.count(link), 1)
            elif link.startswith(raw):
                self.assertTrue(Path(link.removeprefix(raw).split("#")[0]).is_file(), link)
            elif link.startswith(repo):
                if "/master/" in link:
                    self.assertTrue(Path(link.split("/master/")[1].split("#")[0]).exists(), link)
            else:
                location, _, fragment = link.partition("#")
                target = Path("docs") / location.partition("?")[0]
                self.assertTrue(target.is_file(), link)
                if fragment:
                    other = Page()
                    other.feed(target.read_text())
                    self.assertIn(fragment, other.ids, link)


class SceneTiming(unittest.TestCase):
    def test_alternating_pairs(self):
        # The ratios are 2 and 9. Dividing the medians would give 6.67.
        samples = [[160000, 80000], [160000, 1440000]] * 16
        row = {"hardware": True, "repetitions": 16, "alternating_batches_ns": samples}
        self.assertEqual(scene_times(row), {"scalar": 50, "fast": 7.5, "speedup": 5.5})
        for invalid in ({"hardware": False}, {"repetitions": 8},
                        {"alternating_batches_ns": samples[:-1]},
                        {"alternating_batches_ns": [[1, 0]] + samples[1:]}):
            with self.assertRaises(ValueError):
                scene_times(row | invalid)

    def test_pinned_cpu_description(self):
        sample = ("processor : 0\nCPU part : 0xc00\n\n"
                  "processor : 3\nCPU part : 0xd49\nCPU revision : 0\n")
        self.assertEqual(cpu_model(sample, 3), "CPU part: 0xd49, CPU revision: 0")


if __name__ == "__main__":
    unittest.main()
