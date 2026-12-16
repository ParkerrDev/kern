"""Check source budgets and row initialization on consecutive arguments."""
from itertools import product
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import tiktoken

from evaluation.arithmetic.run import command
from evaluation.field.cases import answer
from ..stripes.check import samples, check

HERE = Path(__file__).parent
FORMS = (
    ("inline.kn", "build/metalfmt", 226, "var total;", "say(total);", "say(prev + n - m);"),
    ("half.kn", "build/metalfmt", 224, "var total;", "say(total);", "say(prev + n - i);"),
    ("slots.kn", "build/metalfmt", 224, "var total;", "say(total);", "say(prev + n - i);"),
    ("inline.c", "clang-format", 226, "long total = 0;", 'printf("%ld\\n", total);',
     'printf("%ld\\n", prev + n - m);'),
    ("inline.go", "gofmt", 186, "total := 0", "fmt.Println(total)", "fmt.Println(prev + n - m)"),
)


def inputs():
    rows = samples()
    extra = [bytes(x) for n in range(11) for x in product((1, 255), repeat=n)]
    for n in range(257):
        extra.extend((b"a"*128 + b"b"*128, b"a"*n, b"x"*256, bytes([255])*(256-n)))
    rows.extend((s, answer("edit", s)) for s in extra)
    return rows


def builds(path, exe):
    if path.suffix != ".kn":
        yield command(path, exe), []
        return
    for cc, arch, runner in (("./metal", "x86_64", []),
                             ("./metal-cross", "aarch64", ["qemu-aarch64-static"])):
        for flags in ([], ["--opt"]):
            yield [cc, "build", path, "--io", "--target", arch, *flags, "-o", exe], runner


class Inline(unittest.TestCase):
    def test_proof(self):
        sys.path.insert(0, str(HERE.parents[2] / "tests"))
        try:
            from call_registers import replay_model
        finally:
            sys.path.pop(0)
        with tempfile.TemporaryDirectory() as tmp:
            replay_model(Path(tmp), "FirstRow", {
                "": "initial",
                "propext": "later",
                "propext, Quot.sound": "cell",
                "propext, Classical.choice, Quot.sound": "written finish",
            })
            replay_model(Path(tmp), "EditSlots", {
                "propext, Classical.choice, Quot.sound": "argumentGuard advance exit",
            })

    def test_programs(self):
        rows = inputs()
        self.assertEqual(len(rows), 5501)
        enc = tiktoken.get_encoding("o200k_base")
        with tempfile.TemporaryDirectory(dir="build") as tmp:
            exe = Path(tmp) / "run"
            for name, fmt, tokens, init, output, emit in FORMS:
                src = HERE / name
                text = src.read_text()
                self.assertEqual(subprocess.check_output([fmt, src]), src.read_bytes())
                self.assertEqual(len(enc.encode(text)), tokens)
                end = "m" if src.stem == "inline" else "i"
                update = f"total += prev + n - {end}" + ("" if src.suffix == ".go" else ";")
                for part in (init, output, update):
                    self.assertEqual(text.count(part), 1)
                variant = text.replace(init, "").replace(output, "").replace(update, emit)
                for individual in (False, True):
                    path = Path(tmp) / src.name
                    path.write_text(variant if individual else text)
                    for cmd, runner in builds(path, exe):
                        with self.subTest(cmd=cmd, individual=individual):
                            subprocess.run(cmd, check=True, timeout=60)
                            if src.suffix == ".kn":
                                before = exe.read_bytes()
                                subprocess.run([*cmd, "--map"], check=True, timeout=30)
                                self.assertEqual(exe.read_bytes(), before)
                            check(exe, runner, rows, individual)
                            empty = subprocess.check_output([*runner, exe], timeout=10)
                            self.assertEqual(empty, b"" if individual else b"0\n")
