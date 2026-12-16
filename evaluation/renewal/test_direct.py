"""Check every recorded input total, order, source and affected native image."""
from collections import Counter
import csv
from pathlib import Path
import subprocess
import tempfile
import unittest

from evaluation.arithmetic.run import FILL_NAMES, trials
from evaluation.field.run import digest, sha
from .cases import program
from .direct import BLOCKS, LANGUAGES, TASKS, batches
from .direct_summary import HERE, load


class Direct(unittest.TestCase):
    def test_sessions(self):
        with (HERE / "programs.csv").open() as stream:
            original = {(r["task"], r["language"]): r for r in csv.DictReader(stream)}
        identity = {}
        for session, pin in enumerate(("2665bc480f536bd559305077f3e2bf193a472d9355273558a784c73f978f2b66", "5374416ce16d64396bfbdb7ff218fd2b6a4ff4f4b4f4fcc7aa6d595ef8a62d9c"), 1):
            self.assertEqual(digest(HERE / f"direct{session}.json.gz"), pin)
            data = load(session)
            self.assertEqual(data["session"], session)
            self.assertEqual(data["host_observation"]["acceptance"], "NOT_RUN")
            for key in ("prior", "metal", "programs", "cpu", "nice", "timer", "gcc", "go",
                        "encoding", "tiktoken", "columns"):
                self.assertEqual(data[key], identity.setdefault(key, data[key]))
            self.assertNotEqual(data["prior"], data["metal"])
            self.assertCountEqual(data["programs"], TASKS)
            for task in TASKS:
                items = data["programs"][task]
                self.assertCountEqual(items, FILL_NAMES.values())
                for name, item in items.items():
                    lang = LANGUAGES[name.split(".")[1]]
                    ref = original[task, lang]
                    self.assertEqual(item["source"], ref["source_sha256"])
                    self.assertEqual(item["source"], sha(program(task, lang).encode()))
                    self.assertEqual(item["tokens"], int(ref["o200k_base"]))
                self.assertLess(items["fast.kn"]["tokens"], items["fast.c"]["tokens"])
                self.assertEqual(items["prior.kn"]["bytes"]-items["fast.kn"]["bytes"],
                                 6 if task == "water" else 3)
            for key, schedule, count in (
                ("runs", trials(session, fill=True, tasks=TASKS), 292),
                ("fresh", batches(session), 2*4*(BLOCKS+1)),
            ):
                rows = data[key]
                self.assertEqual(len(rows), count*len(TASKS))
                self.assertEqual([(*r[:4], r[-1]) for r in rows],
                                 [(t, p, k, name, y) for t, p, k, name, _, y in schedule])
                self.assertTrue(all(len(r) == 11 and r[4] > 0 for r in rows))
            for task in TASKS:
                for phase in ("Batch", "Large"):
                    names = [name for t, p, k, name, *_ in data["fresh"]
                             if (t, p) == (task, phase) and k >= 0]
                    for i in range(4):
                        self.assertEqual(Counter(names[i::4]),
                                         {n: BLOCKS//4 for n in FILL_NAMES.values()})

    def test_images(self):
        data = load(1)
        version = digest(Path("metal"))
        if version not in (data["prior"], data["metal"]):
            self.skipTest("requires either measured compiler")
        name = "fast.kn" if version == data["metal"] else "prior.kn"
        with tempfile.TemporaryDirectory(dir="build") as tmp:
            src, exe = Path(tmp)/"main.kn", Path(tmp)/"main"
            for task in TASKS:
                src.write_text(program(task, "Metal"))
                for flags in ([], ["--map"]):
                    subprocess.run(["./metal", "build", src, "--io", "--opt", *flags,
                                    "-o", exe], check=True, timeout=10)
                    self.assertEqual(digest(exe), data["programs"][task][name]["artifact"])
