"""Integrity tests for the archive, inference and both static pages."""

from collections import Counter
import copy
import csv
import gzip
import json
from math import comb
from datetime import datetime, timedelta
from pathlib import Path
import tempfile
import unittest
import zipfile

from . import score, startup
from .analysis import cutoff, direction, first_design, fold, holm, paired, sensitivity
from .build import sha
from .cases import cases
from .ports import LANGS
from .run import field_for, schedule
from .catalog import SURVEY, SITE
from .report import RUNS, validate, latest, TASKS, positions


class Statistics(unittest.TestCase):
    def test_exact(self):
        self.assertEqual(cutoff(24, 18), 4)
        self.assertEqual(cutoff(8, 18), -1)
        test = paired([0.5] * 20 + [1.1] * 4, [0.5, 0.5], 18)
        self.assertEqual(test["p"], 2 * sum(comb(24, i) for i in range(5)) / 2**24)
        self.assertEqual(test["interval"], [0.5, 0.5])
        self.assertEqual(
            sensitivity(24, 18), dict(needed=20, power=[0.459877, 0.914925])
        )
        self.assertEqual(
            holm(dict(a=0.03, b=0.01, c=0.011, d=1)), dict(b=0.04, c=0.04, a=0.06, d=1)
        )

    def test_expanded_field(self):
        self.assertEqual(len(LANGS), 84)
        self.assertEqual(cutoff(24, 83), 3)
        self.assertEqual(first_design(83), dict(families=46, needed=35, power=0.804799))
        self.assertTrue(all(sensitivity(n, 83)["power"][0] < 0.8 for n in range(1, 46)))
        self.assertEqual(
            [sensitivity(n, 83)["power"][0] for n in (82, 83)], [0.991759, 0.99024]
        )
        self.assertEqual(
            sensitivity(24, 83), dict(needed=21, power=[0.263862, 0.785738])
        )
        tied = {"Z": [1], "A": [1], "B": [2]}
        self.assertEqual(list(positions(tied).items()), [("A", 1), ("Z", 1), ("B", 3)])

    def test_symmetric_pair_estimate(self):
        from .analysis import log_median
        values = [0.2] * 12 + [5] * 12
        self.assertEqual(log_median(values), 1)
        self.assertEqual(paired(values, [1, 1], 83)["ratio"], 2.6)
        self.assertAlmostEqual(log_median([0.5, 4]) * log_median([2, 0.25]), 1)

    def test_guardrails(self):
        for values in ([1] * 24, [0.8] * 12 + [1.2] * 12):
            result = paired(values, [1, 1], 18)
            self.assertEqual(result["p"], 1)
            self.assertEqual(direction(dict(**result, adjusted=1)), "uncertain")
        result = paired([0.8] * 24, [0.8, 1.01], 18)
        result["adjusted"] = 0.001
        self.assertEqual(direction(result), "uncertain")
        result["sessions"] = [0.8, 0.9]
        self.assertEqual(direction(result), "lower")
        result["interval"] = [0.8, 1]
        self.assertEqual(direction(result), "uncertain")


class Index(unittest.TestCase):
    def test_weights_and_scale(self):
        c = [2] * 6
        self.assertEqual(score.program(c, c), [50] * 4)
        self.assertAlmostEqual(
            score.program([1] * 6, c)[0] + score.program([4] * 6, c)[0], 100
        )
        for i, costs in enumerate(
            ([1, 1, 2, 2, 2, 2], [2, 2, 1, 2, 2, 2], [2, 2, 2, 1, 1, 1]), 1
        ):
            points = score.program(costs, c)
            self.assertAlmostEqual(points[i], 200 / 3)
            self.assertAlmostEqual(points[0], (200 / 3 + 100) / 3)
            self.assertEqual(points[1:].count(50), 2)
        for missing in (None, 0, -1, float("inf"), float("nan")):
            self.assertIsNone(score.program([missing, *c[1:]], c))
            self.assertIsNone(score.program(c, [*c[1:], missing]))

    def test_field_and_omissions(self):
        tasks = {t: {"C": [2] * 6, "A": [2] * 6} for t in TASKS}
        group = next(iter(score.FAMILIES.values()))
        for task in group:
            tasks[task]["A"] = [1] * 6
        data = score.index(tasks)
        self.assertEqual(data["overall"]["A"], [round(50 + (200 / 3 - 50) / 24, 2)] * 4)
        self.assertEqual(data["rankRange"], {"A": [1, 1], "C": [1, 2]})
        for row in tasks.values():
            row["B"] = [0.01] * 6
        self.assertEqual(score.index(tasks)["overall"]["A"], data["overall"]["A"])
        tasks[group[0]]["B"][2] = None
        incomplete = score.index(tasks)
        self.assertIsNone(incomplete["overall"]["B"])
        self.assertEqual(incomplete["rankRange"], data["rankRange"])
        self.assertEqual(score.cells(incomplete, "B"), [None] * 6)
        del tasks[group[0]]
        with self.assertRaises(ValueError):
            score.index(tasks)

    def test_ties(self):
        scores = {"C": [50], "Z": [50.106], "A": [50.111], "B": None}
        self.assertEqual(
            list(score.positions(scores).items()),
            [("A", 1), ("Z", 1), ("C", 3), ("B", None)],
        )


