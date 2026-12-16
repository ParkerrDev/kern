"""Compare two compilers on two unchanged edit-distance loops."""
import argparse
import os
from pathlib import Path
import shutil
import tempfile

from evaluation.arithmetic.run import collect
from evaluation.diagonal.run import controls
from evaluation.field.run import digest
from evaluation.observe import Capture, write_report

HERE = Path(__file__).parent


def sources(form):
    def prepare(folder, task):
        for ext in ("kn", "c", "go"):
            shutil.copyfile(HERE / f"{form}.{ext}", folder / f"fast.{ext}")
    return prepare


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--form", required=True, choices=("held", "column"))
    parser.add_argument("--cpu", type=int, required=True)
    parser.add_argument("--session", type=int, choices=(1, 2), required=True)
    parser.add_argument("--prior", type=Path, required=True)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    os.environ.update(GOMAXPROCS="1", GOFLAGS="-p=1")
    host = args.output.with_suffix(".host.json")
    with tempfile.TemporaryDirectory(dir="build") as tmp, Capture(host, exclude=[args.cpu]) as cap:
        report = collect(Path(tmp), args.session, args.cpu, cap, args.prior,
                         tasks=("edit",), prepare=sources(args.form), checks_for=lambda _: controls())
    report["form"] = args.form
    report["prior"] = digest(args.prior)
    info = {k: cap.report[k] for k in ("samples", "risks", "gaps", "review")}
    info.update(sha256=digest(host), acceptance="NOT_RUN")
    write_report(args.output, dict(report, host_observation=info))
