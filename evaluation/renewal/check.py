"""Replay the selected Metal program set in both modes on x86-64 and Arm64."""
import argparse
from pathlib import Path
import subprocess
import tempfile

from evaluation.field.cases import fixtures
from evaluation.field.run import digest
from .cases import TASKS, fresh, program
from .report import load


def check(work, task, images):
    src, exe = work / "main.kn", work / "main"
    src.write_text(program(task, "Metal"))
    if subprocess.check_output(["build/metalfmt", src]) != src.read_bytes():
        raise ValueError(("format", task))
    old, new = fixtures(task), fresh(task)
    mixed = [row for pair in zip(old, new, strict=True) for row in pair]
    for compiler, arch, runner in (("./metal", "x86_64", []),
                                   ("./metal-cross", "aarch64", ["qemu-aarch64-static"])):
        for flags in ([], ["--opt"]):
            cmd = [compiler, "build", src, "--io", "--target", arch, *flags, "-o", exe]
            subprocess.run(cmd, check=True, timeout=20)
            fingerprint = digest(exe)
            if images and arch == "x86_64" and flags and images[task] != {fingerprint}:
                raise ValueError(("different image", task))
            subprocess.run([*cmd, "--map"], check=True, timeout=20)
            if fingerprint != digest(exe):
                raise ValueError(("map changed image", task, arch, flags))
            for group in ([], old, new, mixed, mixed[::-1], *([row] for row in mixed)):
                args = [s for s, _ in group]
                expected = sum(y for _, y in group)
                result = subprocess.run([*runner, exe, *args], capture_output=True, timeout=10)
                if (result.returncode, result.stdout, result.stderr) != (0, f"{expected}\n".encode(), b""):
                    raise ValueError((task, arch, flags, args[:1], result))


def recorded():
    images = {task: set() for task in TASKS}
    for session in (1, 2):
        for task, phase, block, lang, *counters, reply in load(session)["runs"]:
            if phase == "Build" and lang == "Metal":
                images[task].add(reply[0])
    return images


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--images", action="store_true", help="also require all timed Metal hashes")
    hashes = recorded() if parser.parse_args().images else None
    with tempfile.TemporaryDirectory(dir="build") as folder:
        for task in TASKS:
            check(Path(folder), task, hashes)
            print(task, flush=True)
