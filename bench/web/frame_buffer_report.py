"""Check the two canvas delivery trials against their inputs and published rows."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from statistics import median

from canvas_report import check_samples
from check_halfwords import paired
from counter_memory import identity
from frame_buffers import ENGINES, LABELS, PASSES, SRC, assets, sources
from normalize_report import check_host

ARCHIVE = SRC / "history/frame-buffers"
DIGESTS = {
    "first": "10c84c7945a90eee33925610c0f66331336953229f18572ab5c1ee324e5d4c14",
    "repeat": "01540602b4fca0b58922fb987aaf68683e3e28c100e565830c268053baabf321",
}


def inputs():
    return {k:identity(v) for k,v in assets().items()}


def rows(data, trial, expected):
    labels = list(LABELS)
    if (data["assets"] != expected or data["sources"] != sources() or
            list(data["engines"]) != ["forward", "reverse"]):
        raise ValueError(f"Changed {trial} assets, driver or schedules")
    for reverse, engines in enumerate(data["engines"].values()):
        check_host({**data, "engines":engines}, reverse, ENGINES)
        for key, run in engines.items():
            check_samples(key, run, data["engines"]["forward"][key], labels, PASSES, reverse)
            if run["creation"] != (labels[::-1] if reverse else labels):
                raise ValueError(f"Changed {trial} creation order on {key}")
    for key in ENGINES:
        runs = [d[key]["samples"] for d in data["engines"].values()]
        pooled = {k:runs[0][k] + runs[1][k] for k in LABELS}
        fresh, reuse = pooled["Worker bytes"], pooled["Worker recycle"]
        saved = 100*(1-median(reuse)/median(fresh))
        cells = [trial, key, *(f"{median(pooled[k])/PASSES:.5f}" for k in LABELS)]
        cells.extend(f"{median(run['Worker recycle'])/PASSES:.5f}" for run in runs)
        cells.extend([f"{saved:.1f}%", paired(reuse,fresh), paired(reuse,pooled["Worker copy"]),
                      paired(reuse,pooled["Worker bitmap"]), paired(reuse,pooled["Slop main"])])
        yield "| " + " | ".join(cells) + " |"


def published():
    result = []
    first = None
    for name, digest in DIGESTS.items():
        raw = (ARCHIVE / f"{name}.json").read_bytes()
        if sha256(raw).hexdigest() != digest:
            raise ValueError(f"Changed published {name} trial")
        data = json.loads(raw)
        if first is None:
            first = data
        elif (first["affinity"] != data["affinity"] or any(
                first["engines"]["forward"][key]["version"] !=
                data["engines"]["forward"][key]["version"] for key in ENGINES)):
            raise ValueError("Different frame trial CPU or browser")
        result.extend(rows(data, name, first["assets"]))
    if "\n".join(result) not in (SRC / "frame-buffers.md").read_text():
        raise ValueError("Worker frame buffer table changed")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--input", type=Path, help="check a fresh frames.json file against today's SDK")
    args = cli.parse_args()
    if args.input:
        expected = inputs()
    else:
        published()
        expected = json.loads((ARCHIVE / "first.json").read_text())["assets"]
    paths = {"new":args.input} if args.input else {k:ARCHIVE / f"{k}.json" for k in DIGESTS}
    for label, path in paths.items():
        print(*rows(json.loads(path.read_text()), label, expected), sep="\n")
