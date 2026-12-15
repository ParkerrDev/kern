"""Stable JSON grouping, ordering and deduplication on three generated datasets."""
from functools import partial
from hashlib import sha256
from itertools import groupby
from io import StringIO
import csv
import json
from pathlib import Path
import shutil

from evaluation.cli import paired, queries

ARCHIVE = Path("bench/cli-groups.json")
NAMES = ("SlopLang", "Blood", "jq")
JOBS = {
    "status": ("access", "group", "status"),
    "methods": ("access", "histogram", "method"),
    "users": ("access", "unique", "user.id"),
    "temperature": ("sensor", "order", "temp"),
    "zones": ("sensor", "histogram", "zone"),
    "mixed": ("mixed", "group", "k"),
    "sort": ("mixed", "order", "k"),
    "first": ("mixed", "unique", "k"),
    "counts": ("mixed", "histogram", "k"),
}


def commands():
    result = {}
    for key, (source, op, path) in JOBS.items():
        fun = {"group": "group_by", "histogram": "group_by", "order": "sort_by", "unique": "unique_by"}[op]
        expr = f"{fun}(.{path})"
        if op == "histogram":
            expr += " | map({key: .[0]." + path + ", count: length})"
        args = ["-c", "-s", expr]
        result[key] = dict(stdin=source, SlopLang=["/ljson", op, path],
                           Blood=["/bjq", *args], jq=["/jq", *args])
    return result


def mixed(path):
    keys = [None, False, True, -42, 0, 1, 32000, "", "a", "aa", "a\n", "a\x00", '"', "\\", "é", "東京", "💛"]
    with path.open("xb") as stream:
        for i in range(8193):
            row = {"id": i, "value": [i % 23, i % 2 == 0]}
            if i % 29:
                row["k"] = keys[(97*i + i//13) % len(keys)]
            stream.write(json.dumps(row, ensure_ascii=i % 2 == 0).encode() + b"\n")
    return 8193


def scalar(value):
    # Python normally considers False equal to zero and True equal to one.
    if value is None:
        return (0, 0)
    if type(value) is bool:
        return (1, value)
    if type(value) is int:
        return (2, value)
    if type(value) is str:
        return (3, value)
    raise ValueError("unsupported scalar")


def select(path, row):
    for part in path.split("."):
        row = row.get(part) if isinstance(row, dict) else None
    return row


def reference(rows, op, path):
    get = partial(select, path)
    def key(row):
        return scalar(get(row))

    ordered = sorted(rows, key=key)
    if op == "order":
        return ordered
    result = []
    for _, members in groupby(ordered, key=key):
        if op == "group":
            result.append(list(members))
        elif op == "unique":
            result.append(next(members))
        elif op == "histogram":
            first = next(members)
            result.append(dict(key=get(first), count=1+sum(1 for _ in members)))
        else:
            raise ValueError(op)
    return result


def inputs(work):
    files, fixture = {}, {}
    for source, create in (("access", queries.access), ("sensor", queries.sensor), ("mixed", mixed)):
        path = work / source
        n = create(path)
        files[source] = dict(rows=n, size=path.stat().st_size, sha256=paired.digest(path))
        with path.open("rb") as stream:
            rows = [json.loads(line) for line in stream]
        if len(rows) != n:
            raise ValueError("unexpected row count")
        for key, (name, op, field) in JOBS.items():
            if source == name:
                result = reference(rows, op, field)
                raw = json.dumps(result, ensure_ascii=False, separators=(",", ":")).encode() + b"\n"
                fixture[key] = dict(count=1, elements=len(result), sha256=sha256(raw).hexdigest())
                del result, raw
        del rows
    return files, fixture


class Groups(paired.Study):
    def build(self, work, frozen):
        tools, pins, info = super().build(work, frozen)
        binary = shutil.which("jq")
        if binary is None:
            raise ValueError("jq required for the third comparison")
        jq = tools["jq"] = Path(binary).resolve()
        pins[jq] = paired.digest(jq)
        info["binaries"]["jq"] = [pins[jq], jq.stat().st_size]
        return tools, pins, info


REVISION = "0f25a1916adc48fe6f57d98041ded76dafc3bcb0"
PINS = {
    "compiler_image": "ce59e7145c8c61c67fe1ed424cb27959c3b0be66412507af9b5fc3bff8d4dbd3",
    "sources": "e5a9bf3feeccf393439ab1d3f87585fa8748f54f3a58cc6a7c6bffa79482ad56",
    "binaries": "a866c4debfa925f46c6e8b9dc2d3b6f68296075102903e79a2734e7730db1a1b",
    "inputs": "f4dd81f8f3ab5bcbcd733556c9a3ad7fc181b8037666137014d68d1d1b96e520",
    "fixture": "17bc33197cd32d07275408bec020cac251a2f657d0e41c34bfdd569daad9da68",
    "commands": "75c41cc34167df69e0511d38f32549b02f794f3dd919a967e548ff7e42088207"
}
study = Groups(ARCHIVE, REVISION, PINS, "ljson", "bjq", JOBS, commands, inputs, NAMES)
checked = study.checked


def export():
    summary, text = study.export()
    data = json.loads(ARCHIVE.read_bytes())
    for key, item in summary["detail"].items():
        item["elements"] = data["fixture"][key]["elements"]
        item["query"] = data["commands"][key]["Blood"][-1]
    rows = csv.reader(StringIO(text))
    out = StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow([*next(rows), "query", "output_elements"])
    for row in rows:
        detail = summary["detail"][row[0]]
        writer.writerow([*row, detail["query"], detail["elements"]])
    return summary, out.getvalue()


if __name__ == "__main__":
    study.run(__doc__)
