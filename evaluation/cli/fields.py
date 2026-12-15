"""Single-CPU, full-output replay of the SlopLang field utility and Blood bawk."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import re

from evaluation.cli.paired import NAMES as NAMES, Study, digest, verify as verify

ARCHIVE = Path("bench/cli-fields.json")
SIZES = {"table": 57 * 1024**2, "log": 220 * 1024**2, "large": 1132000000}
# Both implementations receive their field numbers and predicates at launch.
JOBS = {
    "sum": ("table", ["sum", "3"], "{s+=$3} END {print s+0}"),
    "first": ("table", ["pick", "1"], "{print $1}"),
    "count": ("table", ["count", "1"], "{a[$1]++} END {for (k in a) print k,a[k]}"),
    "mask": ("table", ["like", "2", "5##"], "$2 ~ /^5[0-9][0-9]$/"),
    "literal": ("table", ["eq", "2", "404"], '$2=="404"'),
    "project": ("table", ["pick", "5", "1", "3"], "{print $5,$1,$3}"),
    "replace": ("table", ["sub", "api", "web"], '{gsub(/api/,"web");print}'),
    "errors": ("log", ["eq", "4", "WARN"], '$4=="WARN"'),
    "times": ("log", ["sum", "6"], "{s+=$6} END {print s+0}"),
    "large": ("large", ["sum", "6"], "{s+=$6} END {print s+0}"),
}


def commands():
    return {key: dict(stdin=source, SlopLang=["/lfields", *args],
                      Blood=["/bawk", "-F", "\t", "-v", "OFS=\t", expr])
            for key, (source, args, expr) in JOBS.items()}


def make_input(file, name, target):
    # Repeat a variable-width block for the two logs. Keep the table unique.
    # Pad the final unselected field of the last row to hit the exact byte budget.
    codes = (200, 201, 204, 301, 302, 404, 500, 200, 200, 503, 404)
    verbs = ("GET", "POST", "GET", "PATCH", "DELETE", "GET", "PUT")
    rows = 0
    block = []
    with file.open("xb") as out:
        left = target
        while left > 0:
            i = rows
            if name == "table":
                line = (f"acct{(i * 83) % 2039}\t{codes[i % len(codes)]}\t{i * 137 % 10001 - 5000}\t"
                        f"/api/v{i % 3}/event/{i}\t{verbs[i % len(verbs)]}\tregion-{i % 19}\t{i % 1023}\n").encode()
            else:
                if i < 65536:
                    level = "WARN" if i % 41 == 11 else "INFO"
                    block.append((f"{1780000000+i}\tedge-{i%29}\tworker-{i%11}\t{level}\t"
                                  f"{verbs[i%len(verbs)]} /api/v{i%4}/users/{i*19%4679}\t{i*53%201}\t"
                                  f"request={i:08x} status={codes[i%len(codes)]}\n").encode())
                line = block[i % 65536]
            if left - len(line) < 128:
                line = line[:-1] + b"x" * (left - len(line)) + b"\n"
            out.write(line)
            rows += 1
            left -= len(line)
    return rows


def oracle(path, source):
    hashes = {key: sha256() for key, (name, _, _) in JOBS.items() if source == name}
    records = Counter()
    groups = Counter()
    total = 0

    def add(key, line):
        hashes[key].update(line)
        records[key] += 1

    with path.open("rb") as f:
        for raw in f:
            parts = raw.split(b"\t")
            if len(parts) != 7 or not raw.endswith(b"\n"):
                raise ValueError("malformed fixture")
            if source == "table":
                key, code, value = parts[:3]
                total += int(value)
                groups[key] += 1
                add("first", key + b"\n")
                add("project", b"\t".join((parts[4], key, value)) + b"\n")
                if re.fullmatch(rb"5[0-9][0-9]", code):
                    add("mask", raw)
                if code == b"404":
                    add("literal", raw)
                add("replace", raw.replace(b"api", b"web"))
            else:
                total += int(parts[5])
                if source == "log" and parts[3] == b"WARN":
                    add("errors", raw)
    if source == "table":
        for name in sorted(groups):
            add("count", name + b"\t" + str(groups[name]).encode() + b"\n")
    add({"large": "large", "log": "times", "table": "sum"}[source], str(total).encode() + b"\n")
    return {k: dict(count=records[k], sha256=h.hexdigest()) for k, h in hashes.items()}


def inputs(work):
    files = {}
    fixture = {}
    for name, limit in SIZES.items():
        path = work / name
        rows = make_input(path, name, limit)
        if path.stat().st_size != limit:
            raise ValueError("wrong input length")
        files[name] = dict(size=limit, rows=rows, sha256=digest(path))
        fixture.update(oracle(path, name))
        print(name, rows, "records checked", flush=True)
    return files, fixture


# Freeze the design independently of the measurements. New commands or
# changed fixtures require a new study, even if the output happens to match.
REVISION = "ac460f11bff937bf21c063c7837da2daee7dc247"
PINS = {
    "compiler_image": "f0497f761420173be2b447f5c4ba312263a1d3d756d708d890ffeb003ddf26f1",
    "sources": "b9d35f3a20382cb4ff4901fd7d32d15773909d88cb24d4628de871eb560cacd3",
    "binaries": "ff92f57dac9f12e3d022bbc129e41780601ada326712a40028c28981052eb640",
    "inputs": "4f377774e6f6b2b21613cdeb9da9f8b0b129611fafa0385fda4666539f07ff89",
    "fixture": "d7ad98aa82bd17461d6c62f0a248d6a056a0b8957afd77be2ac5ad90477055fe",
    "commands": "5edd898d62eb7e4d81d1870b4d1d8f177cb4df662ef679600b7784fc504dcd0d",
}


study = Study(ARCHIVE, REVISION, PINS, "lfields", "bawk", JOBS, commands, inputs)
checked = study.checked
export = study.export

if __name__ == "__main__":
    study.run(__doc__)
