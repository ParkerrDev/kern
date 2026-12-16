"""Exercise both arithmetic shortcuts, including reuse of the prefix array."""
from itertools import batched, product
from pathlib import Path
import random
import subprocess
import tempfile

from evaluation.field.cases import answer, fixtures

HERE = Path(__file__).parent
TASKS = ("balanced", "coins")


def inputs(task):
    if task == "coins":
        yield from map(str, range(257))
        return
    for n in range(1, 9):
        yield from map("".join, product("059", repeat=n))
    rng = random.Random("balanced/holdout")
    for n in range(256, 0, -1):
        yield "5"*n
        yield "0"*n
        yield "9"*n
        yield "".join(rng.choices("0123456789", k=n))


def controls(task):
    yield [], 0
    for text, value in fixtures(task):
        yield [text], value
    for batch in batched(inputs(task), 256):
        yield list(batch), sum(answer(task, s) for s in batch)


def check(folder, task):
    src = HERE / task / "fast.kn"
    if subprocess.check_output(["build/metalfmt", src]) != src.read_bytes():
        raise ValueError(f"format mismatch in {task}")
    # Print and reset only the answer after each argument. The histogram
    # remains live across thousands of changes in argument length.
    text = src.read_text().replace("    say(total);", "")
    instrumented = folder / "individual.kn"
    instrumented.write_text(text.replace("pos += 1;", "say(total); total = 0; pos += 1;"))
    exe = folder / "program"
    cases = list(inputs(task))
    rows = [(s, answer(task, s)) for s in cases]
    for compiler, arch, prefix in (("./metal", "x86_64", []),
                                   ("./metal-cross", "aarch64", ["qemu-aarch64-static"])):
        for flags in ([], ["--opt"]):
            for path in (instrumented, src):
                subprocess.run([compiler, "build", path, "--io", "--target", arch, *flags, "-o", exe],
                               check=True, timeout=30)
                for batch in batched(rows, 512):
                    args, values = zip(*batch, strict=True)
                    expected = values if path == instrumented else [sum(values)]
                    run = subprocess.run([*prefix, exe, *args], capture_output=True, check=True, timeout=15)
                    if run.stderr or run.stdout != "".join(f"{n}\n" for n in expected).encode():
                        raise ValueError((task, arch, flags, path, args[0]))
            bad = "0"*257 if task == "balanced" else "x"
            run = subprocess.run([*prefix, exe, bad], capture_output=True, timeout=15)
            if run.returncode != 2 or run.stdout or not run.stderr:
                raise ValueError((task, arch, flags, run))
    print(task, len(rows), "individual replies plus totals per target and mode")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir="build") as work:
        for task in TASKS:
            check(Path(work), task)
