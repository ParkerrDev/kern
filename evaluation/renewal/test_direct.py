"""Check every recorded input total, order, source and affected native image."""
from collections import Counter
import csv
from pathlib import Path
import subprocess
import tempfile
import unittest

import tiktoken

from evaluation.arithmetic.run import FILL_NAMES, trials
from evaluation.field.run import digest, sha
from .cases import fresh, inputs
from .direct import BLOCKS, LANGUAGES, STUDIES, batches, distinct, phases, study_program, unused
from .direct_summary import HERE, load


class Direct(unittest.TestCase):
    def test_sessions(self):
        self.sessions("direct", {"water": 6}, (
            "2665bc480f536bd559305077f3e2bf193a472d9355273558a784c73f978f2b66",
            "5374416ce16d64396bfbdb7ff218fd2b6a4ff4f4b4f4fcc7aa6d595ef8a62d9c",
        ))

    def test_updates(self):
        self.sessions("updates", {"collatz": 21, "modpower": 8}, (
            "dec466a0c329307c1ddaaedb1251572564dcf6b77ee63aec252f181cf5a2e096",
            "30247183c894b21eb450414cc61dd4ac0611b3e7dd0bde87967a23ddd08b6034",
        ))
        for task in STUDIES["updates"]:
            excluded = set(inputs(task)) | {s for s, _ in fresh(task)}
            self.assertEqual({s for s, _ in unused(task)},
                             {str(i) for i in range(1, 20001)} - excluded)
            for phase, size in (("Batch", 256), ("Large", 4096)):
                args, _ = distinct(task, 1, phase, 0)
                self.assertEqual(len(set(args)), size)

    def test_accumulate(self):
        self.sessions("accumulate", {"smoothing": 11, "window": 11}, (
            "53983c1562e3ec799556ab41ad85655d4554f1516a5440f0021cbf7328b037d7",
            "17c716b2360af31201e3ca29b2be8ede8824427eeb080541bbd81af2a36932ed",
        ))

    def test_flags(self):
        self.sessions("flags", {"csv_fields": 8, "balanced": 4, "bigrams": 4, "factors": 4, "lis": 4}, (
            "ecab5f10d7b3a7bb900f558d69196df4cb1a3ecb9d848584c1322c8aa9d9e5cf",
            "a7c21312379fb92929d7cf5d0f34184785a309368d394bfecd2f1843cd932b33",
        ))

    def sessions(self, study, savings, pins):
        tasks = STUDIES[study]
        with (HERE / "programs.csv").open() as stream:
            original = {(r["task"], r["language"]): r for r in csv.DictReader(stream)}
        identity = {}
        for session, pin in enumerate(pins, 1):
            self.assertEqual(digest(HERE / f"{study}{session}.json.gz"), pin)
            data = load(session, study)
            self.assertEqual(data["session"], session)
            self.assertEqual(data["host_observation"]["acceptance"], "NOT_RUN")
            for key in ("prior", "metal", "programs", "cpu", "nice", "timer", "gcc", "go",
                        "encoding", "tiktoken", "columns"):
                self.assertEqual(data[key], identity.setdefault(key, data[key]))
            self.assertNotEqual(data["prior"], data["metal"])
            self.assertCountEqual(data["programs"], tasks)
            for task in tasks:
                items = data["programs"][task]
                self.assertCountEqual(items, FILL_NAMES.values())
                for name, item in items.items():
                    lang = LANGUAGES[name.split(".")[1]]
                    ref = original[task, lang]
                    text = study_program(study, task, lang)
                    self.assertEqual(item["source"], sha(text.encode()))
                    if ((study == "accumulate" and task == "smoothing") or
                            (study == "flags" and task in ("csv_fields", "balanced", "bigrams"))):
                        self.assertEqual(item["tokens"], len(tiktoken.get_encoding("o200k_base").encode(text)))
                    else:
                        self.assertEqual(item["source"], ref["source_sha256"])
                        self.assertEqual(item["tokens"], int(ref["o200k_base"]))
                self.assertLess(items["fast.kn"]["tokens"], items["fast.c"]["tokens"])
                self.assertEqual(items["prior.kn"]["bytes"]-items["fast.kn"]["bytes"],
                                 savings.get(task, 3))
            for key, schedule, count in (
                ("runs", trials(session, fill=True, tasks=tasks), 292*len(tasks)),
                ("fresh", batches(session, study), sum(len(phases(study, t)) for t in tasks)*4*(BLOCKS+1)),
            ):
                rows = data[key]
                self.assertEqual(len(rows), count)
                self.assertEqual([(*r[:4], r[-1]) for r in rows],
                                 [(t, p, k, name, y) for t, p, k, name, _, y in schedule])
                self.assertTrue(all(len(r) == 11 and r[4] > 0 for r in rows))
            for task in tasks:
                for phase in phases(study, task):
                    names = [name for t, p, k, name, *_ in data["fresh"]
                             if (t, p) == (task, phase) and k >= 0]
                    for i in range(4):
                        self.assertEqual(Counter(names[i::4]),
                                         {n: BLOCKS//4 for n in FILL_NAMES.values()})

    def test_accumulator_boundaries(self):
        from evaluation.signals.test_signals import samples
        from .direct import full_length

        limit = 2**63-1
        with tempfile.TemporaryDirectory(dir="build") as tmp:
            src, exe = Path(tmp)/"source.kn", Path(tmp)/"image"
            for task, digits, increment in (("window", "99999", 45), ("smoothing", "9999", 27)):
                text = study_program("accumulate", task, "Metal")
                src.write_text(text)
                self.assertEqual(subprocess.check_output(["build/metalfmt", src]), text.encode())
                rows = samples(task) + full_length(task)
                args, values = zip(*rows, strict=True)
                initial = f"var pos = 1; total = {limit-increment};"
                for compiler, runner in (("./metal", []), ("./metal-cross", ["qemu-aarch64-static"])):
                    arch = "aarch64" if runner else "x86_64"
                    for flags in ([], ["--opt"]):
                        for edge in (False, True):
                            src.write_text(text.replace("var pos = 1;", initial) if edge else text)
                            subprocess.run([compiler, "build", src, "--io", "--target", arch,
                                            *flags, "-o", exe], check=True, timeout=10)
                            inputs = [digits] if edge else args
                            result = subprocess.run([*runner, exe, *inputs], capture_output=True,
                                                    check=True, timeout=15)
                            self.assertEqual(result.stdout, f"{limit if edge else sum(values)}\n".encode())
                            bad = [digits, digits] if edge else ["9"*257]
                            trap = subprocess.run([*runner, exe, *bad], capture_output=True, timeout=15)
                            self.assertEqual((trap.returncode, trap.stdout), (2, b""))
                            self.assertIn(b"task failed", trap.stderr)

    def test_images(self):
        version = digest(Path("metal"))
        checked = False
        for study, tasks in STUDIES.items():
            data = load(1, study)
            if version in (data["prior"], data["metal"]):
                self.images(data, study, tasks, version)
                checked = True
        if not checked:
            self.skipTest("requires a measured compiler")

    def images(self, data, study, tasks, version):
        name = "fast.kn" if version == data["metal"] else "prior.kn"
        with tempfile.TemporaryDirectory(dir="build") as tmp:
            src, exe = Path(tmp)/"main.kn", Path(tmp)/"main"
            for task in tasks:
                src.write_text(study_program(study, task, "Metal"))
                for flags in ([], ["--map"]):
                    subprocess.run(["./metal", "build", src, "--io", "--opt", *flags,
                                    "-o", exe], check=True, timeout=10)
                    self.assertEqual(digest(exe), data["programs"][task][name]["artifact"])
