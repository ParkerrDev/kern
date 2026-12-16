"""Compare two compilers on identical constant-division sources."""
import argparse
import os
from pathlib import Path
import tempfile

from evaluation.arguments.run import compact
from evaluation.arithmetic.run import collect, source
from evaluation.field.cases import fixtures
from evaluation.field.run import digest
from evaluation.observe import Capture, write_report
from evaluation.renewal.cases import fresh

HERE = Path(__file__).parent
TASKS = ("josephus", "coins", "reverse", "zeros")


def prepare(folder, task):
    for ext, lang in (("kn", "Metal"), ("c", "C"), ("go", "Go")):
        if task == "josephus":
            text = (HERE / "jump" / ("main."+ext)).read_text()
        elif task == "coins":
            text = (HERE.parent / "arithmetic" / "coins" / ("fast."+ext)).read_text()
        else:
            text = compact(task) if lang == "Metal" else source(task, lang).read_text()
        (folder / ("fast."+ext)).write_text(text)


def controls(task):
    for text, y in fixtures(task)+fresh(task):
        yield [text], y


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cpu", type=int, required=True)
    parser.add_argument("--session", type=int, choices=(1, 2), required=True)
    parser.add_argument("--prior", type=Path, required=True)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    os.environ.update(GOMAXPROCS="1", GOFLAGS="-p=1")
    host = args.output.with_suffix(".host.json")
    with tempfile.TemporaryDirectory(dir="build") as tmp, Capture(host, exclude=[args.cpu]) as cap:
        report = collect(Path(tmp), args.session, args.cpu, cap, args.prior,
                         tasks=TASKS, prepare=prepare, checks_for=controls)
    report["prior"] = digest(args.prior)
    info = {k: cap.report[k] for k in ("samples", "risks", "gaps", "review")}
    info.update(sha256=digest(host), acceptance="NOT_RUN")
    write_report(args.output, dict(report, host_observation=info))
