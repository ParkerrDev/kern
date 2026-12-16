"""Test individual distances, CLI totals, stale state and length rejection."""
from itertools import batched
from pathlib import Path
import random
import subprocess
import tempfile

from evaluation.arithmetic.run import command
from evaluation.diagonal.run import controls
from evaluation.field.cases import answer
from .study import HERE


def samples():
    rng = random.Random(0xdf2cdc8c)
    inputs = [s.encode() for group, _ in controls() for s in group]
    for n in range(257):
        inputs.append(bytes(rng.choice((1, 97, 128, 255)) for _ in range(n)))
    for n in (126, 127, 128, 129, 130, 131, 254, 255, 256):
        half = n // 2
        inputs.extend([b"a"*n, b"a"*half+b"b"*(n-half), (b"ab"*128)[:n],
                       bytes(1 + j % 255 for j in range(n))])
        for i in (0, 62, 63, 64, 65, half-1):
            if i < half:
                inputs.append(b"a"*(half+i)+b"b"+b"a"*(n-half-i-1))
    rng.shuffle(inputs)
    return [(s, answer("edit", s)) for s in inputs]


def check(exe, runner, rows, individual):
    for group in batched(rows, 256):
        args, ys = zip(*group, strict=True)
        p = subprocess.run([*runner, exe, *args], capture_output=True, timeout=20, check=True)
        expected = ys if individual else [sum(ys)]
        if p.stdout != b"".join(f"{y}\n".encode() for y in expected) or p.stderr:
            raise ValueError((exe, p.stdout[:60], p.stderr[:60]))
    if not individual:
        p = subprocess.run([*runner, exe, "aa", "x"*257], capture_output=True, timeout=10)
        if (p.returncode, p.stdout) != (2, b""):
            raise ValueError(("length", exe, p))


def run(folder, root=HERE, form="stripe"):
    rows = samples()
    for ext, old, new, output in (
        ("kn", "total += solve(arg(pos, data));", "say(solve(arg(pos, data)));",
         "    say(total);"),
        ("c", "total += solve((const unsigned char *)argv[i], n);",
         'printf("%ld\\n", solve((const unsigned char *)argv[i], n));', '  printf("%ld\\n", total);'),
        ("go", "total += solve(s)", "fmt.Println(solve(s))", "fmt.Println(total)"),
    ):
        text = (root / (form+"."+ext)).read_text()
        if text.count(old) != 1:
            raise ValueError(old)
        exe = folder / "edit"
        src = folder / (form+"."+ext)
        if ext == "kn" and subprocess.check_output(["build/metalfmt", root / src.name]) != text.encode():
            raise ValueError("format")
        for individual in (False, True):
            variant = text.replace(old, new).replace(output, "").replace(
                "    var total = 0;", "").replace("total := 0", "").replace("  long total = 0;", "")
            src.write_text(variant.replace("  var total;", "") if individual else text)
            if ext == "kn":
                for tool, arch, runner in (("./metal", "x86_64", []),
                                           ("./metal-cross", "aarch64", ["qemu-aarch64-static"])):
                    for flags in ([], ["--opt"]):
                        cmd = [tool, "build", src, "--io", "--target", arch, *flags, "-o", exe]
                        subprocess.run(cmd, check=True, timeout=20)
                        image = exe.read_bytes()
                        subprocess.run([*cmd, "--map"], check=True, timeout=20)
                        if image != exe.read_bytes():
                            raise ValueError("map changed image")
                        check(exe, runner, rows, individual)
            else:
                subprocess.run(command(src, exe), check=True, timeout=90)
                check(exe, [], rows, individual)
        print(ext, len(rows), "individual answers plus grouped totals per build")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir="build") as tmp:
        run(Path(tmp))
