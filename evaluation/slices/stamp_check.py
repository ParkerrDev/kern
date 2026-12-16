"""Replay the large-alphabet cases and report minor faults separately."""
from itertools import batched, pairwise
from pathlib import Path
import random
from statistics import median
import subprocess
import tempfile

from evaluation.field.cases import answer
from evaluation.field.run import TIMER, measure
from .stamp import HERE, TASK, controls


def coverage():
    # Each 256-byte string alternates a fixed byte with successive bytes.
    for i in range(1, 256):
        for group in (range(1, 129), range(129, 256)):
            yield bytes(x for j in group for x in (i, j))


def cases():
    args = [s.encode() for group, _ in controls(TASK) for s in group]
    args.extend(bytes([i])+bytes(range(1, 256)) for i in range(1, 256))
    args.extend(coverage())
    args.extend([b"", b"a", b"\xff"*256, b"abab", b"abab"]*4)
    random.Random(734).shuffle(args)
    return args


def check(folder):
    args = cases()
    rows = [(s, answer(TASK, s)) for s in args]
    src = HERE / TASK / "stamp.kn"
    if subprocess.check_output(["build/metalfmt", src]) != src.read_bytes():
        raise ValueError("format mismatch")
    each = folder / "each.kn"
    text = src.read_text().replace("    say(total);", "")
    each.write_text(text.replace("pos += 1;", "say(total); total = 0; pos += 1;"))
    exe = folder / "count"
    for compiler, arch, runner in (("./metal", "x86_64", []),
                                   ("./metal-cross", "aarch64", ["qemu-aarch64-static"])):
        for flags in ([], ["--opt"]):
            for path in (each, src):
                subprocess.run([compiler, "build", path, "--target", arch, "--io",
                                *flags, "-o", exe], check=True, timeout=30)
                for batch in batched(rows, 512):
                    group, values = zip(*batch, strict=True)
                    expected = values if path == each else [sum(values)]
                    p = subprocess.run([*runner, exe, *group], capture_output=True,
                                       check=True, timeout=15)
                    if p.stderr or p.stdout != b"".join(b"%d\n" % y for y in expected):
                        raise ValueError((arch, flags, path, group[0]))
            bad = subprocess.run([*runner, exe, "a"*257], capture_output=True, timeout=10)
            if bad.returncode != 2 or bad.stdout or b"task failed" not in bad.stderr:
                raise ValueError((arch, flags, bad))
            print(arch, flags, len(rows))


def faults(folder):
    args = list(coverage())
    if len({key for s in args for key in pairwise(s)}) != 255**2:
        raise ValueError("missing byte pairs")
    expected = sum(answer(TASK, s) for s in args)
    timer = folder / "meter"
    subprocess.run(["gcc", "-O2", TIMER, "-o", timer], check=True, timeout=30)
    for form in ("slice", "stamp"):
        exe = folder / form
        subprocess.run(["./metal", "build", HERE / TASK / (form+".kn"), "--io", "--opt",
                        "-o", exe], check=True, timeout=30)
        samples = []
        for _ in range(12):
            counters, reply = measure(timer, [exe, *args])
            if reply != b"%d\n" % expected or counters[4]:
                raise ValueError((form, reply, counters))
            samples.append(counters[3])
        print(form, "minor faults", samples, "median", median(samples))


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir="build") as tmp:
        check(Path(tmp))
        faults(Path(tmp))
