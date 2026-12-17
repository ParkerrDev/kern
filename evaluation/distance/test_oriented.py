"""Guard the scheduling study, including the extra cost of verifying its laws."""
from copy import deepcopy
import csv
import json
from pathlib import Path
import unittest

from . import oriented as study, reuse
from .inputs import digest, SRC
from .test_distance import interval


class PairStudy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = json.loads(study.REPORT.read_bytes())
        cls.pairs = json.loads(reuse.REPORT.read_bytes())

    def test_traces_and_binaries(self):
        study.validate(self.record)
        self.assertEqual(len(self.record["blocks"]),64)
        self.assertEqual(len(self.record["builds"]),32)
        self.assertEqual(self.pairs["estimates"],reuse.analyze(self.pairs))
        self.assertEqual(self.pairs["archive"],digest(study.REPORT.read_bytes()))
        with self.assertRaisesRegex(ValueError,"different input"):
            reuse.analyze(self.pairs, archived=False)
        for name in ("evaluation/builds/session.py","evaluation/distance/reuse.py"):
            edited = deepcopy(self.pairs)
            edited["harness"][name] = digest(Path(name).read_bytes())
            with self.assertRaisesRegex(ValueError,"different input"):
                reuse.analyze(edited)
        compiler = json.loads(Path("evaluation/evidence/seq.json").read_bytes())[0]
        self.assertEqual(compiler["compiler_sha256"], self.record["images"]["kern"]["compiler"])
        self.assertEqual(self.pairs["binary"],self.record["images"]["kern"]["binary"])
        self.assertEqual(set(self.record["estimates"]),{"wall_ms","cpu_ms","warm_ms"})

    def test_shared_recurrence(self):
        start = "  proc prepare("
        previous = (SRC/"buffered.kn").read_text().split(start)[1].split("  proc main()")[0].strip()
        current = (SRC/"oriented.kn").read_text().split(start)[1].split("  # Process every")[0].strip()
        self.assertEqual(previous,current)
        self.assertEqual((SRC/"blocks.c").read_text().split("int main(")[0],
                         (SRC/"oriented.c").read_text().split("enum { WORDS")[0])
        folder = Path("bench/rust/src/bin")
        self.assertEqual((folder/"blocks.rs").read_text().split("fn distance(")[0],
                         (folder/"oriented.rs").read_text().split("fn distance(")[0])

    def test_cost(self):
        for lengths in ([], [0], [0,0,1,64,65], [64,65], list(range(0,1025,9))):
            measured = study.work(lengths)
            original = chosen = ties = reversed_pairs = 0
            for i,m in enumerate(lengths):
                for n in lengths[i+1:]:
                    a,b = n*len(range(0,m,64)),m*len(range(0,n,64))
                    original += a
                    chosen += min(a,b)
                    ties += a==b
                    reversed_pairs += a>b
            self.assertEqual(measured,dict(original=original,chosen=chosen,ties=ties,reversed=reversed_pairs,
                                           pairs=len(lengths)*(len(lengths)-1)//2))
            self.assertLessEqual(chosen, original)
        # A one-byte increase can double the stripe count.
        self.assertEqual(study.work([65,64])["chosen"],65)

    def test_table_and_claims(self):
        with Path("docs/levenshtein-oriented.csv").open() as csvfile:
            rows = list(csv.DictReader(csvfile))
        docs = (SRC/"README.md").read_text().split("## Pair direction\n")[1].split("\n## ")[0]
        self.assertEqual(len(rows),18)
        for f in study.FIXTURES:
            words = self.record["fixtures"][f]["words"]
            selected = {r["implementation"]:r for r in rows if int(r["words"])==words}
            self.assertEqual(len(selected),9)
            for key,image in self.record["images"].items():
                row = selected[image["name"]]
                self.assertEqual(int(row["pairs"]),self.record["fixtures"][f]["pairs"])
                self.assertEqual(int(row["source_tokens"]),image["tokens"])
                self.assertEqual(int(row["executable_bytes"]),image["bytes"])
                for group,prefix in (("blocks",""),("builds","warm_build_")):
                    samples = [b["trials"][key] for b in self.record[group]
                               if b["block"]>=0 and (group=="builds" or b["file"]==f)]
                    self.assertEqual(len(samples),30)
                    for k,field in (("ms","wall_ms" if not prefix else "ms"),("cpu","cpu_ms"),("rss","peak_kib")):
                        self.assertEqual(float(row[prefix+field]),sorted(x[k] for x in samples)[14])
            for a,b in study.PAIRS:
                cell = self.record["estimates"]["wall_ms"]["cells"][f"{f} / {a} / {b}"]
                self.assertIn(interval(cell,3),docs)
        for cell in self.pairs["estimates"]["cells"].values():
            self.assertIn(interval(cell,4),docs)

    def test_reject_corrupt_runs(self):
        for issue in ("score","order","trials","extra","solver","source","flags","prior","work","lengths",
                      "different","cpu","wall","output","rebuild","affinity","missing"):
            row = deepcopy(self.record)
            sample = row["blocks"][5]["trials"]["kern"]
            build = row["builds"][7]["trials"]["cWord"]
            image = row["images"]["kern"]
            f = study.FIXTURES[0]
            if issue=="score":
                row["plan"]["scored"] = True
            elif issue=="order":
                row["blocks"].reverse()
            elif issue=="trials":
                row["blocks"][2]["trials"].pop("rustWord")
            elif issue=="extra":
                row["builds"].append(row["builds"][-1])
            elif issue=="solver":
                row["solver"] = "a"*64
            elif issue=="source":
                image["source"] = {}
            elif issue=="flags":
                image["command"].remove("--opt")
            elif issue=="prior":
                row["images"]["rustWordPrior"]["binary"] = "0"*64
            elif issue=="work":
                row["work"][f]["chosen"] = 0
            elif issue=="lengths":
                row["lengths"][f][0] = 0
                row["work"][f] = study.work(row["lengths"][f])
            elif issue=="different":
                build["binary"] = image["binary"]
            elif issue=="cpu":
                sample["cpu"] = -1
            elif issue=="wall":
                sample["ms"] = 0
            elif issue=="output":
                sample["output"] = "a"*64
            elif issue=="rebuild":
                build["output"].pop(f)
            elif issue=="affinity":
                row["build_affinity"] = []
            else:
                row["blocks"].pop()
            with self.subTest(issue=issue), self.assertRaises(ValueError):
                study.validate(row)

    def test_reject_corrupt_sessions(self):
        for issue in ("order","partial","clock","fresh","queries","binary","result","release"):
            report = deepcopy(self.pairs)
            row = report["blocks"][7]["trials"]["session"]
            if issue=="order":
                report["blocks"].reverse()
            elif issue=="partial":
                report["blocks"].pop()
            elif issue=="clock":
                row["pair_ns"] = row["check_ns"]
            elif issue=="fresh":
                row["proof"] = ["hit","hit"]
            elif issue=="queries":
                row["queries"] -= 1
            elif issue=="binary":
                row["image"] = "f"*64
            elif issue=="result":
                row["output"] = "f"*64
            else:
                row["shutdown_ns"] = 0
            with self.subTest(issue=issue), self.assertRaises(ValueError):
                reuse.analyze(report)


class MethodStudy(unittest.TestCase):
    def test_positions_and_carryover(self):
        from collections import Counter
        from itertools import pairwise
        from . import methods

        schedules = list(methods.schedule())
        for session in (1, 2):
            for fixture in methods.LISTS:
                orders = [order for s, f, b, order in schedules
                          if (s, f) == (session, fixture) and b >= 0]
                n = len(methods.KEYS)
                self.assertEqual(len(orders), n * methods.CYCLES)
                for column in zip(*orders, strict=True):
                    self.assertEqual(Counter(column), Counter(methods.KEYS * methods.CYCLES))
                pairs = Counter(p for order in orders for p in pairwise(order))
                self.assertEqual(len(pairs), n * (n - 1))
                self.assertEqual(set(pairs.values()), {methods.CYCLES})

    def test_method_receipts(self):
        from statistics import median
        from . import methods, control

        record = json.loads(methods.REPORT.read_bytes())
        field = json.loads(control.FIELD.read_bytes())
        results = methods.summarize(record, field)
        for size, file in zip(("large", "small"), methods.LISTS, strict=True):
            for method, key in (("myers", "asm64"), ("rows", "asm")):
                sample = [r[4] for r in record["rows"] if r[1] == file and r[2] >= 0 and r[3] == key]
                self.assertEqual(len(sample), methods.ROUNDS)
                self.assertEqual(results[method]["cases"]["asm"][size]["ms"], median(sample))
        for issue in ("missing", "extra", "order", "digest", "timer", "image", "host", "cpu"):
            bad = deepcopy(record)
            rows = bad["rows"]
            if issue == "missing":
                rows.pop(0)
            elif issue == "extra":
                rows.append(None)
            elif issue == "order":
                rows[0], rows[1] = rows[1], rows[0]
            elif issue == "digest":
                rows[-1][-1] = "0" * 64
            elif issue == "timer":
                bad["timer"] = ""
            elif issue == "image":
                bad["images"]["asm64"] = "missing"
            elif issue == "host":
                bad["host"]["risks"].append("observer_shares_target_cpu")
            else:
                bad["cpu"] = -1
            with self.subTest(issue=issue), self.assertRaises(ValueError):
                methods.summarize(bad, field)

    def test_rebuilt_stripes(self):
        import platform
        import random
        import shutil
        import subprocess
        import sys
        import tempfile
        from . import methods

        if sys.platform != "linux" or platform.machine() != "x86_64" or not shutil.which("cc"):
            self.skipTest("the handwritten loop uses the Linux x86-64 ABI")
        driver, kernel = methods.split_sources()
        rng = random.Random("stripe-boundaries-v1")
        lengths = (0, 1, 3, 31, 63, 64, 65, 127, 128, 129, 191, 192, 193, 511, 512, 513, 1023, 1024)
        words = ["".join(rng.choices("abc", k=n)) for n in lengths]
        words.extend(["", words[5], words[-1]])
        rng.shuffle(words)
        wanted = methods.expected(words)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "driver.c").write_text(driver)
            (root / "kernel.c").write_text(kernel)
            subprocess.run(["cc", "-O3", "-c", "driver.c"], cwd=root, check=True)
            for source in ((SRC / "stripe.s").resolve(), root / "kernel.c"):
                with self.subTest(source=source.name):
                    subprocess.run(["cc", "-O3", "driver.o", source, "-o", "test"], cwd=root, check=True)
                    result = subprocess.run([root / "test", *words], capture_output=True, check=True, timeout=20)
                    self.assertEqual(result.stderr, b"")
                    self.assertEqual(result.stdout, wanted)
