"""Replay the CLI suite and count instructions between the second byte load and the next test."""
import argparse
from collections import Counter
import gzip
from hashlib import sha256
import json
from pathlib import Path
import struct
import subprocess
import tempfile
import zipfile

from evaluation.matched.cases import TASKS, cases
from evaluation.residues.factors import addresses, execute
from evaluation.residues.indexed import SOURCES, digest, require

STUDY = Path("docs/matched-runs/20261217T000237243988Z.json.gz")
IMAGES = {
    "x86_64": (
        "8754dbda8334bd61616a94e61739074621e9e59badb2ecdcb36bc24bc28f0c8e",
        "31322a741177f59599988f1a689d610798f9250795614cdd672f05a5ae1eee55",
    ),
    "aarch64": (
        "cece78711b2fbe70c7a2cd39d29bd9578dfaa58ea3ba5224b20a1722d334e20e",
        "2269aa14a2af18b26bbbf555c16d8ab278787b691a02a09fc88d444eba0061d1",
    ),
}


def trace(folder, command, start, end, common, taken, skipped):
    log = folder/"edit.trace"
    execute([*command[:-1], "-one-insn-per-tb", "-d", "exec,nochain",
             "-dfilter", f"{start:#x}+{end-start}", "-D", log, command[-1]], "edit", folder)
    visits = Counter(addresses(log))
    pairs = Counter(a != b for s, _ in cases("edit")
                    for a in s[:len(s)//2] for b in s[len(s)//2:])
    expected = Counter({pairs.total(): common})
    expected[pairs[True]] += taken
    expected[pairs[False]] += skipped
    require(visits[start] == pairs.total() and all(start <= pc < end for pc in visits),
            (start, end, visits))
    require(Counter(visits.values()) == expected, (expected, visits))
    return end-start, pairs.total(), pairs[True], visits.total()


def metal(folder, compiler, arch, new):
    image = folder/"suite"
    subprocess.run([compiler.resolve(), "build", "Suite.kn", "--target", arch,
                    "--io", "--opt", "--map", "-o", image], cwd=folder, check=True, timeout=30)
    require(digest(image) == IMAGES[arch][new], "unrecognized suite")
    rows = {line: pc for pc, line in struct.iter_unpack(
        "<QQ", image.with_suffix(".kmap").read_bytes()[48:-8])}
    arm = arch == "aarch64"
    for task in TASKS:
        execute(["qemu-aarch64-static", image] if arm else [image], task, folder)
    # Discover the PIE bias on one short input. Reserve a fixed guest
    # address range on Arm so the filtered replay uses the same bias.
    command = [f"qemu-{arch}-static", *(["-R", "4G"] if arm else [])]
    log = folder/"entry.trace"
    small = subprocess.run([*command, "-d", "exec,nochain", "-D", log, image, "47", "a"],
                           check=True, capture_output=True, timeout=30)
    require(small.stdout == b"1\n" and not small.stderr, "entry probe")
    base = next(addresses(log)) - int.from_bytes(image.read_bytes()[24:32], "little")
    if arm:
        prefix, counts = (16, (6, 0, 0)) if new else (28, (6, 8, 1))
    else:
        prefix, counts = (7, (5, 0, 0)) if new else (13, (4, 4, 0))
    return trace(folder, [*command, image], base+rows[770]-prefix, base+rows[772], *counts)


def replay(folder, compilers):
    entries = json.loads(gzip.decompress(STUDY.read_bytes()))["entries"]
    require(entries["Metal"]["tool"] == IMAGES["x86_64"][0], "different timed baseline")
    with zipfile.ZipFile(SOURCES) as archive:
        source = archive.read("kn/Suite.kn")
    require(sha256(source).hexdigest() == entries["Metal"]["sources"]["Suite.kn"], "source drift")
    (folder/"Suite.kn").write_bytes(source)
    print("target,build,bytes,comparisons,unequal,instructions", flush=True)
    for arch in IMAGES:
        for new, compiler in enumerate(compilers):
            counts = metal(folder, compiler, arch, new)
            print(arch, "after" if new else "before", *counts, sep=",", flush=True)
    with zipfile.ZipFile("docs/bench-linux.zip") as archive:
        raw = archive.read("native/0")
    require(sha256(raw).hexdigest() == entries["ZeroLang"]["tool"], "unrecognized ZeroLang")
    image = folder/"zero"
    image.write_bytes(raw)
    image.chmod(0o700)
    counts = trace(folder, ["qemu-x86_64-static", image], 0x407e4d, 0x407e84, 8, 7, 0)
    print("x86_64", "ZeroLang", *counts, sep=",")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous", type=Path)
    parser.add_argument("current", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(dir="build") as temp:
        replay(Path(temp).resolve(), (args.previous, args.current))
