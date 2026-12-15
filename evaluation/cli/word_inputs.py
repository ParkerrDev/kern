"""Mixed whitespace workloads for SlopLang lfields and Blood bawk."""
from collections import Counter
from hashlib import sha256
import os
import re
import subprocess

from evaluation.cli import paired

# row count, with LF terminating every record except the last
ROWS = {"log": 180000, "ragged": 120000, "wide": 45000, "long": 8192}
JOBS = {
    "first": ("log", ["pick", "1"], "{print $1}"),
    "project": ("log", ["pick", "6", "2", "4", "2"], "{print $6,$2,$4,$2}"),
    "bytes": ("log", ["sum", "5"], "{s+=$5} END {print s+0}"),
    "status": ("log", ["like", "4", "5##"], "$4~/^5[0-9][0-9]$/"),
    "filter": ("log", ["eq", "3", "WARN"], '$3=="WARN"'),
    "errors": ("log", ["sumgt", "7", "4", "399"], "$4>399 {s+=$7} END {print s+0}"),
    "count": ("log", ["count", "2"], "{n[$2]++} END {for (k in n) print k,n[k]}"),
    "missing": ("ragged", ["eq", "4", ""], '$4==""'),
    "ragged": ("ragged", ["pick", "1", "4", "8"], "{print $1,$4,$8}"),
    "late": ("wide", ["sum", "64"], "{s+=$64} END {print s+0}"),
    "reverse": ("wide", ["pick", "64", "1", "32"], "{print $64,$1,$32}"),
    "pair": ("wide", ["sums", "3", "59"], "{a+=$3;b+=$59} END {print a+0,b+0}"),
    "sparse": ("long", ["eq", "7", "WARN"], '$7=="WARN"'),
    "payload": ("long", ["sum", "3"], "{s+=$3} END {print s+0}"),
    "tail": ("long", ["pick", "8", "6"], "{print $8,$6}"),
}
PINS = {
    "inputs": "1ad0c282fcd5fcca7f6824a781e74ad48d600670895f8e0bc3f169066df564b8",
    "fixture": "3d5fffcff22bc007db316c2abe70ced330105be9f898b55d9d8b3046ba76fbc7",
    "commands": "194eb6ffa3b6b99ef7a613ed42b92d20a78efa85f99b08c8fbf0c66e67f5641f",
}
GAPS = (b" ", b"\t", b"  ", b"\t  ", b" \t", b"   \t ", b"\t\t")
SPLIT = re.compile(b"[ \t]+")


def commands():
    return {k: dict(stdin=source, SlopLang=["/lfields", "-w", *args], Blood=["/bawk", expr])
            for k, (source, args, expr) in JOBS.items()}


def make_row(name, i):
    if name == "wide":
        values = [str((i * 2137 + j * 911) % 10007 - 5000).encode() for j in range(65)]
    elif name == "long":
        values = [f"row-{i}".encode(), b"x" * (3001 + (i*67) % 2153), str(31*i).encode(),
                  b"0", b"event", f"port{i%131}".encode(), b"WARN" if i % 977 == 16 else b"OK", b"end"]
    elif name == "ragged":
        values = [f"key{j}-{i%801}".encode() for j in range(i*7 % 11)]
    else:
        code = (200, 200, 503, 404, 204, 302, 403, 500, 200, 201, 200)[i%11]
        values = [str(1780000000+i).encode(), f"edge-{i%157}".encode(), b"WARN" if i%41 == 17 else b"INFO",
                  str(code).encode(), str(i*73%10001).encode(), f"/api/v{i%6}/item/{i}".encode(),
                  str(i*61%203).encode(), "café".encode()]
    chunks = [GAPS[i%7] if i%4 else b""]
    for j, token in enumerate(values):
        if j:
            chunks.append(GAPS[(i*13+j*11+i//7)%7])
        chunks.append(token)
    if i%3 == 1:
        chunks.append(GAPS[(i//3)%7])
    return b"".join(chunks)


def output_row(args, line, cols):
    op, *fields = args
    if op == "pick":
        return b" ".join(cols[int(k)-1] if int(k)<=len(cols) else b"" for k in fields)
    if op == "like":
        return line if re.fullmatch(b"5[0-9][0-9]", cols[3]) else None
    if op == "eq":
        k = int(fields[0])
        value = cols[k-1] if k<=len(cols) else b""
        return line if value == fields[1].encode() else None
    raise ValueError(op)


def oracle(path, name):
    jobs = {k: args for k, (src, args, _) in JOBS.items() if src == name}
    sums = {k: [0]*(1 if args[0]=="sumgt" else len(args)-1)
            for k, args in jobs.items() if args[0] in ("sum", "sums", "sumgt")}
    groups = Counter()
    hashes = {k: sha256() for k in jobs}
    counts = Counter()

    def add(k, value):
        hashes[k].update(value+b"\n")
        counts[k] += 1

    with path.open("rb") as stream:
        for raw in stream:
            line = raw.removesuffix(b"\n")
            text = line.strip(b" \t")
            cols = SPLIT.split(text) if text else []
            for k, args in jobs.items():
                if args[0] == "count":
                    groups[cols[int(args[1])-1]] += 1
                elif args[0] == "sumgt":
                    if int(cols[int(args[2])-1]) > int(args[3]):
                        sums[k][0] += int(cols[int(args[1])-1])
                elif k in sums:
                    for j, col in enumerate(args[1:]):
                        sums[k][j] += int(cols[int(col)-1])
                else:
                    value = output_row(args, line, cols)
                    if value is not None:
                        add(k, value)
    for k, totals in sums.items():
        add(k, b" ".join(str(n).encode() for n in totals))
    for record in sorted(key+b" "+str(n).encode() for key, n in groups.items()):
        add("count", record)
    return {k: dict(count=counts[k], sha256=h.hexdigest(), unordered=k=="count") for k, h in hashes.items()}


def inputs(work):
    files, fixture = {}, {}
    for name, size in ROWS.items():
        path = work / name
        with path.open("xb") as out:
            for i in range(size):
                if i:
                    out.write(b"\n")
                out.write(make_row(name, i))
        files[name] = dict(size=path.stat().st_size, rows=size, sha256=paired.digest(path))
        fixture.update(oracle(path, name))
    for key, cmd in commands().items():
        with (work/cmd["stdin"]).open("rb") as stream:
            raw = subprocess.check_output(["gawk", *cmd["Blood"][1:]], stdin=stream,
                                          env={"LC_ALL": "C", "PATH": os.defpath}, timeout=60)
        paired.verify(raw, key, fixture[key])
    return files, fixture
