"""Streaming JSON field edits on access logs, sensor readings and sparse nested records."""
from hashlib import sha256
from io import StringIO
import csv
import json
from pathlib import Path

from evaluation.cli import paired, queries

ARCHIVE = Path("bench/cli-updates.json")
NAMES = ("SlopLang", "Blood", "jq")
JOBS = {
    "duration": ("access", "add", "ms", 7),
    "guest": ("access", "default", "user.name", "guest"),
    "trace": ("access", "del", "trace", None),
    "double": ("sensor", "mul", "temp", 2),
    "offset": ("sensor", "sub", "seq", 123456),
    "kind": ("sparse", "set", "meta.kind", "event"),
    "label": ("sparse", "add", "meta.title", "!"),
    "append": ("sparse", "add", "meta.tags", [1, 2]),
    "remove": ("sparse", "del", "meta.title", None),
}


def commands():
    result = {}
    for key, (source, op, path, value) in JOBS.items():
        args = ["/ljson", op, path]
        expr = f"del(.{path})"
        if op != "del":
            literal = json.dumps(value, separators=(",", ":"))
            args.append(literal)
            operator = {"set": "=", "default": "//=", "add": "|= . +", "sub": "|= . -", "mul": "|= . *"}[op]
            expr = f".{path} {operator} {literal}"
        result[key] = dict(stdin=source, SlopLang=args, Blood=["/bjq", "-c", expr], jq=["/jq", "-c", expr])
    return result


def sparse(path):
    with path.open("xb") as stream:
        for i in range(8193):
            row = {"id": i, "seq": i % 23}
            if i % 7:
                meta = {"tags": [None, [], [i, "é"]][i % 3], "kind": i % 2 == 0}
                if i % 5:
                    meta["title"] = [None, "", 'a"b', "東京\n", "\\", "💛"][i % 6]
                row["meta"] = meta
            elif i % 2:
                row["meta"] = None
            stream.write(json.dumps(row, ensure_ascii=i % 2 == 0).encode() + b"\n")
    return 8193


def reference(row, op, path, value):
    """Independent object update oracle for the fixture types."""
    parents = path.split(".")
    key = parents.pop()
    obj = row
    for name in parents:
        if obj.get(name) is None:
            if op == "del":
                return row
            obj[name] = {}
        obj = obj[name]
    old = obj.get(key)
    if op == "del":
        obj.pop(key, None)
    elif op == "set":
        obj[key] = value
    elif op == "default":
        if old is None or old is False:
            obj[key] = value
    elif op == "add":
        obj[key] = value if old is None else old + value
    elif op == "sub":
        obj[key] = old - value
    elif op == "mul":
        obj[key] = old * value
    else:
        raise ValueError(op)
    return row


def inputs(work):
    files, fixture = {}, {}
    for source, create in (("access", queries.access), ("sensor", queries.sensor), ("sparse", sparse)):
        path = work / source
        n = create(path)
        files[source] = dict(rows=n, size=path.stat().st_size, sha256=paired.digest(path))
        for key, (name, op, field, value) in JOBS.items():
            if source != name:
                continue
            digest = sha256()
            count = 0
            with path.open("rb") as stream:
                for line in stream:
                    row = reference(json.loads(line), op, field, value)
                    digest.update(json.dumps(row, ensure_ascii=False, separators=(",", ":")).encode() + b"\n")
                    count += 1
            if count != n:
                raise ValueError("unexpected row count")
            fixture[key] = dict(count=n, sha256=digest.hexdigest())
    return files, fixture


REVISION = "624a6fc60ee77a3e131d556029e2c58fd78e11bc"
PINS = {
    "compiler_image": "3bf4cca8058258fe586be33132ed353fda7f52e977a8ebd62f96a0977df525af",
    "sources": "858321c11f4f73459b73484a5bf65714f31edba84ef97a85311c92a517ee3454",
    "binaries": "3fd15fb782b59f28cf956d608a1df7a44dac0ea442481a85c32500cd1b0c8621",
    "inputs": "a8a467e05cb6b7ea12131b066a796b1b65542634256d88f8551d5b2ac70e7759",
    "fixture": "848d47ff8a3d4522ef12bbc1b8aa763eefe749dd4b6c75f3fa61b49c6d06b359",
    "commands": "e23487554f48dd7d3ecd2881c65c113105fb1b2abdc2241f348edd2bf71b7ef1"
}
study = paired.WithJq(ARCHIVE, REVISION, PINS, "ljson", "bjq", JOBS, commands, inputs, NAMES)
checked = study.checked


def export():
    summary, text = study.export()
    for key, command in commands().items():
        summary["detail"][key]["query"] = command["Blood"][-1]
    rows = csv.reader(StringIO(text))
    out = StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow([*next(rows), "query"])
    for row in rows:
        writer.writerow([*row, summary["detail"][row[0]]["query"]])
    return summary, out.getvalue()


if __name__ == "__main__":
    study.run(__doc__)
