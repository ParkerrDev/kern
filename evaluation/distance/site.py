"""Ship medians only. Keep per-process samples in the benchmark receipt."""
import csv
import io
import json
from pathlib import Path
from statistics import median
import sys

from evaluation.stats.timings import rank
from . import builds, control, focus, methods, oriented
from .inputs import digest
from .paired import FIXTURES, ROUNDS, VARIANTS, WORD_SOURCES, WORD_VARIANTS, analyze

REPORT = Path("bench/distance.json")
OUTPUT = Path("docs/race-data.js")


def summarize(report):
    result = dict(cases={}, model=report["model"], rounds=report["rounds"])
    for key, entry in report["cases"].items():
        for path, sha in entry["source"].items():
            if not path.startswith("build/") and digest(Path(path).read_bytes()) != sha:
                raise ValueError(f"Rerun the distance benchmark after editing {path}")
        row = {field: entry[field] for field in ("name", "bytes", "tokens")}
        result["cases"][key] = row
        row["build"] = median(entry["build"]) if entry["build"] else None
        for size, fixture in (("large", "input.txt"), ("small", "levenshtein-words.txt")):
            meta = report["fixtures"][fixture]
            seq = entry["samples"][fixture]
            if len(seq) != report["rounds"]:
                raise ValueError(f"Incomplete samples for {key}")
            row[size] = {m: median(sample[m] for sample in seq) for m in ("ms", "cpu", "rss")}
            result[size] = dict(**meta, note=f'{meta["pairs"]:,} pairs  /  {report["rounds"]}-run median  /  {report["model"].split()[-1]}')
    return result


def field():
    report = json.loads(Path("bench/distance-field.json").read_bytes())
    original = json.loads(REPORT.read_bytes())
    if set(report["cases"]) != set(original["cases"]) | {"cpp", "kova", "pomar"} or report["rounds"] != 3:
        raise ValueError("Incomplete CLI field")
    for name, fixture in report["fixtures"].items():
        if any(original["fixtures"][name][k] != v for k, v in fixture.items()):
            raise ValueError("Word list or output changed")
    for row in report["cases"].values():
        # Only process time, CPU time and peak memory were collected here.
        row.update(build=[], bytes=None, tokens=None)
    data = summarize(report)
    data["control"] = control.summarize(json.loads(control.REPORT.read_bytes()), control.FIELD.read_bytes())
    data["revision"] = report["revision"]
    data["finished"] = report["finished"]
    return data


def paired(report, archive, words=False):
    if analyze(report, words) != report["wall_ms"]:
        raise ValueError("Paired observations and intervals disagree")
    result = dict(cases={}, model=report["model"], rounds=ROUNDS)
    variants = WORD_VARIANTS if words else VARIANTS
    for key in variants:
        image = report["images"][key]
        if words and key in WORD_SOURCES:
            tokens = image["tokens"]
        else:
            tokens = archive["cases"]["kern" if key in {"frame","rowKern"} else key]["tokens"]
        label = "Kern (u64)" if words and key == "kern" else image["label"]
        row = dict(name=label, tokens=tokens, bytes=image["bytes"], build=None)
        for size, file in zip(("large", "small"), FIXTURES, strict=True):
            samples = [b["trials"][key] for b in report["blocks"] if b["file"] == file and b["block"] >= 0]
            row[size] = {m: rank(sorted(s[m] for s in samples),50) for m in ("ms","cpu","rss")}
            meta = report["fixtures"][file]
            result[size] = dict(**meta, note=f'{meta["pairs"]:,} pairs  /  {ROUNDS} blocks  /  {report["model"].split()[-1]}')
        result["cases"][key] = row
    return result


def add_builds(data, report):
    if builds.analyze(report) != report["wall_ms"]:
        raise ValueError("Warm builds and intervals disagree")
    for key, row in data["cases"].items():
        samples = [block["trials"][key] for block in report["blocks"] if block["block"] >= 0]
        for column, field in (("build", "ms"), ("buildCpu", "cpu"), ("buildRss", "rss")):
            row[column] = rank(sorted(s[field] for s in samples), 50)


