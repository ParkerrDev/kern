"""Cross-check every run result and replay the full measured compiler comparison."""
import argparse
from itertools import batched, product
from pathlib import Path
import random
import shutil
import subprocess
import tempfile

from evaluation.arithmetic.run import command, digest, validate
from evaluation.field.cases import answer, fixtures
from .run import RUNS, TASKS, sources
from .summary import report


def controls(task):
    yield from fixtures(task)
    yield "", 0
    for n in range(1, 9):
        for chars in product("019", repeat=n):
            s = "".join(chars)
            yield s, answer(task, s)
    rng = random.Random("streaks/"+task)
    for n in (9, 15, 16, 17, 63, 64, 65, 127, 128, 129, 255, 256):
        for pattern in ("9", "01", "0123456789", "9876543210"):
            s = (pattern*n)[:n]
            yield s, answer(task, s)
        s = "".join(rng.choices("0123456789", k=n))
        yield s, answer(task, s)


def check(folder, task, rows):
    src = folder / "fast.kn"
    if subprocess.check_output(["build/metalfmt", src]) != src.read_bytes():
        raise ValueError(("format", task))
    text = src.read_text().replace("    say(total);", "")
    each = folder / "each.kn"
    each.write_text(text.replace("pos += 1;", "say(total); total = 0; pos += 1;"))
    exe = folder / "check"
    for compiler, arch, runner in (("./metal", "x86_64", []),
                                   ("./metal-cross", "aarch64", ["qemu-aarch64-static"])):
        for flags in ([], ["--opt"]):
            for path in (each, src):
                subprocess.run([compiler, "build", path, "--target", arch, "--io",
                                *flags, "-o", exe], check=True, timeout=30)
                for batch in batched(rows, 512):
                    args, values = zip(*batch, strict=True)
                    expected = values if path == each else [sum(values)]
                    p = subprocess.run([*runner, exe, *args], check=True, capture_output=True, timeout=20)
                    if p.stderr or p.stdout != b"".join(b"%d\n" % y for y in expected):
                        raise ValueError((task, arch, flags, path, args[0]))
            bad = subprocess.run([*runner, exe, "9"*257], capture_output=True, timeout=10)
            if bad.returncode != 2 or bad.stdout or b"task failed" not in bad.stderr:
                raise ValueError((task, arch, flags, bad))
    print(task, len(rows), "answers per mode and target")


def replay(folder, task, rows, prior):
    meta = report("reset", 1)
    if digest(prior) != meta["prior"] or digest(Path("metal")) != meta["metal"]:
        raise ValueError("use the two measured compilers for binary replay")
    programs = dict(meta["programs"][task])
    if task in RUNS:
        programs.update(report("source", 1)["programs"][task])
    shutil.copyfile(folder / "fast.kn", folder / "prior.kn")
    for name, record in programs.items():
        exe = folder / (name+".bin")
        subprocess.run(command(folder / name, exe, prior), check=True, timeout=90)
        if digest(exe) != record["artifact"]:
            raise ValueError((task, name))
        for batch in batched(rows, 512):
            args, values = zip(*batch, strict=True)
            validate(exe, args, sum(values))
    print(task, len(programs), "recorded images")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prior", type=Path, help="also reproduce recorded images")
    options = parser.parse_args()
    for task in TASKS:
        with tempfile.TemporaryDirectory(dir="build") as tmp:
            folder = Path(tmp)
            sources(folder, task)
            rows = list(controls(task))
            check(folder, task, rows)
            if options.prior:
                replay(folder, task, rows, options.prior)
