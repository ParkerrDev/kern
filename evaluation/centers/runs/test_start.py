"""Check the exclusive left boundary and complete command-line programs."""
from itertools import batched
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

from evaluation.field.cases import answer, fixtures
from evaluation.renewal.cases import fresh
from .study import HERE, TASK
from .test_runs import binary


def rows():
    rng = random.Random(10271)
    texts = list(binary()) + [s.encode() for s, _ in fixtures(TASK)+fresh(TASK)]
    for n in range(257):
        texts.extend((bytes(rng.choice((1, 65, 128, 255)) for _ in range(n)),
                      b"a"*n, (b"ab"*128)[:n]))
    texts.extend([b"b"+b"a"*254+b"b", bytes(range(1, 256)), b"z"*256])
    rng.shuffle(texts)
    return [(s, answer(TASK, s)) for s in texts]


class Start(unittest.TestCase):
    def test_proof(self):
        sys.path.insert(0, str(HERE.parents[2] / "tests"))
        try:
            from call_registers import replay_model
        finally:
            sys.path.pop(0)
        with tempfile.TemporaryDirectory() as tmp:
            replay_model(Path(tmp), "RunStart", {
                "propext, Classical.choice, Quot.sound": "length guard pair same",
            })

    def test_outputs(self):
        inputs = rows()
        self.assertEqual(len(inputs), 2901)
        with tempfile.TemporaryDirectory(dir="build") as tmp:
            exe = Path(tmp)/"program"
            single = Path(tmp)/"each.kn"
            for stem in ("start", "divide", "advance"):
                src = HERE/(stem+".kn")
                self.assertEqual(subprocess.check_output(["build/metalfmt", src]), src.read_bytes())
                pos, v = ("p", "v") if stem == "start" else ("pos", "total")
                text = src.read_text().replace(f"    say({v});", "")
                single.write_text(text.replace(f"{pos} += 1;", f"say({v}); {v} = 0; {pos} += 1;"))
                for cc, target, runner in (("./metal", "x86_64", []),
                                           ("./metal-cross", "aarch64", ["qemu-aarch64-static"])):
                    for flags in ([], ["--opt"]):
                        for path in (single, src):
                            cmd = [cc, "build", path, "--io", "--target", target, *flags, "-o", exe]
                            subprocess.run(cmd, check=True, timeout=20)
                            image = exe.read_bytes()
                            subprocess.run([*cmd, "--map"], check=True, timeout=20)
                            self.assertEqual(exe.read_bytes(), image)
                            for group in ([], *batched(inputs, 256)):
                                args = [s for s, _ in group]
                                values = [v for _, v in group]
                                expected = values if path == single else [sum(values)]
                                reply = subprocess.run([*runner, exe, *args], capture_output=True,
                                                       check=True, timeout=20)
                                self.assertEqual(reply.stderr, b"")
                                self.assertEqual(reply.stdout, "".join(f"{y}\n" for y in expected).encode())
                        bad = subprocess.run([*runner, exe, "ok", "x"*257], capture_output=True, timeout=20)
                        self.assertEqual((bad.returncode, bad.stdout), (2, b""))
                        self.assertIn(b"task failed", bad.stderr)

    def test_schedule(self):
        from collections import Counter, defaultdict
        from itertools import pairwise, permutations
        from .start import NAMES, PHASES, trials

        for session in (1, 2):
            groups = defaultdict(list)
            for key, k, order, args, _ in trials(session):
                self.assertEqual(len(args), 0 if key == "empty" else
                                 1 if key in ("build", "single") else int(key[5:]))
                self.assertCountEqual(order, NAMES)
                if k >= 0:
                    groups[key].append(order)
            self.assertEqual({key: len(v) for key, v in groups.items()}, PHASES)
            for orders in groups.values():
                count = len(orders)//8
                for positions in zip(*orders, strict=True):
                    self.assertEqual(Counter(positions), {name: count for name in NAMES})
                self.assertEqual(Counter(p for row in orders for p in pairwise(row)),
                                 {p: count for p in permutations(NAMES, 2)})

    def test_budgets(self):
        import tiktoken
        from .start import NAMES, source

        enc = tiktoken.get_encoding("o200k_base")
        costs = {name: len(enc.encode(source(name).read_text())) for name in NAMES}
        self.assertEqual(costs, {"start.kn": 158, "short.kn": 163, "divide.kn": 154,
                                 "advance.kn": 160, "short.c": 170, "short.go": 136,
                                 "centers.c": 160, "centers.go": 125})
        for name in ("start.kn", "divide.kn", "advance.kn"):
            self.assertLessEqual(costs[name], min(costs["short.c"], costs["centers.c"]))

    def test_peer_answers(self):
        from evaluation.arithmetic.run import command
        from .start import NAMES, source

        inputs = rows()
        with tempfile.TemporaryDirectory(dir="build") as tmp:
            exe = Path(tmp)/"count"
            for name in NAMES:
                src = source(name)
                if src.suffix == ".kn":
                    continue
                if src.suffix == ".c":
                    output = 'printf("%ld\\n", total);'
                    emit = output + " total = 0;"
                else:
                    output = "fmt.Println(total)"
                    emit = output + "; total = 0"
                text = src.read_text()
                self.assertEqual(text.count(output), 1)
                before, after = text.split(output)
                loop, close = before.rsplit("}", 1)
                variant = Path(tmp)/name
                variant.write_text(loop + emit + "}" + close + after)
                for path in (src, variant):
                    subprocess.run(command(path, exe), check=True, timeout=60)
                    for group in batched(inputs, 256):
                        args, ys = zip(*group, strict=True)
                        result = subprocess.run([exe, *args], capture_output=True, check=True, timeout=20)
                        expected = ys if path == variant else [sum(ys)]
                        self.assertEqual(result.stdout, "".join(f"{y}\n" for y in expected).encode())
                        self.assertEqual(result.stderr, b"")

    def test_reports(self):
        from .start import NAMES, builds, digest, load, trials

        pins = (
            "2203953e589965a9a024c84820fa4ad78634eb21c706ede86ceb887fbf08d888",
            "d42e2871d773c1e188547a40d39212a6a1d73f40140c6f03b896ee61d82d3fa9",
        )
        first = load(1)
        for session, pin in enumerate(pins, 1):
            self.assertEqual(digest(HERE/f"start{session}.json.gz"), pin)
            data = load(session)
            self.assertEqual(data["session"], session)
            self.assertEqual(data["host"]["acceptance"], "NOT_RUN")
            for key in ("images", "timer", "compiler", "cpu"):
                self.assertEqual(data[key], first[key])
            self.assertEqual(set(data["images"]), set(NAMES))
            for row, item in zip(data["rows"], trials(session), strict=True):
                key, k, order, args, y = item
                self.assertEqual(row[:3], [key, k, y])
                self.assertEqual(list(row[3]), order)
                for counters in row[3].values():
                    self.assertEqual(len(counters), 6)
                    self.assertGreater(counters[0], 0)
                    self.assertTrue(all(type(x) is int and x >= 0 for x in counters))
        with tempfile.TemporaryDirectory(dir="build") as tmp:
            self.assertEqual(builds(Path(tmp)), first["images"])
