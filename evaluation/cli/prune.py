"""Untimed public comparison of basename pruning on a fixed tree."""
import argparse
from collections import Counter
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
BFD = "0ee3bdedaef794642d69afd244cf4ba4f55e15acea6372eda062b005024899ac"


def fixture(work):
    # All matches start with skip. The declared parents let us decide
    # reachability without running another traversal over the fixture.
    paths = {}
    for i in range(12):
        for name in ("skip", "skip/skip-inner", ".hidden/skip-dir"):
            path = Path("tree", str(i), name)
            (work/path).mkdir(parents=True)
            paths[path] = "d"
        for name in ("skip-file", "skip/skip-file", "skip/skip-inner/skip-file",
                     ".hidden/skip-line\nbreak", ".hidden/skip-dir/skip-file", "other"):
            path = Path("tree", str(i), name)
            (work/path).touch()
            if path.name.startswith("skip"):
                paths[path] = "f"
    return paths


def check(work, command, expected, blood=False):
    trial = subprocess.run(command, cwd=work, env={**os.environ, "LC_ALL": "C"},
                           capture_output=True, timeout=15)
    if trial.returncode or trial.stderr or not trial.stdout.endswith(b"\0"):
        raise ValueError((command, trial.returncode, trial.stderr))
    records = trial.stdout[:-1].split(b"\0")
    if blood:
        records = [p.removesuffix(b"/") for p in records]
    actual = Counter(records)
    if actual != expected:
        raise ValueError((command, "missing", expected-actual, "extra", actual-expected))


def compare(work, bfd):
    paths = fixture(work)
    for kind, prune in [(None, False), (None, True), ("d", True), ("f", True)]:
        eligible = {p for p, k in paths.items() if kind is None or k == kind}
        expected = Counter(os.fsencode(p) for p in eligible
                           if not prune or eligible.isdisjoint(p.parents))
        flags = ["tree", "-mindepth", "1", "-name", "skip*"]
        peer = ["-u", "-s", "-g", "-0"]
        if kind:
            flags += ["-type", kind]
            peer += ["-t", kind]
        if prune:
            flags.append("-prune")
            peer.append("--prune")
        flags.append("-print0")
        check(work, ["find", *flags], expected)
        for jobs in ("-j1", "-j2"):
            check(work, [bfd, jobs, *peer, "skip*", "tree"], expected, blood=True)
            check(work, [ROOT/"build/lfind", jobs, *flags], expected)
            check(work, ["qemu-aarch64-static", ROOT/"build/lfind.arm", jobs, *flags], expected)
        print("type", kind or "any", "prune", prune, "paths", expected.total(), "matched")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bfd", type=Path)
    bfd = parser.parse_args().bfd.resolve()
    if sha256(bfd.read_bytes()).hexdigest() != BFD:
        raise ValueError("expected the pinned Linux x86-64 bfd 0.1.2")
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as tmp:
        compare(Path(tmp), bfd)
    print("Local correctness only. No timing or score.")


if __name__ == "__main__":
    main()
