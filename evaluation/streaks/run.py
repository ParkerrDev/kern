"""Isolate a checked register reset from the change to the run calculation."""
import argparse
import os
from pathlib import Path
import shutil
import tempfile

from evaluation.arguments.run import compact
from evaluation.arithmetic.run import collect, digest, source, write_report, Capture
from evaluation.field.cases import fixtures

HERE = Path(__file__).parent
RUNS = ("run_length", "ascent", "alternating")
TASKS = (*RUNS, "maxsum")


def sources(folder, task):
    if task == "maxsum":
        (folder / "fast.kn").write_text(compact(task))
        for ext, lang in (("c", "C"), ("go", "Go")):
            shutil.copyfile(source(task, lang), folder / ("fast."+ext))
    else:
        for ext in ("kn", "c", "go"):
            shutil.copyfile(HERE / task / ("fast."+ext), folder / ("fast."+ext))
        (folder / "base.kn").write_text(compact(task))
        for ext, lang in (("c", "C"), ("go", "Go")):
            shutil.copyfile(source(task, lang), folder / ("base."+ext))


def checks(task):
    yield [], 0
    for text, value in fixtures(task):
        yield [text], value


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cpu", type=int, required=True)
    parser.add_argument("--session", type=int, choices=(1, 2), required=True)
    parser.add_argument("--prior", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    os.environ.update(GOMAXPROCS="1", GOFLAGS="-p=1")
    host = args.output.with_suffix(".host.json")
    with tempfile.TemporaryDirectory(dir="build") as tmp, Capture(host, exclude=[args.cpu]) as cap:
        report = collect(Path(tmp), args.session, args.cpu, cap, args.prior,
                         tasks=TASKS if args.prior else RUNS, study="streaks",
                         prepare=sources, checks_for=checks)
    if args.prior:
        report["prior"] = digest(args.prior)
    info = cap.report
    report["host_observation"] = dict(sha256=digest(host), samples=info["samples"], risks=info["risks"],
                                      gaps=info["gaps"], review=info["review"], acceptance="NOT_RUN")
    write_report(args.output, report)
