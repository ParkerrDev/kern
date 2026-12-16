"""Replay all 18 archived bawk jobs with chunked Metal programs."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import struct
import subprocess
import tempfile

import fields
from call_registers import replay_model
from stream_fields import ROOT, build, check, request, targets
from evaluation.blood.published import SANDBOX
from evaluation.cli import awk, field_pairs, paired, sparse_fields, thresholds, words
from evaluation.cli import fields as original


def coverage():
    # Count exact input and command matches once, even across releases.
    # This checks the archive inventory. Only the jobs run below supply
    # new execution evidence for this invocation.
    cases = {}
    jobs = 0
    for study in (sparse_fields, field_pairs, words, thresholds, original, awk):
        report = json.loads(study.ARCHIVE.read_bytes())
        if report["commands"] != study.commands():
            raise ValueError((study.ARCHIVE, "commands changed"))
        for key, job in report["commands"].items():
            if job["SlopLang"][0] != "/lfields":
                continue
            identity = (report["inputs"][job["stdin"]]["sha256"],
                        tuple(job["Blood"]), tuple(job["SlopLang"]))
            expected = report["fixture"][key]
            if cases.setdefault(identity, expected) != expected:
                raise ValueError((key, "conflicting reference results"))
            jobs += 1
    if (jobs, len(cases)) != (101, 74):
        raise ValueError((jobs, len(cases)))
    print(jobs, "archived field jobs,", len(cases), "distinct inputs and command pairs")


def numeric(work, name):
    # These two programs have no vector operations. Keep Wasm scalar.
    source = ROOT / "examples/streams" / (name+".metl")
    commands = {}
    for cpu in build.CPUS:
        exe = work / (name+"-"+cpu)
        build.build(source, exe, cpu+"-linux", chunks=True, input_limit=3)
        commands[cpu] = [exe] if cpu == "x86_64" else ["qemu-aarch64-static", exe]
    module = work / (name+".wasm")
    subprocess.run([build.COMPILER, "build", source, "--io", "--stream", "--chunks",
                    "--target", "wasm32", "-o", module], check=True)
    subprocess.run(["wasm-validate", module], check=True)
    commands["scalar"] = ["node", ROOT / "tests/stream_blocks.mjs", module, str(64 << 20), "3"]
    if name == "progression":
        for n in (0, 1, 2, 33, 10000000, 10000001, 0xffffffff):
            result = f"{n*(n-1)}\n".encode() if n <= 10000000 else None
            check(commands, name, struct.pack("<I", n), result)
        width = 4
    else:
        for w, h in ((1, 1), (73, 17), (16384, 1), (0, 1), (1, 0), (1, 16385), (16385, 1)):
            result = fields.plot(w, h) if 0 < w <= 16384 and 0 < h <= 16384 else None
            check(commands, name, struct.pack("<II", w, h), result)
        width = 8
    valid = struct.pack("<I", 1) * (width // 4)
    for n in (*range(1, width), width+1):
        check(commands, name, (valid+b"!")[:n], None)
    return commands


def ordered(path, key, expected):
    # paired.verify already checked the permitted unordered result. Also
    # require Metal to preserve first appearance, including repeated keys.
    if key not in ("count", "freq", "groupby"):
        return expected
    with path.open("rb") as src:
        if key == "freq":
            keys = dict.fromkeys(word for row in src for word in row.split())
        elif key == "count":
            keys = dict.fromkeys(row.partition(b"\t")[0] for row in src)
        else:
            keys = dict.fromkeys(row.split(b"\t", 6)[5] for row in src)
    groups = dict(row.rsplit(b"\t", 1) for row in expected.splitlines())
    if keys.keys() != groups.keys() or len(groups) != expected.count(b"\n"):
        raise ValueError((key, "unexpected group set"))
    return b"".join(k+b"\t"+groups[k]+b"\n" for k in keys)


def replay(work, bawk):
    coverage()
    replay_model(work, "StreamArithmetic", {
        "propext, Quot.sound": "closed defaultSum",
        "propext, Classical.choice, Quot.sound": "readStep step palette row",
    })
    archive = json.loads(awk.ARCHIVE.read_bytes())
    if [paired.digest(bawk), bawk.stat().st_size] != archive["binaries"]["bawk"]:
        raise ValueError("wrong bawk release")
    if awk.commands() != archive["commands"] or len(awk.JOBS) != 18:
        raise ValueError("archived commands changed")
    peer = ["bwrap", *SANDBOX, "--ro-bind", bawk.resolve(strict=True), "/bawk"]
    inputs, fixture = awk.inputs(work)
    if inputs != archive["inputs"] or fixture != archive["fixture"]:
        raise ValueError("input digests or GNU awk outputs changed")
    queries = targets(work, chunks=True, output_limit=64 << 20)
    for key, job in archive["commands"].items():
        path = work / job["stdin"]
        with path.open("rb") as src:
            expected = subprocess.run([*peer, *job["Blood"]], stdin=src, timeout=180,
                                      stdout=subprocess.PIPE, check=True).stdout
        paired.verify(expected, key, fixture[key])
        expected = ordered(path, key, expected)
        if key in awk.PROGRAMS:
            commands = numeric(work, awk.PROGRAMS[key])
            data = path.read_bytes()
        else:
            commands = queries
            data = request(job["SlopLang"][1:], path.read_bytes())
        check(commands, key, data, expected)
        print(key, len(commands), "targets", len(expected), "bytes", sha256(expected).hexdigest(),
              flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--blood", type=Path, required=True, help="path to pinned bawk 0.1.1")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        replay(Path(tmp), args.blood)
