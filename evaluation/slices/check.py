"""Check individual answers from instrumented Metal programs on both targets."""
from itertools import batched
from pathlib import Path
import random
import subprocess
import tempfile

from evaluation.field.cases import answer
from .run import HERE, STUDIES, controls


def cases(task):
    for args, _ in controls(task):
        yield from args
    rng = random.Random("slices/"+task)
    for n in range(1, 257):
        yield "".join(chr(rng.randint(1, 255)) for _ in range(n))
        left = "".join(rng.choices("ab", k=n//2))
        yield left + "c"*(n % 2) + left


def check(work, task, form):
    src = (HERE / task / (form+".kn")).read_text()
    src = src.replace("total += solve(arg(pos, data));", "say(solve(arg(pos, data)));")
    src = src.replace("var total = 0;", "").replace("say(total);", "")
    path = work / "individual.kn"
    path.write_text(src)
    exe = work / "individual"
    rows = [(s.encode("latin1"), answer(task, s)) for s in cases(task)]
    for tool, target, prefix in (("./metal", "x86_64", []),
                                 ("./metal-cross", "aarch64", ["qemu-aarch64-static"])):
        for flags in ([], ["--opt"]):
            subprocess.run([tool, "build", path, "--target", target, "--io", *flags, "-o", exe],
                           check=True, timeout=20)
            for batch in batched(rows, 256):
                args = [text for text, _ in batch]
                expected = "".join(f"{value}\n" for _, value in batch).encode()
                p = subprocess.run([*prefix, exe, *args], capture_output=True, timeout=15, check=True)
                if p.stdout != expected or p.stderr:
                    raise ValueError((task, form, target, flags, args[0]))
            p = subprocess.run([*prefix, exe, "x"*257], capture_output=True, timeout=5)
            if p.returncode != 2 or p.stdout or not p.stderr:
                raise ValueError((task, target, p))
    print(task, form, len(rows), "individual answers per target and mode")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir="build") as folder:
        for t, f in STUDIES.values():
            check(Path(folder), t, f)
