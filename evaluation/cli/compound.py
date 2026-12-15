"""Lexicographic ordering, grouping and stable selection by two or more JSON fields."""
from pathlib import Path
import json

from evaluation.cli import groups, paired

ARCHIVE = Path("bench/cli-compound.json")
NAMES = groups.NAMES
JOBS = {
    "requests": ("access", "group", ("status", "method")),
    "routes": ("access", "histogram", ("method", "status")),
    "accounts": ("access", "unique", ("user.name", "status")),
    "readings": ("sensor", "order", ("zone", "temp")),
    "frequencies": ("sensor", "histogram", ("temp", "zone")),
    "buckets": ("mixed", "group", ("k", "site.rank", "flag")),
    "ordered": ("mixed", "order", ("site.rank", "flag", "k")),
    "leaders": ("mixed", "unique", ("flag", "k", "site.rank")),
    "totals": ("mixed", "histogram", ("k", "site.rank", "flag")),
}


def mixed(path):
    # Include ties with different records, missing prefixes, typed order
    # (false vs zero) and multiple encodings of identical Unicode strings.
    keys = [None, False, True, -7, 0, 1, 98, "", "a", "a\n", "a\x00", '"', "\\", "é", "東京", "💛"]
    with path.open("xb") as stream:
        for i in range(8193):
            row = {"id": i, "flag": bool(i % 2)}
            if i % 17:
                row["k"] = keys[(i*5+i//13) % len(keys)]
            if i % 29:
                row["site"] = {"rank": keys[(i*3+i//7) % len(keys)]}
            stream.write(json.dumps(row, ensure_ascii=i%3 != 0).encode()+b"\n")
    return 8193


def commands():
    # Both tools accept an array or a comma-separated stream. Use
    # the faster overall spelling from a separate pilot for each.
    result = groups.commands(JOBS)
    for key, (_, op, fields) in JOBS.items():
        command = result[key]["jq"]
        fun = command[-1].split("(", 1)[0]
        expr = fun + "(" + ",".join("."+p for p in fields) + ")"
        if op == "histogram":
            first = ",".join(".[0]."+p for p in fields)
            expr += " | map({key: [" + first + "], count: length})"
        result[key]["jq"] = [*command[:-1], expr]
    return result


def inputs(work):
    return groups.inputs(work, JOBS, mixed)


REVISION = "d9ff6b2d5648838522c9fc3beac0727a62dbdea9"
PINS = {
    "compiler_image": "947ca545b833b9e05285a47dc06ff1fddbdceb07e9b97b40a3a6681ba1b6fa7f",
    "sources": "12c058733783ad753abe9202dec7b62af4ceac89a813b8140452230a7b045736",
    "binaries": "ab2e232865951aff503eaac308c78ada9763dbd9204d4c52a867bfea3ec3ce28",
    "inputs": "763a6635e78ac2695e7bc16848b6da76cc793594e6f95b09cc570089386e03f1",
    "fixture": "2bbf9f0fd434b4b29404a77b3037c0b88313fa0649974d825ce8f71fc1d02b39",
    "commands": "fb1b9399c909e01d064dd8abb0007dae6b248453206239f05a84b77b5c4437a4"
}
study = paired.WithJq(ARCHIVE, REVISION, PINS, "ljson", "bjq", JOBS, commands, inputs, NAMES)
checked = study.checked


def export():
    return groups.export(study)


if __name__ == "__main__":
    study.run(__doc__)
