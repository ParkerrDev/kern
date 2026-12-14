"""Checks for the rerun of Blood's published rows and its recorded observations."""
import json
import shlex
import statistics
import subprocess
import unittest

from evaluation.blood import published as p


class Published(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rows = [json.loads(line) for line in (p.ROOT / "bench/blood.jsonl").read_text().splitlines()]
        cls.header, cls.cases = rows[0], rows[1:]

    def test_fresh_runs_preserve_archives(self):
        for target, name in (("blood-bench", "blood.jsonl"), ("blood-repeat", "blood-repeat.jsonl")):
            plan = subprocess.check_output(["make", "-n", target], cwd=p.ROOT, text=True, timeout=10)
            command, = [shlex.split(line) for line in plan.splitlines() if "evaluation.blood.published" in line]
            self.assertEqual(command.count("--out"), 1)
            self.assertEqual(command[command.index("--out") + 1], "build/" + name)
            self.assertNotIn("bench/", plan)

    def test_normalization(self):
        self.assertEqual(p.normal("lines", b"b\na\n"), p.normal("lines", b"a\nb"))
        self.assertEqual(p.normal("paths", b"./x/\ny\n"), p.normal("paths", b"y\nx\n"))
        self.assertNotEqual(p.normal("lines", b"x/\n"), p.normal("lines", b"x\n"))
        self.assertEqual(p.normal("lines", b"")[1], 0)

    def test_rows_cover_every_side(self):
        cases = [*p.grep_cases(["tree/a", "tree/b"]), *p.find_cases()]
        self.assertEqual(len(cases), 8)
        for _, kind, sides in cases:
            self.assertIn(kind, ("lines", "paths"))
            self.assertEqual(sorted(sides), ["blood", "blood -j1", "kern", "rust", "rust -j1"])
            self.assertTrue(all(argv[0][1:] in p.TOOLS for argv in sides.values()))
            for name in ("blood", "rust"):
                single = sides[name + " -j1"]
                self.assertEqual([arg for i, arg in enumerate(single)
                                  if arg != "-j" and single[i - 1] != "-j"], sides[name])

    def test_recorded_run(self):
        self.assertEqual(self.header["corpus_sha256"], p.CORPUS[0])
        self.assertEqual(self.header["tree_files"], p.CORPUS[1])
        self.assertEqual(self.header["versions"], {"rg": "ripgrep 16.0.0", "fd": "fd 10.5.2"})
        for name, (_, digest) in p.BLOOD.items():
            self.assertEqual(self.header["binaries"][name], digest)
        labels = [label for label, _, _ in [*p.grep_cases([]), *p.find_cases()]]
        self.assertEqual([case["case"] for case in self.cases], labels)
        for case in self.cases:
            self.assertTrue(case["matched"])
            self.assertEqual(len({tuple(side["output"]) for side in case["sides"].values()}), 1)
            for side in case["sides"].values():
                self.assertEqual(side["exit"], [0])
                self.assertGreater(side["vmhwm_kib"], 0)
                samples = side["samples"]
                self.assertEqual(len(samples), self.header["runs"])
                self.assertEqual({s["exit"] for s in samples}, {0})
                self.assertTrue(all(s["wall_ns"] > 0 and s["cpu_us"] >= 0 for s in samples))
                self.assertEqual(side["median_ms"], statistics.median(s["wall_ns"]/1e6 for s in samples))
                self.assertEqual(side["cpu_ms"], statistics.median(s["cpu_us"] for s in samples)/1e3)
                for sample in samples:
                    self.assertRegex(sample["stdout_sha256"], r"^[0-9a-f]{64}$")
                if side["stable"]:
                    self.assertEqual(len({s["stdout_sha256"] for s in samples}), 1)

    def test_output_regressions(self):
        original = (p.ROOT / "bench/blood-original.jsonl").read_text().splitlines()
        pairs = json.loads((p.ROOT / "bench/task-bulk.json").read_text())
        self.assertFalse(pairs["scored"])
        for raw, case, pair in zip(original[1:], self.cases, pairs["data"], strict=True):
            earlier = json.loads(raw)
            self.assertEqual(earlier["case"], case["case"])
            self.assertEqual(pair["case"], case["case"])
            self.assertEqual(earlier["sides"]["kern"]["output"], case["sides"]["kern"]["output"])
            self.assertEqual(pair["output"]["lines"], case["sides"]["kern"]["output"][1])
            self.assertEqual({s["stdout_sha256"] for s in case["sides"]["kern"]["samples"]},
                             {pair["output"]["sha256"]})
            for side in pair["sides"].values():
                self.assertEqual(len(side["ns"]), 6)
                self.assertTrue(all(value > 0 for value in side["ns"]))
        self.assertEqual(pairs["repeat"][0]["output"], pairs["data"][-1]["output"])

    def test_document_matches_observations(self):
        text = (p.ROOT / "docs/blood.md").read_text()
        for case in self.cases:
            for side in case["sides"].values():
                value = side["median_ms"]
                self.assertIn(f"| {value:.2f} |" if value < 100 else f"| {value:.0f} |", text)
                self.assertIn(f"| {side['vmhwm_kib']} |", text)

    def test_traversal_pairs(self):
        previous = list(map(json.loads, (p.ROOT/"bench/blood-search.jsonl").read_bytes().splitlines()))
        report = json.loads((p.ROOT/"bench/task-walk.json").read_bytes())
        self.assertFalse(report["scored"])
        self.assertEqual(tuple(report["fixture"]), p.CORPUS)
        self.assertEqual(report["pairs"], 10)
        self.assertEqual(p.digest(p.ROOT/"evaluation/blood/archive/lfind-serial.kn"), report["source_after"])
        table = (p.ROOT/"docs/blood.md").read_text()
        for pair, prior, row in zip(report["data"], previous[5:], self.cases[4:], strict=True):
            self.assertEqual((pair["case"], prior["case"]), (row["case"], row["case"]))
            medians = []
            for side, header, case in (("before", previous[0], prior), ("after", self.header, row)):
                samples = pair["sides"][side]
                self.assertEqual(len(samples["ns"]), report["pairs"])
                self.assertTrue(all(t > 0 for t in samples["ns"]))
                self.assertEqual(samples["binary"], header["binaries"]["lfind"])
                self.assertEqual(samples["bytes"], header["sizes"]["lfind"])
                self.assertEqual({s["stdout_sha256"] for s in case["sides"]["kern"]["samples"]},
                                 {pair["output"]["sha256"]})
                self.assertEqual(pair["output"]["lines"], case["sides"]["kern"]["output"][1])
                medians.append(statistics.median(samples["ns"])/1e6)
            a, b = medians
            writes = pair["sides"]["before"]["writes"]
            self.assertEqual(writes, pair["sides"]["after"]["writes"])
            self.assertIn(f"| {row['case']} | {a:,.2f} | {b:,.2f} | {a/b:.2f}× | {writes:,} |", table)

    def test_block_search_pairs(self):
        previous = [json.loads(line) for line in (p.ROOT/"bench/blood-bulk.jsonl").read_text().splitlines()]
        report = json.loads((p.ROOT/"bench/task-blocks.json").read_text())
        self.assertFalse(report["scored"])
        self.assertEqual(tuple(report["fixture"]), p.CORPUS)
        self.assertEqual(report["pairs"], 10)
        table = (p.ROOT/"docs/blood.md").read_text()
        for pair, prior, row in zip(report["data"], previous[1:5], self.cases[:4], strict=True):
            self.assertEqual(pair["case"], row["case"])
            self.assertEqual(prior["case"], row["case"])
            sides = pair["sides"]
            medians = []
            for key, header, result in (("before", previous[0], prior), ("after", self.header, row)):
                samples = sides[key]
                self.assertEqual(len(samples["ns"]), report["pairs"])
                self.assertTrue(all(value > 0 for value in samples["ns"]))
                self.assertEqual(samples["binary"], header["binaries"]["lgrep"])
                self.assertEqual(samples["bytes"], header["sizes"]["lgrep"])
                self.assertEqual({s["stdout_sha256"] for s in result["sides"]["kern"]["samples"]},
                                 {pair["output"]["sha256"]})
                medians.append(statistics.median(samples["ns"])/1e6)
            self.assertIn(f"| {row['case']} | {medians[0]:.2f} | {medians[1]:.2f} | "
                          f"{sides['before']['writes']:,} | {sides['after']['writes']:,} |", table)
        # Multiple benchmark runs use the same case names. These samples
        # belong to the original frame build's median table.
        medians_table = table.split("## Median wall time, ms\n", 1)[1].split("\n## ", 1)[0]
        for row in self.cases:
            kern, peer = (row["sides"][name] for name in ("kern", "blood -j1"))
            faster = sum(a["wall_ns"] < b["wall_ns"]
                         for a,b in zip(kern["samples"], peer["samples"], strict=True))
            ratio = kern["median_ms"]/peer["median_ms"]
            lines = [line for line in medians_table.splitlines() if line.startswith(f"| {row['case']} |")]
            self.assertEqual(len(lines), 1)
            self.assertTrue(lines[0].endswith(f"| {ratio:.2f} | {faster}/{self.header['runs']} |"))


if __name__ == "__main__":
    unittest.main()
