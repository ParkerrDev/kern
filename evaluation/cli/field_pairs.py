"""Compare literal column lookups in three lfields builds and Blood bawk."""
from decimal import Decimal
from hashlib import sha256
import os
from pathlib import Path
import random
import subprocess

from evaluation.cli import paired

ARCHIVE = Path("bench/cli-field-pairs.json")
# All Slop builds use this compiler. Their sources are pinned separately.
REVISION = "51be72bb2765883ad0255b5d1a308ea43ae83867"
NAMES = (*paired.NAMES, "Previous", "Scan")
PINS = {
    "sources": "d69ddb280701eb306ee65a8050fa592de815e09a61bdaa7bfac3b7a2e0b0c5c2",
    "compiler_image": "9a3791140273b8a49c4831ceb9aa5199bfe18c1df09d31a1229477d7a6e1f6ed",
    "binaries": "e1955a07b9ca95931ab44a3f3e54d6413cefcb7a964dc6f2f001c5b215f9ba1d",
    "inputs": "e346abe8ff96f5657913db0533413a7a6f9109ce34b68f88fcc22ad6492443a9",
    "fixture": "33ece3b1c8d481a09b0db709c0a766bf29d104ae398e8cda0e512977d47532f7",
    "commands": "f0afe45cb9489c0e46619b6fbafaefafebfee2b54fd8986f02624f53d8164355",
}
WIDTHS = {"two": 2, "four": 4, "twelve": 12, "mixed": 23, "decimal": 4}
JOBS = {
    "two-late": ("two", "sumgt 1 2 0", "$2>0 {s+=$1} END {print s+0}"),
    "two-early": ("two", "sumgt 2 1 0", "$1>0 {s+=$2} END {print s+0}"),
    "four-late": ("four", "sumgt 1 4 0", "$4>0 {s+=$1} END {print s+0}"),
    "four-early": ("four", "sumgt 4 1 0", "$1>0 {s+=$4} END {print s+0}"),
    "twelve-late": ("twelve", "sumgt 1 12 0", "$12>0 {s+=$1} END {print s+0}"),
    "twelve-early": ("twelve", "sumgt 12 1 0", "$1>0 {s+=$12} END {print s+0}"),
    "same": ("twelve", "sumgt 12 12 5", "$12>5 {s+=$12} END {print s+0}"),
    "ordered": ("twelve", "sums 1 12", "{a+=$1;b+=$12} END {print a+0,b+0}"),
    "reversed": ("twelve", "sums 12 1", "{a+=$12;b+=$1} END {print a+0,b+0}"),
    "repeated": ("four", "sums 4 4", "{a+=$4;b+=$4} END {print a+0,b+0}"),
    "above": ("four", "above 4 4 1 45", "$4>4 && $1>45"),
    "forward": ("four", "above 1 45 4 4", "$1>45 && $4>4"),
    "fractions": ("decimal", "above 4 4.25 1 -0.125", "$4>4.25 && $1>-0.125"),
    "ascending": ("decimal", "above 1 -0.125 4 4.25", "$1>-0.125 && $4>4.25"),
    "negative": ("decimal", "above 2 -38.5 2 -14.25", "$2>-38.5 && $2>-14.25"),
    "mean": ("four", "mean 1 4", "{s[$1]+=$4;n[$1]++} END {for(k in s)print k,s[k]/n[k]}"),
    "sparse": ("mixed", "sumgt 8 21 9900", "$21>9900 {s+=$8} END {print s+0}"),
    "dense": ("mixed", "sumgt 17 19 -9900", "$19>-9900 {s+=$17} END {print s+0}"),
    "interior": ("mixed", "sumgt 18 5 0", "$5>0 {s+=$18} END {print s+0}"),
    "rotated": ("mixed", "sums 20 6", "{a+=$20;b+=$6} END {print a+0,b+0}"),
}


def commands(jobs=JOBS, names=NAMES):
    cases = {k: dict(stdin=name, SlopLang=["/lfields", *args.split()],
                    Scan=["/scan", *args.split()],
                    Previous=["/previous", *args.split()],
                    Blood=["/bawk", "-F", "\t", "-v", "OFS=\t", awk])
             for k, (name, args, awk) in jobs.items()}
    return {k: {side: cmd[side] for side in cmd if side in names or side == 'stdin'}
            for k, cmd in cases.items()}