class Design(unittest.TestCase):
    def test_tail_calls_and_allocations_count_as_kernel_source(self):
        from .functional import kernels
        from .ports import kernel, source

        for lang in ("Alien", "Gig"):
            text = source(lang)
            chunks = kernels(lang)
            self.assertEqual(list(chunks), list(TASKS))
            for i, task in enumerate(TASKS):
                self.assertEqual(chunks[task], kernel(lang, task, i))
                self.assertEqual(text.count(chunks[task]), 1)
            gig = lang == "Gig"
            for detail in (("tail return q", ".alloc(", ".free(") if gig else ("(i64-vec-make", "(put ")):
                self.assertGreater(text.count(detail), 0)
                self.assertEqual(text.count(detail), sum(code.count(detail) for code in chunks.values()))

    def test_fire_kernels_hold_their_loops_and_tables(self):
        from .fire import kernels
        from .ports import kernel, source

        text = source("Fire")
        chunks = kernels()
        self.assertEqual(list(chunks), list(TASKS))
        for i, task in enumerate(TASKS):
            self.assertEqual(chunks[task], kernel("Fire", task, i))
            self.assertEqual(text.count(chunks[task]), 1)
            self.assertEqual(chunks[task].count(":= table();"), chunks[task].count("sys_free("))
        self.assertGreater(text.count("sys_free("), 0)

    def test_omega_and_koru_kernels_appear_once(self):
        from . import koru, omega
        from .ports import kernel, source
        from .toolchains import files

        for lang, chunks, table in (
            ("Omega", omega.kernels(), "vtable = new long 257 0"),
            ("Koru", koru.kernels(), "clear(i: 0)"),
        ):
            text = source(lang)
            self.assertEqual(list(chunks), list(TASKS))
            for i, task in enumerate(TASKS):
                with self.subTest(lang=lang, task=task):
                    self.assertEqual(chunks[task], kernel(lang, task, i))
                    self.assertEqual(text.count(chunks[task]), 1)
                    self.assertLessEqual(chunks[task].count(table), 1)
            self.assertGreater(text.count(table), 0)
        # The Zig facet that reads arguments counts with the Koru program and builds beside it.
        self.assertEqual(files("Koru"), {"Suite.k": koru.source(), "Suite.kz": koru.FACET})
        self.assertTrue(source("Koru").endswith(koru.FACET))
        notes = (Path(__file__).parent / "edition5.md").read_text()
        for pin in (omega.ARCHIVE, omega.COMMIT, koru.COMMIT, koru.TARGET, koru.ZIG, koru.VERSION):
            self.assertIn(pin, notes)

    def test_metal_short_port(self):
        """Edition 8 measures short procedures. Earlier editions keep the port they measured."""
        import subprocess

        from . import build, emit, short
        from .ports import kernel, source
        from .run import PEAK, protocol
        from .toolchains import files, plan

        text = source("Metal")
        self.assertEqual(text, short.source())
        self.assertEqual(files("Metal"), {"Suite.kn": text})
        self.assertEqual(list(short.kernels()), list(TASKS))
        for i, task in enumerate(TASKS):
            with self.subTest(task=task):
                row = kernel("Metal", task, i)
                self.assertTrue(row.startswith(f"q{i}(a) "))
                self.assertNotIn("\n", row)
                self.assertEqual(text.count("    " + row + "\n"), 1)
        self.assertEqual(text.count("write(1, out, 0, o);"), 2)
        self.assertEqual(plan("Metal")["build"], build.plan("Metal")["build"])
        for edition in range(1, 8):
            self.assertEqual(plan("Metal", edition), build.plan("Metal"))
            self.assertEqual(files("Metal", edition), {"Suite.kn": emit.source("Metal")})
            self.assertFalse({"short.py", PEAK.name, "edition8.md"} & set(protocol(edition)["scripts"]))
            self.assertNotIn("memory", protocol(edition))
        self.assertEqual(plan("Metal", 8), plan("Metal"))
        self.assertLessEqual({"short.py", PEAK.name, "edition8.md"}, set(protocol(8)["scripts"]))
        formatter = Path("build/metalfmt")
        if formatter.exists():
            with tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / "Suite.kn"
                path.write_text(text)
                check = subprocess.run([formatter.resolve(), "--check", path], capture_output=True)
                self.assertEqual(check.returncode, 0, check.stderr)

    def test_division_never_sees_a_negative_operand(self):
        """Fire words are unsigned, so division must agree with signed division."""
        import ast
        from copy import deepcopy
        from .cases import NUMERIC
        from .emit import body

        class Watch(ast.NodeTransformer):
            def visit_BinOp(self, node):
                self.generic_visit(node)
                if not isinstance(node.op, (ast.Mod, ast.FloorDiv)):
                    return node
                name = "mod" if isinstance(node.op, ast.Mod) else "div"
                return ast.Call(ast.Name(name, ast.Load()), [node.left, node.right], [])

            def visit_AugAssign(self, node):
                value = ast.BinOp(deepcopy(node.target), node.op, node.value)
                value.left.ctx = ast.Load()
                return self.visit(ast.Assign([node.target], value))

        seen = []

        def operands(a, b):
            seen.append(None)
            self.assertGreaterEqual(a, 0)
            self.assertGreater(b, 0)

        def div(a, b):
            operands(a, b)
            return a // b

        def mod(a, b):
            operands(a, b)
            return a % b

        for task in TASKS:
            func = ast.parse(f"def run({'n' if task in NUMERIC else 's'}): pass")
            func.body[0].body = [Watch().visit(s) for s in deepcopy(body(task))]
            space = {"div": div, "mod": mod}
            exec(compile(ast.fix_missing_locations(func), task, "exec"), space)
            for value, wanted in cases(task):
                with self.subTest(task=task, value=value):
                    arg = int(value) if task in NUMERIC else value.encode()
                    self.assertEqual(space["run"](arg), int(wanted))
        self.assertGreater(len(seen), 100000)

    def test_full_runner_restores_monitor_cpus(self):
        from unittest.mock import patch
        from . import local

        with (patch.object(local.os, "sched_getaffinity", return_value={2, 3}, create=True),
              patch.object(local.os, "sched_setaffinity", create=True) as restore,
              patch.object(local, "collect") as run):
            local.full_run(None, 2, "test", {})
            run.assert_called_once_with(None, 2, "test", {})
            restore.assert_called_once_with(0, {2, 3})

    def test_refresh_collects_companions_before_import(self):
        import sys
        from unittest.mock import patch
        from . import refresh

        with (patch.object(sys, "argv", ["refresh", "--cpu", "2"]),
              patch.object(refresh.subprocess, "check_output", return_value="a" * 40),
              patch.object(refresh.subprocess, "run") as run):
            refresh.main()
        calls = [call.args[0] for call in run.call_args_list]
        self.assertEqual([cmd[2] for cmd in calls if cmd[1] == "-m"],
                         ["evaluation.matched." + name for name in
                          ("run", "startup", "correctness", "volume", "kit", "report")])
        self.assertEqual(calls[-1], ["make", "site"])
        self.assertTrue(all(call.kwargs.get("check") for call in run.call_args_list))

    def test_balanced_sessions_and_identical_fixture_pairs(self):
        frame = {task: Counter(cases(task) * 4) for task in TASKS}
        cells = {}
        for session, task, block, order, args, wanted in schedule():
            self.assertCountEqual(order, LANGS.keys())
            self.assertEqual(args[0], str(list(TASKS).index(task)))
            answers = map(int, wanted.splitlines())
            self.assertEqual(Counter(zip(args[1:], answers, strict=True)), frame[task])
            blocks = cells.setdefault((session, task), {})
            self.assertNotIn(block, blocks)
            blocks[block] = order
        self.assertEqual(set(cells), {(s, t) for s in (1, 2) for t in TASKS})
        for blocks in cells.values():
            self.assertEqual(list(blocks), [-1, 0, 1, 2, 3])
            self.assertEqual(blocks[0], blocks[1][::-1])
            self.assertEqual(blocks[2], blocks[3][::-1])


