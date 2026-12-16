"""Check the returned length and expose every mask transition in a separate build."""
from itertools import batched
from pathlib import Path
import subprocess
import tempfile

from evaluation.centers.run import prepare
from evaluation.field.run import validate
from .run import HERE, NAMES, controls


def transitions():
    for m in range(1024):
        prefix = "".join(str(i) for i in range(10) if m & (1 << i))
        for digit in "0123456789":
            index = next((j for j, value in enumerate(prefix) if value >= digit), len(prefix))
            updated = prefix[:index] + digit + prefix[index+1:]
            yield prefix + digit, sum(1 << int(v) for v in updated), len(updated)


def probe(work):
    # Increasing prefixes realize exactly the set of tails encoded by m.
    # Print both the updated mask and the count for each argument.
    source = (HERE / "mask.kn").read_text().replace("return best;", "return ends * 16 + best;")
    source = source.replace("total += solve(arg(pos, data));", "say(solve(arg(pos, data)));")
    source = source.replace("var total = 0;", "").replace("say(total);", "")
    path = work / "probe.kn"
    path.write_text(source)
    exe = work / "probe"
    for compiler, arch, runner in (("./metal", "x86_64", []),
                                    ("./metal-cross", "aarch64", ["qemu-aarch64-static"])):
        for flags in ([], ["--opt"]):
            subprocess.run([compiler, "build", path, "--target", arch, "--io", *flags, "-o", exe],
                           check=True, timeout=15)
            for rows in batched(transitions(), 512):
                args = [text for text, _, _ in rows]
                expected = "".join(f"{m*16+n}\n" for _, m, n in rows).encode()
                result = subprocess.run([*runner, exe, *args], capture_output=True, timeout=15, check=True)
                if result.stdout != expected or result.stderr:
                    raise ValueError((arch, flags, args[0]))


def check(work):
    prepare(work, HERE, NAMES, controls())
    for rows in batched(transitions(), 256):
        args = [text for text, _, _ in rows]
        total = sum(n for _, _, n in rows)
        for name in NAMES:
            validate(work / name, args, total)
    for stem in ("scan", "mask"):
        result = subprocess.run([work / (stem+".kn"), "1"*257], capture_output=True, timeout=5)
        if result.returncode != 2 or result.stdout or not result.stderr:
            raise ValueError((stem, result))
    probe(work)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir="build") as folder:
        check(Path(folder))
