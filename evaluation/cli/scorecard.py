"""Export the public part of a streaming study and rebuild the two Blood comparison tables."""
import csv
from hashlib import sha256
import io
import json
import math
from pathlib import Path
from statistics import median

from evaluation.cli import compare, paths

RECORDS = Path("bench/cli-records.json")
FILES = Path("bench/cli-paths.json")
KEYS = (*paths.ORDER, "default", "unrestricted", "suffix", "empty", "apparent", "compressed")
PEERS = ("SlopLang", "Blood")


def records(report):
    """Check the paired intervals before dropping process traces and absolute paths."""
    side = report.with_name(report.name + ".host.json").read_bytes()
    result = json.loads(report.read_text())
    host = json.loads(side)
    meta = result["metadata"]
    reference = json.loads(compare.REFERENCE.read_text())
    if sha256(side).hexdigest() != result["host_sha256"] or meta != host["metadata"]:
        raise ValueError("wrong paired observation")
    rounds = meta["rounds"]
    if compare.contrasts(host, reference, rounds) != result["paired_geometric"]:
        raise ValueError("changed record comparison")
    data = {k: result[k] for k in ("acceptance", "host_sha256", "risks", "gaps", "paired_geometric")}
    data.update({k: meta[k] for k in ("rounds", "warmup", "seed", "flags", "nice", "cpu")})
    data["files"] = {Path(p).name: h for p, h in meta["files"].items()}
    if len(data["files"]) != len(meta["files"]):
        raise ValueError("duplicate file label")
    cases = data["cases"] = {}
    for row in host["trials"]:
        key = row["group"]
        entry = cases.setdefault(key, dict(sha256=reference["cases"][key]["sha256"],
                                           samples=[{} for _ in range(rounds + meta["warmup"])]))
        block = entry["samples"][row["block"] + meta["warmup"]]
        block[row["case"]] = [row[k] for k in compare.UNITS]
    return data


def checked(samples, names, rounds):
    if len(samples) != rounds + 2:
        raise ValueError("missing comparison block")
    for group in samples:
        if set(group) != set(names):
            raise ValueError("missing comparison tool")
        for values in group.values():
            if len(values) != 3 or not all(type(x) in (int, float) and math.isfinite(x) and x > 0 for x in values):
                raise ValueError("invalid comparison result")
    return {name: dict(zip(("wall", "cpu", "rss"), map(median, zip(*(r[name] for r in samples[2:])))))
            for name in names}


def summarize():
    reference = json.loads(compare.REFERENCE.read_text())
    archive = Path("bench/blood-lanes.jsonl").read_text().splitlines()[1:-1]
    expected = {k: json.loads(row)["sides"]["kern"]["output"][0]
                for k, row in zip(paths.ORDER, archive, strict=True)}
    expected.update({k: row["sha256"] for k, row in reference["cases"].items()})
    files, stream = (json.loads(p.read_text()) for p in (FILES, RECORDS))
    if files["compiler"] != stream["files"]["kern"]:
        raise ValueError("different compilers")
    for tool in ("bjq", "bawk", *paths.TOOLS):
        digest = stream["files"].get(tool) or files["binaries"][tool][0]
        if digest != reference["tools"][tool]:
            raise ValueError("different Blood release")
    table = {}
    out = io.StringIO()
    sheet = csv.writer(out, lineterminator="\n")
    sheet.writerow(["workload", "program", "rounds", "median_ms", "median_cpu_ms", "median_peak_rss_kib"])
    fields = [(files, KEYS, paths.ROUNDS), (stream, [k for k in expected if k not in KEYS], 30)]
    for study, keys, rounds in fields:
        if (study["acceptance"] != "NOT_RUN" or study["rounds"] != rounds or study["warmup"] != 2
                or set(study["cases"]) != set(keys)):
            raise ValueError("unexpected comparison scope")
        for key in keys:
            case = study["cases"][key]
            if case["sha256"] != expected[key]:
                raise ValueError(f"changed output for {key}")
            if study is stream:
                rows = checked(case["samples"], (*compare.PEERS, "Stream"), rounds)
                pair = {"SlopLang": rows["Stream"], "Blood": rows["Blood"]}
            else:
                names = (*PEERS, "Previous") if key == "empty" else PEERS
                pair = checked(case["samples"], names, rounds)
            table[key] = pair
            for name, values in pair.items():
                sheet.writerow([key, name, rounds, *values.values()])
    return table, out.getvalue()


if __name__ == "__main__":
    import sys
    data = records(Path(sys.argv[1]))
    with Path(sys.argv[2]).open("x") as output:
        json.dump(data, output, separators=(",", ":"))
        output.write("\n")