class Publication(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data, cls.history = latest(reversed(sorted(RUNS.glob("*.json.gz"))))

    def test_status_and_research_use_the_current_receipts(self):
        from .pages import read_script
        from .research import inventory, render

        field = read_script("race-data.js")["field"]
        payload = read_script("matched-data.js")
        revision = self.data["revision"][:8]
        for filename in ("status.html", "research.html"):
            status = filename == "status.html"
            page = (SITE / filename).read_text()
            self.assertEqual(render(page, payload, status=status), page)
            self.assertIn(revision, page)
            self.assertIn(f"{payload['measured']:,} timed launches", page)
            if status:
                self.assertIn(inventory(), page)
            else:
                for size in ("large", "small"):
                    for value in field["control"][size]["ms"].values():
                        self.assertIn(f"{value:.2f}", page)
                self.assertIn(f"{field['control']['large']['cells']:,}", page)
                self.assertIn(f"{field['control']['large']['blocks']:,}", page)

                from html import escape
                self.assertIn("leaderboard.html?scenario=omit_memory#stability", page)
                for name in LANGS:
                    cost = payload["tasks"]["edit"][name]
                    self.assertIn(
                        f'<th scope="row">{escape(name)}</th><td>{cost[0]:.3f}</td>'
                        f'<td>{cost[1]:.3f}</td><td>{cost[3]:,.0f}</td>',
                        page,
                    )
        home = (SITE / "index.html").read_text()
        self.assertIn('id="race-toggle"', home)
        self.assertIn('href="research.html#assembly"', home)
        self.assertNotIn('class="control-grid"', home)
        self.assertNotIn("Why the gap with assembly?", home)

    def test_clamp_replay(self):
        from bench.clamp_study import load, validate
        from .pages import read_script

        report = load()
        site = read_script("data.js")
        self.assertEqual(site["clampStudy"]["revision"], report["revision"])
        self.assertEqual(site["metrics"]["Kern"]["bytes"], report["results"]["Kern"]["elf_bytes"])
        for field in ("build_ms", "run_us", "rss_at_output_kib"):
            short = copy.deepcopy(report)
            short["results"]["Kern"][field].pop()
            with self.assertRaises(ValueError):
                validate(short)
        del report["results"]["Kern"]
        with self.assertRaises(ValueError):
            validate(report)

    def test_incomplete_or_corrupt(self):
        host = {**self.data["host"], "risks": ["observer_shares_target_cpu"]}
        with self.assertRaises(ValueError):
            validate({**self.data, "host": host})
        for field, value in ((-1, "0" * 64), (4, 0), (5, 0), (6, 0), (3, "extra"), (2, 0)):
            with self.subTest(field=field):
                row = self.data["rows"][0].copy()
                row[field] = value
                with self.assertRaises(ValueError):
                    validate({**self.data, "rows": [row, *self.data["rows"][1:]]})
        with self.assertRaises(ValueError):
            validate({**self.data, "rows": self.data["rows"][:-1]})
        entries = copy.deepcopy(self.data["entries"])
        entries["C"]["sources"]["Suite.c"] = "f" * 64
        with self.assertRaises(ValueError):
            validate({**self.data, "entries": entries})

    def test_latest_by_finish_and_validate_older_runs(self):
        previous = next(iter(self.history))
        finish = datetime.fromisoformat(self.data["finished"]) + timedelta(seconds=1)
        updated = {**self.data, "finished": finish.isoformat()}
        with tempfile.TemporaryDirectory() as folder:
            new = Path(folder) / validate(updated)
            new.write_bytes(gzip.compress(json.dumps(updated).encode()))
            chosen, history = latest([new, RUNS / previous])
            self.assertEqual(list(history), [new.name, previous])
            self.assertEqual(chosen["finished"], finish.isoformat())
            old = Path(folder) / previous
            old.write_bytes(
                gzip.compress(json.dumps({**self.data, "rows": []}).encode())
            )
            with self.assertRaises(ValueError):
                latest([new, old])

    def test_editions(self):
        older = [name for name, item in self.history.items() if item["edition"] == 1]
        self.assertTrue(older)
        self.assertEqual(self.history[older[0]]["implementations"], 19)
        self.assertEqual(self.data["protocol"]["edition"], 8)
        self.assertEqual({(v["edition"], v["implementations"]) for v in self.history.values()},
                         {(1, 19), (2, 42), (3, 44), (4, 45), (5, 47), (6, 83), (7, 84), (8, 84)})
        entries = self.data["entries"]
        self.assertEqual(entries["Blood (bawk)"]["sources"], entries["AWK"]["sources"])
        self.assertIn("release-fast", entries["ZeroLang"]["build"])
        for lang, version in [("ZeroLang", "zero 0.10"), ("Blood (bawk)", "Blood"),
                              ("Alien", "interpreted"), ("Gig", "0.2"),
                              ("Fire", "Fire 0.0.3.2"), ("Omega", "Omega dbc6fed8c"),
                              ("Koru", "Koru 0.1.7"), ("Hale", "Hale 0.49.0"),
                              ("Omega (CathedralOS)", "Omega 0.1.0")]:
            with self.subTest(lang=lang):
                bad = {**entries, lang: {**entries[lang], "version": version}}
                with self.assertRaises(ValueError):
                    validate({**self.data, "entries": bad})

    def test_raw(self):
        name = next(iter(self.history))
        raw = (RUNS / name).read_bytes()
        self.assertEqual(sha(raw), self.history[name]["sha256"])
        self.assertEqual(len(json.loads(gzip.decompress(raw))["rows"]), 84 * 96 * 2 * 5)
        rows = self.data["rows"]
        original = fold(rows)
        altered = [[*r[:4], 10**15, *r[5:]] if r[2] < 0 else r for r in rows]
        self.assertEqual(fold(altered), original)
        index = len(LANGS)
        altered[index] = altered[index].copy()
        altered[index][6] = 0
        self.assertIsNone(fold(altered)["overall"][altered[index][3]][2])
        self.assertEqual(len(original["families"]), 24)
        self.assertEqual(set(original["tasks"]), set(TASKS))
        self.assertEqual(len(original["tests"]), 83)

    def test_artifacts(self):
        with zipfile.ZipFile(SITE / "matched-sources.zip") as files:
            for lang, ext in LANGS.items():
                for path, digest in self.data["entries"][lang]["sources"].items():
                    self.assertEqual(sha(files.read(ext + "/" + path)), digest)
        report = json.loads(
            (SITE / "matched-data.js").read_text().split(" = ", 1)[1].rstrip(";\n")
        )
        self.assertTrue(set(SURVEY) <= report["groups"].keys())
        self.assertEqual(report["measured"] * report["batch"], 84 * 96 * 2 * 4 * 160)
        self.assertEqual(report["history"], self.history)
        for i, encoding in enumerate(report["encodings"]):
            with self.subTest(encoding=encoding):
                self.assertLessEqual(
                    report["complete"]["Metal"][i], report["complete"]["C"][i]
                )
                for costs in report["tasks"].values():
                    self.assertLessEqual(costs["Metal"][3 + i], costs["C"][3 + i])
        self.assertEqual(report["elapsedRanks"], positions(report["overall"]))
        self.assertEqual(report["index"]["overall"]["C"], [50] * 4)
        self.assertEqual(report["ranks"], score.positions(report["index"]["overall"]))
        self.assertEqual(report["index"]["version"], score.VERSION)
        with (SITE / "matched-overall.csv").open() as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual([row["implementation"] for row in rows], list(report["ranks"]))
        self.assertEqual(set(report["ranks"]), set(LANGS))
        for row in rows:
            self.assertNotIn(None, row)
            self.assertNotIn(None, row.values())
            name = row["implementation"]
            self.assertEqual(int(row["rank"]), report["ranks"][name])
            self.assertEqual(int(row["elapsed_rank"]), report["elapsedRanks"][name])
            self.assertEqual(
                [float(row[key]) for key in score.HEADERS],
                score.cells(report["index"], name),
            )
            self.assertEqual(row["version"], report["versions"][name])
            if report["startup"]:
                self.assertEqual(
                    float(row["startup_ms"]), report["startup"]["ms"][name]
                )
            self.assertEqual(float(row["elapsed_ms"]), report["overall"][name][0])
            if name == "C":
                self.assertEqual(row["direction"], "baseline")
                self.assertEqual(row["holm_p"], "")
            else:
                result = report["tests"][name]
                self.assertEqual(row["direction"], result["direction"])
                self.assertEqual(float(row["holm_p"]), result["adjusted"])
        for filename in ("leaderboard.html", "index.html"):
            page = (SITE / filename).read_text()
            self.assertIn("96 programs. 84 implementations.", page.replace("<span>", "").replace("</span>", ""))
            self.assertIn(
                "matched-data.js?v="
                + sha((SITE / "matched-data.js").read_bytes())[:12],
                page,
            )

    def test_exploratory_pairs(self):
        from itertools import combinations
        from statistics import median
        from math import exp, log

        pairs = json.loads(
            (SITE / "matched-pairs.js").read_text().split(" = ", 1)[1].rstrip(";\n")
        )
        self.assertEqual(
            [(a, b) for a, b, _ in pairs], list(combinations(sorted(LANGS), 2))
        )
        table = fold(self.data["rows"])
        adjusted = holm({(a, b): test["p"] for a, b, test in pairs})
        for a, b, test in pairs:
            ratios = [f[a][0] / f[b][0] for f in table["families"].values()]
            self.assertAlmostEqual(test["ratio"] / exp(median(map(log, ratios))), 1)
            self.assertAlmostEqual(test["reverse"] * test["ratio"], 1)
            self.assertAlmostEqual(test["adjusted"], adjusted[a, b])
            self.assertEqual(test["direction"], direction(test))

    def test_local_kit(self):
        from unittest.mock import patch

        from .installer import install
        from .kit import sources

        installer = (SITE / "bench.py").read_text()
        for name in ("bench-kit.zip", "bench-linux.zip"):
            raw = (SITE / name).read_bytes()
            self.assertIn(sha(raw), installer)
            with tempfile.TemporaryDirectory() as root:
                with patch("subprocess.check_output", return_value=raw + b"x"):
                    with self.assertRaisesRegex(SystemExit, "Checksum"):
                        install(root, name, sha(raw))
                self.assertFalse(list(Path(root).iterdir()))
        with zipfile.ZipFile(SITE / "bench-kit.zip") as kit:
            for path, content in sources():
                self.assertEqual(kit.read(path), content)
        with zipfile.ZipFile(SITE / "bench-linux.zip") as kit:
            native = json.loads(kit.read("native/manifest.json"))
            self.assertEqual(
                set(native["entries"]),
                {"Metal", "C", "ZeroLang", "Go", "Blood (bawk)", "Alien", "Gig", "Fire", "Omega"},
            )
            self.assertEqual(native["revision"], self.data["revision"])
            self.assertEqual(native["entries"]["Metal"], self.data["entries"]["Metal"])
            self.assertEqual(sha(kit.read("native/peak")), self.data["peak"])
            self.assertEqual(native["peak"], self.data["peak"])
            self.assertNotIn(b"/home/", kit.read("native/peak"))
            for lang, info in native["entries"].items():
                self.assertEqual(sha(kit.read("native/" + LANGS[lang])), info["tool"])
                self.assertEqual(info["sources"], self.data["entries"][lang]["sources"])

            for lang in ("Alien", "Gig", "Fire", "Omega"):
                ext = LANGS[lang]
                self.assertNotIn(b"/home/", kit.read("native/" + ext))
                self.assertIn(b"Copyright", kit.read(f"native/licenses/{ext}.txt"))
            for lang in ("Alien", "Fire", "Omega"):
                self.assertEqual(native["entries"][lang], self.data["entries"][lang])
            gig = native["entries"]["Gig"]
            published = self.data["entries"]["Gig"]
            self.assertEqual(gig.get("unstripped"), published.get("unstripped", published["tool"]))

    def test_native_kit_rejects_unrelated_artifact(self):
        from .kit import native_kit

        raw = (SITE / "bench-linux.zip").read_bytes()
        for lang in ("Alien", "Gig", "Fire", "Omega"):
            entries = copy.deepcopy(self.data["entries"])
            entries[lang].update(tool="a" * 64, artifact="a" * 64)
            with self.subTest(lang=lang), self.assertRaisesRegex(ValueError, lang):
                native_kit(raw, {**self.data, "entries": entries})

    def test_native_cpu_requirements(self):
        from .local import bundled_names

        baseline = ["C", "Metal", "Go", "ZeroLang", "Alien", "Omega"]
        for libc, fire in (((), []), ((2, 33), []), ((2, 34), ["Fire"]), ((2, 43), ["Fire"])):
            with self.subTest(glibc=libc):
                names = baseline + fire
                self.assertEqual(bundled_names([], libc), names)
                self.assertEqual(bundled_names(["avx"], libc), names + ["Gig"])
                self.assertEqual(bundled_names(["avx", "avx2"], libc),
                                 names + ["Gig", "Blood (bawk)"])

    def test_local_scores_equal_public_scores_for_same_rows(self):
        from contextlib import redirect_stdout
        from io import StringIO

        from .local import summarize

        names = ("C", "Go", "Metal", "ZeroLang", "Blood (bawk)", "Alien", "Gig", "Fire", "Omega")
        tools = {n: (self.data["entries"][n], []) for n in names}
        rows = [r for r in self.data["rows"] if r[3] in tools]
        with tempfile.TemporaryDirectory() as folder, redirect_stdout(StringIO()):
            launches = {n: 1.0 for n in names}
            summarize(Path(folder), rows, tools, launches)
            local = json.loads((Path(folder) / "results.json").read_text())
            with (Path(folder) / "overall.csv").open() as stream:
                csv_rows = list(csv.DictReader(stream))
        with (SITE / "matched-overall.csv").open() as stream:
            public = [r for r in csv.DictReader(stream) if r["implementation"] in names]
        self.assertEqual(len(csv_rows), len(names))
        for a, b in zip(csv_rows, public, strict=True):
            for key in ["implementation", "version", *score.COLUMNS]:
                self.assertEqual(a[key], b[key])
        self.assertEqual(local["startup_ms"], launches)
        self.assertTrue(all(float(r["startup_ms"]) == 1 for r in csv_rows))
        self.assertEqual(set(local["complete"]), set(names))
        self.assertEqual(local["ranks"], score.positions(local["index"]["overall"]))

    def test_startup(self):
        from .report import STARTUP

        for probe in STARTUP.glob("*.json.gz"):
            batch = json.loads(gzip.decompress((RUNS / probe.name).read_bytes()))
            digest = self.history[probe.name]["sha256"]
            raw = probe.read_bytes()
            values = startup.validate(raw, batch, digest)
            with self.assertRaises(ValueError):
                startup.validate(raw, batch, "0" * 64)
            corrupted = json.loads(gzip.decompress(raw))
            corrupted["host"]["risks"].append("observer_shares_target_cpu")
            with self.assertRaises(ValueError):
                startup.validate(gzip.compress(json.dumps(corrupted).encode()), batch, digest)
            rows = corrupted["rows"]
            field = field_for(batch["protocol"]["edition"])
            self.assertEqual(len(rows), len(field) * 2 * 21)
            self.assertEqual(set(values["ms"]), set(field))
            for session in (1, 2):
                blocks = [
                    [r[2] for r in rows if r[:2] == [session, i]] for i in range(20)
                ]
                for i in range(0, 20, 2):
                    self.assertEqual(blocks[i], blocks[i + 1][::-1])
            with self.assertRaises(ValueError):
                startup.summarize(rows[:-1], field, field)
            with self.assertRaises(ValueError):
                startup.summarize([rows[1], rows[0], *rows[2:]], field, field)
            rows[0][3] *= 10000
            self.assertEqual(startup.summarize(rows, field, field), values["ms"])
            rows[0][-1] = "0" * 64
            with self.assertRaises(ValueError):
                startup.summarize(rows, field, field)

    def test_navigation(self):
        import re

        page = (SITE / "leaderboard.html").read_text()
        ids = re.findall(r'\bid="([^"]+)"', page)
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(
            re.findall(r'<section id="([^"]+)"', page), ["matched", "pareto", "compare"]
        )
        self.assertIn("curl -fsSL https://metal-lang.org/bench.py | python3 -I -", page)
        self.assertNotIn("leaderboard-data.js", page)
        self.assertIn(
            "picker.js?v=" + sha((SITE / "picker.js").read_bytes())[:12], page
        )
        self.assertIn('aria-controls="search-results"', page)
        self.assertEqual(
            set(re.findall(r'<select id="([^"]+)" data-language-picker', page)),
            {"inspect", "a", "b"},
        )
        self.assertIn("index-archive.html#directory", page)
        self.assertIn('id="programs"', (SITE / "index-archive.html").read_text())


class CompanionChecks(unittest.TestCase):
    def test_volume_plan(self):
        from . import volume
        from .analysis import FAMILIES

        tasks = volume.panel()
        self.assertEqual(Counter(TASKS[t] for t in tasks), Counter(FAMILIES.keys()))
        blocks = {}
        for session, task, block, name, size in volume.plan(volume.LANGS):
            blocks.setdefault((session, task, block), []).append((name, size))
        self.assertEqual(len(blocks), 2 * len(tasks) * 3)
        for (s, t, b), order in blocks.items():
            self.assertEqual(len(order), 2 * len(volume.LANGS))
            for (a, x), (c, y) in zip(order[::2], order[1::2], strict=True):
                self.assertEqual(a, c)
                self.assertEqual({x, y}, set(volume.SIZES))
            if b == 0:
                self.assertEqual(order[::-1], blocks[s, t, 1])

    def test_reversal_swaps_size_order_for_any_field(self):
        from . import volume

        for count in range(2, 8):
            field = [f"L{i}" for i in range(count)]
            first = {}
            for session, task, block, name, size in volume.plan(field, field):
                if block >= 0:
                    first.setdefault((session, task, block, name), size)
            for (session, task, block, name), size in first.items():
                if block == 0:
                    with self.subTest(count=count, name=name):
                        self.assertNotEqual(size, first[session, task, 1, name])

    def test_batch_estimator(self):
        from . import volume

        names = ["C", "Metal"]
        rows = []
        for s, task, b, name, size in volume.plan(names):
            digest = sha(volume.fixture(s, task, b, size)[1])
            time = (1000 if b < 0 else s + b) * size * 1000
            rows.append([s, task, b, name, size, time, 1, 1, 0, 0, 0, digest])
        self.assertEqual(volume.summarize(rows, names), {"C": [2, 2], "Metal": [2, 2]})
        for bad in (rows[1:], rows + rows[:1], rows[::-1]):
            with self.assertRaises(ValueError):
                volume.summarize(bad, names)
        for i, value in ((4, 80), (5, 0), (6, -1), (7, False), (-1, "bad")):
            bad = rows[0].copy()
            bad[i] = value
            with self.assertRaises(ValueError):
                volume.summarize([bad, *rows[1:]], names)

    def test_extra_inputs(self):
        from . import correctness

        for task in TASKS:
            published = cases(task)
            inputs, _ = correctness.examples(task)
            self.assertTrue(inputs)
            self.assertEqual(len(set(inputs)), len(inputs))
            self.assertFalse(set(inputs).intersection(s for s, _ in published))
            self.assertEqual(published, cases(task))
        for path in (SITE / "matched-checks").glob("*.json.gz"):
            batch = (RUNS / path.name).read_bytes()
            content = json.loads(gzip.decompress(batch))
            raw = path.read_bytes()
            proof = correctness.validate(raw, content, sha(batch))
            self.assertEqual(proof["outputs"], proof["inputs"] * len(content["entries"]))
            with self.assertRaises(ValueError):
                correctness.validate(raw, content, "incorrect")
            record = json.loads(gzip.decompress(raw))
            record["checks"]["partition"]["results"].pop("C")
            with self.assertRaises(ValueError):
                correctness.validate(gzip.compress(json.dumps(record).encode()), content, sha(batch))

    def test_batch_archives(self):
        from . import volume
        from .report import VOLUME

        for path in VOLUME.glob("*.json.gz"):
            batch = (RUNS / path.name).read_bytes()
            content = json.loads(gzip.decompress(batch))
            raw = path.read_bytes()
            study = volume.validate(raw, content, sha(batch))
            self.assertEqual(study["timed"], 2 * 24 * 2 * 2 * len(content["entries"]))
            self.assertEqual(set(study["costs"]), set(content["entries"]))
            self.assertEqual(volume.spreadsheet(study["costs"]),
                             path.with_suffix("").with_suffix(".csv").read_bytes())
            info = json.loads(gzip.decompress(raw))
            for field, value in (("archive", "incorrect"), ("monitor", []),
                                 ("monitor", [info["cpu"]]), ("nice", info["nice"] + 1)):
                bad = gzip.compress(json.dumps({**info, field: value}).encode())
                with self.subTest(field=field), self.assertRaises(ValueError):
                    volume.validate(bad, content, sha(batch))
            info["host"]["risks"].append("observer_shares_target_cpu")
            with self.assertRaises(ValueError):
                volume.validate(gzip.compress(json.dumps(info).encode()), content, sha(batch))

    def test_batch_note_tracks_order(self):
        from .pages import batch_note

        self.assertEqual(batch_note({}), "")
        panel = dict(panel=["a", "b"], sizes=[160, 1280], costs={"C": [4, 2], "Metal": [3, 3]})
        data = {"volume": panel}
        self.assertIn("Metal had the lower median", batch_note(data))
        self.assertIn("C did at 1,280", batch_note(data))
        panel["costs"]["C"] = [1, 4]
        self.assertIn("C had the lower median", batch_note(data))
        panel["costs"]["C"] = [1, 3]
        self.assertEqual(batch_note(data), "")
        panel["costs"]["C"] = [1, 2]
        self.assertEqual(batch_note(data), "")