def generate(path, name, width):
    if name == "decimal":
        rng = random.Random(572930)
        rows = 131072
        with path.open("xb") as f:
            for i in range(rows):
                values = []
                for j in range(width):
                    sign = "-" if rng.getrandbits(1) else ""
                    n = (i+j) % 9 + 1
                    values.append(f"{sign}{rng.randrange(87)}.{rng.randrange(10**n):0{n}d}")
                f.write(("\t".join(values)+"\n").encode())
        return rows
    if width == 23:
        rng = random.Random(2946877)
        rows = 98304
        with path.open("xb") as f:
            for i in range(rows):
                values = (str(rng.randrange(-10000, 10001)).encode() for _ in range(width))
                f.write(b"\t".join(values))
                if i+1 < rows:
                    f.write(b"\n")
        return rows
    block = b"".join(b"\t".join(str((i*101+j*103) % 173-86).encode()
                                for j in range(width))+b"\n" for i in range(8192))
    path.write_bytes(block*48)
    return 8192*48


def expected(path, name, cases=JOBS):
    jobs = {k: args.split() for k, (source, args, _) in cases.items() if source == name}
    sums = {k: [0, 0] for k in jobs}
    groups = {}
    selected = {k: bytearray() for k in jobs}
    thresholds = {k: [(int(col), Decimal(value)) for col, value in zip(args[::2], args[1::2], strict=True)]
                  for k, (op, *args) in jobs.items() if op == "above"}
    parse = Decimal if name == "decimal" else int
    with path.open("rb") as stream:
        for raw in stream:
            row = [0, *map(parse, raw.decode().split("\t"))]
            for k, (op, *args) in jobs.items():
                if op == "sumgt":
                    if row[int(args[1])] > int(args[2]):
                        sums[k][0] += row[int(args[0])]
                elif op == "sums":
                    for i, col in enumerate(args):
                        sums[k][i] += row[int(col)]
                elif op == "above":
                    if all(row[col] > cutoff for col, cutoff in thresholds[k]):
                        selected[k].extend(raw)
                        if not raw.endswith(b"\n"):
                            selected[k].extend(b"\n")
                elif op == "mean":
                    groups.setdefault(row[1], []).append(row[4])
                else:
                    raise ValueError(op)
    result = {}
    for key, (op, *_) in jobs.items():
        if op == "mean":
            rows = [b"%d\t%.6g" % (k, sum(v)/len(v)) for k, v in groups.items()]
            output = b"\n".join(sorted(rows))+b"\n"
        elif op == "above":
            output = bytes(selected[key])
        elif op == "sums":
            output = b"%d\t%d\n" % tuple(sums[key])
        else:
            output = b"%d\n" % sums[key][0]
        result[key] = dict(sha256=sha256(output).hexdigest(), count=output.count(b"\n"), unordered=op=="mean")
    return result


def inputs(work, jobs=JOBS):
    files, fixture = {}, {}
    for name, width in WIDTHS.items():
        src = work/name
        rows = generate(src, name, width)
        files[name] = dict(size=src.stat().st_size, rows=rows, sha256=paired.digest(src))
        fixture.update(expected(src, name, jobs))
    for key, cmd in commands(jobs).items():
        with (work/cmd["stdin"]).open("rb") as stream:
            raw = subprocess.check_output(["gawk", *cmd["Blood"][1:]], stdin=stream,
                                          env={"LC_ALL": "C", "PATH": os.defpath}, timeout=60)
        paired.verify(raw, key, fixture[key])
    return files, fixture


class WithPrevious(paired.Study):
    def build(self, work, frozen):
        tools, pins, info = super().build(work, frozen)
        for name, src in self.baselines(work, frozen):
            exe = tools[name] = work/name
            pins[src] = info["sources"][name] = paired.digest(src)
            subprocess.run([frozen/"slop", "build", src, *self.flags, "-o", exe], check=True)
            pins[exe] = paired.digest(exe)
            info["binaries"][name] = [pins[exe], exe.stat().st_size]
        return tools, pins, info

    def baselines(self, work, frozen):
        return [("previous", frozen/"utilities/prior.kn")]


class FieldPairs(WithPrevious):
    def baselines(self, work, frozen):
        # Isolate the column scan by retaining the earlier decimal parser.
        prior = frozen/"utilities/prior.kn"
        new = (frozen/"utilities/lfields.kn").read_bytes()
        old = prior.read_bytes()
        start, end = b"  # Compare decimal fractions", b"  proc nextInt("
        scan = work/"scan.kn"
        scan.write_bytes(new[:new.index(start)] + old[old.index(start):old.index(end)] + new[new.index(end):])
        return [("previous", prior), ("scan", scan)]


study = FieldPairs(ARCHIVE, REVISION, PINS, "lfields", "bawk", JOBS, commands, inputs, NAMES)


if __name__ == "__main__":
    study.run(__doc__)