def spreadsheet(data):
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    extra = ["warm_build_cpu_ms", "warm_build_peak_kib"] if "buildCpu" in data["cases"]["kern"] else []
    writer.writerow(["implementation", "words", "pairs", "wall_ms", "cpu_ms", "peak_kib",
                     "warm_build_ms", "executable_bytes", "source_tokens", *extra])
    for size in ("large", "small"):
        for row in sorted(data["cases"].values(), key=lambda r: r[size]["ms"]):
            writer.writerow([row["name"], data[size]["words"], data[size]["pairs"],
                             row[size]["ms"], row[size]["cpu"], row[size]["rss"],
                             row["build"], row["bytes"], row["tokens"]] +
                            ([row["buildCpu"], row["buildRss"]] if extra else []))
    return buffer.getvalue()


if __name__ == "__main__":
    data = summarize(json.loads(REPORT.read_text()))
    data["field"] = field()
    data.update(methods.summarize(json.loads(methods.REPORT.read_bytes()), json.loads(control.FIELD.read_bytes())))
    data["paired"] = paired(json.loads(Path("bench/distance-loops.json").read_bytes()), data)
    data["words"] = paired(json.loads(builds.RUNTIME.read_bytes()), data, words=True)
    add_builds(data["words"], json.loads(builds.BUILDS.read_bytes()))
    data["focus"] = focus.summarize(json.loads(focus.REPORT.read_bytes()))
    data["registers"] = focus.summarize(json.loads(focus.REGISTERS.read_bytes()), study=focus.REUSE)
    data["calls"] = focus.summarize(json.loads(focus.CALLS.read_bytes()), study=focus.CALLER)
    data["rotation"] = focus.summarize(json.loads(focus.ROTATION.read_bytes()), study=focus.ROTATE)
    data["oriented"] = oriented.summarize(json.loads(oriented.REPORT.read_bytes()))
    data["scan"] = focus.summarize(json.loads(focus.SCANS.read_bytes()), study=focus.SCAN)
    data["stream"] = focus.summarize(json.loads(focus.STREAMS.read_bytes()), study=focus.STREAM)
    data["vector"] = focus.summarize(json.loads(focus.VECTORS.read_bytes()), study=focus.VECTOR)
    data["optimized"] = focus.summarize(json.loads(focus.OPTIMIZED.read_bytes()), study=focus.PROFILE)
    text = ("const raceData = " + json.dumps(data, indent=2) +
            ';\nif (typeof module !== "undefined") module.exports = raceData;\n')
    for path, content in [(OUTPUT, text),
                          (Path("docs/levenshtein-myers.csv"), spreadsheet(data["myers"])),
                          (Path("docs/levenshtein-rows.csv"), spreadsheet(data["rows"])),
                          (Path("docs/levenshtein-field.csv"), spreadsheet(data["field"])), (Path("docs/levenshtein.csv"), spreadsheet(data)),
                          (Path("docs/levenshtein-loops.csv"), spreadsheet(data["paired"])),
                          (Path("docs/levenshtein-words.csv"), spreadsheet(data["words"])),
                          (Path("docs/levenshtein-oriented.csv"), spreadsheet(data["oriented"])),
                          (Path("docs/levenshtein-scan.csv"), spreadsheet(data["scan"])),
                          (Path("docs/levenshtein-stream.csv"), spreadsheet(data["stream"])),
                          (Path("docs/levenshtein-vector.csv"), spreadsheet(data["vector"])),
                          (Path("docs/levenshtein-optimized.csv"), spreadsheet(data["optimized"])),
                          (Path("docs/levenshtein-rotation.csv"), spreadsheet(data["rotation"])),
                          (Path("docs/levenshtein-calls.csv"), spreadsheet(data["calls"])),
                          (Path("docs/levenshtein-registers.csv"), spreadsheet(data["registers"])),
                          (Path("docs/levenshtein-focus.csv"), spreadsheet(data["focus"]))]:
        if "--check" in sys.argv:
            if path.read_text() != content:
                raise SystemExit(f"Stale {path}. Run make site.")
        else:
            path.write_text(content)
