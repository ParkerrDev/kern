"""Check the affected renewal sources, schedule and trial identity."""
from collections import Counter, defaultdict
from itertools import pairwise, permutations
import unittest

from .loops import HERE, digest
from .loop_summary import load as loops
from .renewed import BLOCKS, CHANGED, LANG, TOOLS, load, program, sha, trials


class Renewed(unittest.TestCase):
    def test_schedule(self):
        first = load(1)
        for session, pin in enumerate(("c1a0dadd469517d98f7e47d7516de79b20c89b5788bac1c2bf2e632111b5512b", "205dc599b99cc3c662a0a4a9ae3302c51a3a7f8e8ee1a954cfb18d770b15c2e4"), 1):
            self.assertEqual(digest(HERE/f"renewed{session}.json.gz"), pin)
            data = load(session)
            self.assertEqual(data["session"], session)
            self.assertEqual(data["host"]["acceptance"], "NOT_RUN")
            study = loops(session)
            for key in ("cpu", "prior", "metal", "timer"):
                self.assertEqual(data[key], study[key])
            self.assertEqual(set(data["images"]), set(CHANGED))
            for task, images in data["images"].items():
                self.assertEqual(set(images), set(TOOLS))
                for name, image in images.items():
                    self.assertEqual(image[2], sha(program(task, LANG[name]).encode()))
                    if name != "pomar":
                        self.assertEqual(image, first["images"][task][name])
            groups = defaultdict(list)
            for row, trial in zip(data["rows"], trials(session), strict=True):
                task, n, k, names, args, total = trial
                self.assertEqual(len(args), n)
                self.assertEqual(row[:4], [task, n, k, total])
                self.assertEqual(list(row[4]), names)
                self.assertTrue(all(type(v) is int and v > 0 for v in row[4].values()))
                if k >= 0:
                    groups[task, n].append(names)
            self.assertEqual(len(groups), 2*len(CHANGED))
            for orders in groups.values():
                self.assertEqual(len(orders), BLOCKS)
                for column in zip(*orders, strict=True):
                    self.assertEqual(Counter(column), {t: BLOCKS//5 for t in TOOLS})
                self.assertEqual(Counter(p for names in orders for p in pairwise(names)),
                                 {p: BLOCKS//5 for p in permutations(TOOLS, 2)})

    def test_native_images(self):
        from pathlib import Path
        import subprocess
        import tempfile

        data = load(1)
        with tempfile.TemporaryDirectory(dir="build") as tmp:
            folder = Path(tmp)
            pilot = folder/"pilot"
            obj = folder/"pilot.o"
            subprocess.run(["as", "--64", "--defsym", "ARGUMENT_SCALAR_FILL=1",
                            "src/kern.s", "-o", obj], check=True, timeout=30)
            subprocess.run(["ld", "-z", "noexecstack", obj, "-o", pilot], check=True, timeout=15)
            for task in CHANGED:
                src = folder/"main.kn"
                src.write_text(program(task, "Metal"))
                path = folder/"main"
                args = ["./metal", "build", src, "--io", "--opt", "-o", path]
                subprocess.run([pilot, *args[1:]], timeout=15, check=True)
                self.assertEqual(digest(path), data["images"][task]["metal"][0])
                subprocess.run(args, timeout=15, check=True)
                expected = data["images"][task]["prior" if task == "balanced" else "metal"]
                self.assertEqual(digest(path), expected[0])
                if task == "balanced":
                    self.assertIn(bytes.fromhex("f348ab"), path.read_bytes())
                subprocess.run([*args, "--map"], timeout=15, check=True)
                self.assertEqual(digest(path), expected[0])
