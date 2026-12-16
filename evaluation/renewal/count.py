"""Compare the two compilers on every changed optimized field image."""
import argparse
import os
import subprocess
from pathlib import Path
import tempfile

from evaluation.arithmetic.run import Capture, collect, digest, write_report
from evaluation.field.cases import fixtures
from .cases import LANGS, TASKS as FIELD, fresh, program
from .check import recorded

TASKS = ("factors", "pairs", "lis", "edit")


def sources(folder, task):
    for lang in ("Metal", "C", "Go"):
        (folder / ("fast."+LANGS[lang])).write_text(program(task, lang))


def checks(task):
    yield [], 0
    for text, value in [*fixtures(task), *fresh(task)]:
        yield [text], value


def compare(work, prior):
    images = recorded()
    changed = []
    src, exe = work / "input.kn", work / "image"

    def build(tool, opt):
        flags = ["--opt"] if opt else []
        subprocess.run([tool, "build", src, "--io", "--map", *flags, "-o", exe],
                       timeout=20, check=True)
        return digest(exe), digest(exe.with_suffix(".kmap")), exe.stat().st_size

    for task in FIELD:
        src.write_text(program(task, "Metal"))
        if build(prior, False) != build("./metal", False):
            raise ValueError(("ordinary image or map changed", task))
        base, now = build(prior, True), build("./metal", True)
        if images[task] != {base[0]}:
            raise ValueError(("baseline drift", task))
        if base != now:
            if now[2] >= base[2]:
                raise ValueError(("expected smaller image", task))
            changed.append(task)
            print(task, base[2], now[2])
    if set(changed) != set(TASKS):
        raise ValueError(("changed tasks", changed))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cpu", type=int, required=True)
    parser.add_argument("--session", type=int, choices=(1, 2), required=True)
    parser.add_argument("--prior", type=Path, required=True)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    os.environ.update(GOMAXPROCS="1", GOFLAGS="-p=1")
    with tempfile.TemporaryDirectory(dir="build") as tmp:
        compare(Path(tmp), args.prior)
    host = args.output.with_suffix(".host.json")
    with tempfile.TemporaryDirectory(dir="build") as tmp, Capture(host, exclude=[args.cpu]) as cap:
        report = collect(Path(tmp), args.session, args.cpu, cap, args.prior,
                         tasks=TASKS, prepare=sources, checks_for=checks)
    report["prior"] = digest(args.prior)
    info = cap.report
    report["host_observation"] = dict(sha256=digest(host), samples=info["samples"], risks=info["risks"],
                                      gaps=info["gaps"], review=info["review"], acceptance="NOT_RUN")
    write_report(args.output, report)
