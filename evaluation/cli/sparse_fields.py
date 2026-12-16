"""Compare sparse field selection with the full prefix scan and Blood bawk."""
from hashlib import sha256
import os
from pathlib import Path
import random
import subprocess

from evaluation.cli import field_pairs, paired

ARCHIVE = Path("bench/cli-sparse-fields.json")
BASE = "d25e4c4050d46d5c9a37ea783499736c302e904f"
NAMES = (*paired.NAMES, "Previous")
PINS = {
    "inputs": "d016d868fb46986f6a1e67881518136a7d8e06d3c529391425056770a4011d68",
    "fixture": "d3660d6f92dced94ef1f1b70b5be6baa6480cf1ada9e4d759edc666342cf39f2",
    "commands": "f873f5bacd10dbf6c2df2b5ddb5457c5a8b4e450d9dbbe6b3c1977fe1e7cfa80",
    "sources": "d5fcdd03f8aff6bd2f205c1b8a1fcb409edd9fc8af44d500b9a2054fc11e4ed7",
    "compiler_image": "58ded97df6d6a13909506b5d87424d7bf986a102f424c3cb1d649559e7b8ebb5",
    "binaries": "d7b977f05175ec20036f333010e932d5984116ac4fc32a7e2d5cd9e2706fda05"
}
SIZES = {"pilot": (65536, 64), "wide": (49152, 97), "long": (12288, 257)}
JOBS = {
    "reverse": ("pilot", "pick 64 1 33", "{print $64,$1,$33}"),
    "totals": ("pilot", "sums 4 34 64", "{s+=$4;t+=$34;u+=$64}END{print s,t,u}"),
    "filter": ("pilot", "above 32 0 63 0 9 0", "$32>0 && $63>0 && $9>0"),
    "dense": ("pilot", "pick 1 3 4", "{print $1,$3,$4}"),
    "repeat": ("wide", "pick 90 3 4 90 40", "{print $90,$3,$4,$90,$40}"),
    "four": ("wide", "sums 97 21 1 42", "{a+=$97;b+=$21;c+=$1;d+=$42}END{print a,b,c,d}"),
    "backward": ("wide", "above 94 0 9 0 50 0", "$94>0 && $9>0 && $50>0"),
    "prefix": ("wide", "pick 1 2 97", "{print $1,$2,$97}"),
    "tail": ("long", "pick 257 130 8 8", "{print $257,$130,$8,$8}"),
    "interior": ("long", "sums 220 2 30", "{a+=$220;b+=$2;c+=$30}END{print a,b,c}"),
    "forward": ("long", "above 1 0 111 0 255 0", "$1>0 && $111>0 && $255>0"),
    "pair": ("long", "sums 1 257", "{a+=$1;b+=$257}END{print a,b}"),
}


def commands():
    return field_pairs.commands(JOBS, NAMES)


def generate(path, rows, width):
    rng = random.Random(84329 + width)
    maximum = 99 if width == 97 else 999
    with path.open("xb") as stream:
        for i in range(rows):
            if width == 64:
                row = [((i % 4096)*17 + j*11) % 157 - 78 for j in range(width)]
            else:
                row = [rng.randint(-maximum, maximum) for _ in range(width)]
            stream.write(("\t".join(map(str, row)) + "\n").encode())


def reference(path, args):
    op, *terms = args.split()
    cols = [int(k)-1 for k in (terms[::2] if op == "above" else terms)]
    limits = list(map(int, terms[1::2])) if op == "above" else []
    sums = [0]*len(cols)
    output = bytearray()
    with path.open("rb") as stream:
        for line in stream:
            row = line[:-1].split(b"\t")
            if op == "pick":
                output.extend(b"\t".join(row[k] for k in cols) + b"\n")
            elif op == "sums":
                for i, k in enumerate(cols):
                    sums[i] += int(row[k])
            elif op == "above":
                if all(int(row[k]) > n for k, n in zip(cols, limits, strict=True)):
                    output.extend(line)
            else:
                raise ValueError(op)
    if op == "sums":
        output.extend(("\t".join(map(str, sums)) + "\n").encode())
    return dict(sha256=sha256(output).hexdigest(), count=output.count(b"\n"))


def inputs(work):
    files, fixture = {}, {}
    for name, (rows, width) in SIZES.items():
        path = work/name
        generate(path, rows, width)
        files[name] = dict(size=path.stat().st_size, rows=rows, sha256=paired.digest(path))
    for key, cmd in commands().items():
        path = work/cmd["stdin"]
        fixture[key] = reference(path, JOBS[key][1])
        with path.open("rb") as stream:
            raw = subprocess.check_output(["gawk", *cmd["Blood"][1:]], stdin=stream,
                                          env={"LC_ALL": "C", "PATH": os.defpath}, timeout=60)
        paired.verify(raw, key, fixture[key])
    return files, fixture


study = field_pairs.WithPrevious(ARCHIVE, BASE, PINS, "lfields", "bawk", JOBS, commands, inputs, NAMES)


class Grouped(paired.Study):
    def build(self, work, frozen):
        tools, pins, info = super().build(work, frozen)
        original = frozen/"original"
        pins[original] = paired.digest(original)
        image = work/"original.bin"
        subprocess.run(["objcopy", "-O", "binary", original, image], check=True)
        info["sources"]["previous_image"] = paired.digest(image)
        for name, file in (("previous", "prior.kn"), ("scan", "lfields.kn")):
            src = frozen/"utilities"/file
            exe = tools[name] = work/name
            pins[src] = info["sources"][name] = paired.digest(src)
            subprocess.run([original, "build", src, *self.flags, "-o", exe], check=True)
            pins[exe] = paired.digest(exe)
            info["binaries"][name] = [pins[exe], exe.stat().st_size]
        return tools, pins, info


def full_commands():
    return field_pairs.commands(JOBS, field_pairs.NAMES)


FULL_PINS = {
    "inputs": PINS["inputs"],
    "fixture": PINS["fixture"],
    "commands": "872f7c92f67cffdc0bcbabe8b4c57abcc04a1de2c800f41c94c86aebf1ec5a78",
    "sources": "898d62db281e54ee437d86d22d95a57aae871667b5b6b87e4b56dcb8d1b0d2a7",
    "compiler_image": "9b8739274fbfd440a1d3bb43f01af195e1d83fb88f3eaafb62f650478c65f0eb",
    "binaries": "d706be81177dd1dc1d37c4407427c8fb4f3985a76d35854e5e57c72f91b2b3d4",
}
full = Grouped(Path("bench/cli-grouped-fields.json"), BASE, FULL_PINS, "lfields", "bawk",
               JOBS, full_commands, inputs, field_pairs.NAMES)


REPEAT = full.archive.with_name("cli-grouped-fields-repeat.json")


if __name__ == "__main__":
    full.run(__doc__)
