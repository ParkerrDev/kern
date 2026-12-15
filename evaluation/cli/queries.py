"""Replay variable JSON Lines queries through SlopLang ljson and Blood bjq."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from evaluation.cli.paired import NAMES as NAMES, Study, digest

ARCHIVE = Path("bench/cli-queries.json")
REVISION = "b3096c6ca02527209bbcc4b5fa253b7c5f1b8c9b"
JOBS = {
    "length": ("access", ["count"], ["-s", "length"]),
    "errors": ("access", ["count", "status", "400"], ["-s", "map(select(.status >= 400)) | length"]),
    "first": ("access", ["first", "id"], ["-s", ".[0].id"]),
    "last": ("access", ["last", "id"], ["-s", ".[-1].id"]),
    "sum": ("access", ["sum", "ms"], ["-s", "map(.ms) | add"]),
    "name": ("access", ["raw", "user.name"], ["-r", ".user.name"]),
    "select": ("access", ["pick", "status", "400", "user.id", "path", "ms"],
               ["-c", "select(.status >= 400) | {id: .user.id, path, ms}"]),
    "samples": ("sensor", ["count"], ["-s", "length"]),
    "freeze": ("sensor", ["count", "temp", "0"], ["-s", "map(select(.temp >= 0)) | length"]),
    "begin": ("sensor", ["first", "seq"], ["-s", ".[0].seq"]),
    "end": ("sensor", ["last", "seq"], ["-s", ".[-1].seq"]),
    "total": ("sensor", ["sum", "temp"], ["-s", "map(.temp) | add"]),
}


def commands():
    return {key: dict(stdin=source, SlopLang=["/ljson", *args], Blood=["/bjq", *query])
            for key, (source, args, query) in JOBS.items()}


def access(out):
    # Match the published record and byte counts. Vary order, whitespace,
    # spelling and optional fields independently of the two query tools.
    count, size = 150000, 22705322
    codes = (200, 200, 204, 304, 200, 200, 401, 200, 404, 200, 500, 200, 503)
    methods = ("GET", "GET", "POST", "DELETE", "PUT", "PATCH")
    remaining = size
    with out.open("xb") as stream:
        for i in range(count):
            key = i * 31 % 56781
            user = dict(id=key, name="user" + str(key % 3000))
            if i % 41 == 7:
                user["name"] = 't"é\\st' + str(key)
            elif i % 43 == 6:
                del user["name"]
            if i % 3 == 2:
                user = dict(reversed(user.items()))
            pairs = list(dict(id=i, user=user, status=codes[i % len(codes)], path=f"/api/v{i%7}/docs/{i%6149}",
                              ms=i * 61 % 361, method=methods[i % len(methods)], trace="!").items())
            offset = i % len(pairs)
            row = dict(pairs[offset:] + pairs[:offset])
            if i % 19 == 7:
                row["region"] = None
            if i % 37 == 8:
                row["tags"] = [1, "a"]
            if i % 53 == 3:
                row["extra"] = {"id": i + 9}
            separators = [(',', ':'), (', ', ': '), (',', ': '), (', ', ':')][i % 4]
            payload = json.dumps(row, ensure_ascii=i % 2 == 0, separators=separators).encode() + b"\n"
            if i % 157 == 42:
                payload = payload.replace(b'"name"', b'"n\\u0061me"')
            trace = (f"{(i*2654435761)%2**32:08x}" * 5).encode()
            width = remaining - size * (count - 1 - i) // count - len(payload) + 1
            payload = payload.replace(b'"!"', b'"' + trace[:max(0, width)] + b'"')
            stream.write(payload)
            remaining -= len(payload)
    if remaining:
        raise ValueError("access log length changed")
    return count


def sensor(out):
    count = 65536
    with out.open("xb") as stream:
        for i in range(count):
            row = {"seq": 123456 + i, "temp": (i * 347 % 811) - 319, "zone": i % 73}
            if i % 2:
                row = dict(reversed(row.items()))
            stream.write(json.dumps(row, separators=(",", ":")).encode() + b"\n")
    return count


def oracle(path, source):
    hashes = {key: sha256() for key, job in JOBS.items() if job[0] == source}
    records = Counter()

    def add(key, value):
        hashes[key].update(value + b"\n")
        records[key] += 1

    length = matches = total = 0
    first = last = None
    with path.open("rb") as stream:
        for raw in stream:
            row = json.loads(raw)
            last = row["id" if source == "access" else "seq"]
            if length == 0:
                first = last
            length += 1
            if source == "sensor":
                total += row["temp"]
                matches += row["temp"] >= 0
                continue
            total += row["ms"]
            add("name", row["user"].get("name", "null").encode())
            if row["status"] >= 400:
                matches += 1
                project = dict(id=row["user"]["id"], path=row["path"], ms=row["ms"])
                add("select", json.dumps(project, separators=(",", ":")).encode())
    keys = (("length", "errors", "first", "last", "sum") if source == "access"
            else ("samples", "freeze", "begin", "end", "total"))
    for key, result in zip(keys, (length, matches, first, last, total), strict=True):
        add(key, str(result).encode())
    return {k: dict(count=records[k], sha256=h.hexdigest()) for k, h in hashes.items()}


def inputs(work):
    files, fixture = {}, {}
    for name, generate in (("access", access), ("sensor", sensor)):
        path = work / name
        rows = generate(path)
        files[name] = dict(size=path.stat().st_size, rows=rows, sha256=digest(path))
        fixture.update(oracle(path, name))
    return files, fixture


PINS = {
    "compiler_image": "0549a9552466c23fd1bf0bad00cdf5dd0cc70173a6c0f1b84dd52cd82a774c27",
    "sources": "f89fe918777be88c25c92cb7c1fc45d1f48e9cec66bc69cd3e23efa49b573213",
    "binaries": "b106eb286c070a3ad408e6f7b9e598e9db4c5bc693a09e5ad18401237f15475d",
    "inputs": "d8ebaf61eaeb90c1ee23f6fc84fa85dbec81786f9d3e04b4b0e83bafc907e952",
    "fixture": "9f58faf38295d1c540efcb10e9317f8952d9688e35927f2b50684eda8f361995",
    "commands": "7325f26c0b02358159fbd32b77ca31abdb924991c403b25a03770c2a7c79431d"
}
study = Study(ARCHIVE, REVISION, PINS, "ljson", "bjq", JOBS, commands, inputs)
checked = study.checked
export = study.export

if __name__ == "__main__":
    study.run(__doc__)
