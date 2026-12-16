"""Check individual Metal answers and the totals from all six programs."""
import argparse
from itertools import batched, product
import json
from pathlib import Path
import random
import subprocess
import tempfile

from evaluation.arithmetic.run import NAMES, command, digest, validate
from evaluation.field.cases import answer, fixtures
from . import local
from .run import HERE, TASKS, sources


def controls(task):
    if task == "collatz":
        for i in range(1, 20001):
            yield str(i), answer(task, str(i))
        return
    yield from fixtures(task)
    for n in range(7):
        for chars in product("0459", repeat=n):
            s = "".join(chars)
            yield s, answer(task, s)
    rng = random.Random("digits/"+task)
    for n in range(1, 257):
        for s in ("0"*n, "9"*n, "".join(rng.choices("0123456789", k=n))):
            yield s, answer(task, s)


def check(folder, task, rows, name):
    src = folder / name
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
            errors = ["9"*257]
            if task == "collatz":
                errors.extend(["bad", str(2**63-1), str((2**63-2)//3 + 1)])
            for arg in errors:
                bad = subprocess.run([*runner, exe, "1", arg], capture_output=True, timeout=10)
                if bad.returncode != 2 or bad.stdout or b"task failed" not in bad.stderr:
                    raise ValueError((task, arch, flags, arg, bad))
    print(task, name, len(rows), "individual answers plus totals per mode and target")


def peers(folder, task, rows, replay):
    names = list(NAMES)
    reports = ["run1.json"]
    if task in local.TASKS:
        names.extend(n for n in local.NAMES if n.startswith("local."))
        reports.append("local1.json")
    if replay:
        records = {}
        for path in reports:
            records.update(json.loads((HERE / path).read_text())["programs"][task])
    for name in names:
        exe = folder / (name+".bin")
        subprocess.run(command(folder / name, exe), check=True, timeout=90)
        if replay and digest(exe) != records[name]["artifact"]:
            raise ValueError((task, name))
        for batch in batched(rows, 512):
            args, values = zip(*batch, strict=True)
            validate(exe, args, sum(values))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay", action="store_true", help="require the recorded binary hashes")
    args = parser.parse_args()
    for task in TASKS:
        with tempfile.TemporaryDirectory(dir="build") as tmp:
            folder = Path(tmp)
            (local.prepare if task in local.TASKS else sources)(folder, task)
            rows = list(controls(task))
            check(folder, task, rows, "fast.kn")
            if task in local.TASKS:
                check(folder, task, rows, "local.kn")
            peers(folder, task, rows, args.replay)
