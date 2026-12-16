"""Check one field processor against the Linux utility's independent fixtures."""
import argparse
from hashlib import sha256
import json
import re
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

import fields
from call_registers import replay_model

ROOT = Path(__file__).resolve().parents[1]
sys.path[0] = str(ROOT)  # Keep tests/native.py out of the native package.
from native.stream import build

TASK = ROOT / "utilities/stream_fields.kn"
OPS = {"pick": b"P", "sums": b"S", "above": b"A", "sumgt": b"G", "mean": b"M",
       "count": b"C", "eq": b"E", "like": b"L", "sum": b"S"}
LIMIT = 16 << 20


def request(args, raw):
    words = args[0] == "-w"
    verb, *terms = args[1:] if words else args
    header = [OPS[verb], *(x.encode() if isinstance(x, str) else x for x in terms)]
    return (b"W\t" if words else b"") + b"\t".join(header) + b"\n" + raw


def targets(work):
    commands = {}
    flags = ["--io", "--stream", "--no-solver"]
    for cpu in build.CPUS:
        exe = work / cpu
        subprocess.run([build.COMPILER, "check", TASK, *flags, "--target", cpu], check=True)
        build.build(TASK, exe, cpu+"-linux", input_limit=3*LIMIT, output_limit=2*LIMIT)
        commands[cpu] = [exe] if cpu == "x86_64" else ["qemu-aarch64-static", exe]
    modules = []
    for mode in ([], ["--simd"]):
        path = work / ("simd.wasm" if mode else "scalar.wasm")
        args = [TASK, *flags, "--target", "wasm32", *mode]
        subprocess.run([build.COMPILER, "check", *args], check=True)
        subprocess.run([build.COMPILER, "build", *args, "-o", path], check=True)
        subprocess.run(["wasm-validate", path], check=True)
        modules.append(path)
    commands["wasm"] = ["node", ROOT / "tests/stream_fields.mjs", *modules, str(2*LIMIT)]
    return commands


def check(commands, label, data, expected):
    want = (2, b"") if expected is None else (0, expected)
    for target, cmd in commands.items():
        result = subprocess.run(cmd, input=data, capture_output=True, timeout=90)
        if result.stderr or (result.returncode, result.stdout) != want:
            raise AssertionError((target, label, data[:100], result.returncode,
                                  result.stderr[:400], result.stdout[:100], want[0], want[1][:100]))


def cases():
    for suite in (fields.cases, fields.summaries, fields.sparse_columns,
                  fields.threshold_cases, fields.paired_columns,
                  fields.word_cases, fields.large):
        for args, raw, expected in suite():
            command = args[1:] if args and args[0] == "-w" else args
            if not command or command[0] not in OPS:
                continue
            # S takes one or more columns. LF terminates the header.
            if command[0] == "sum" and len(command) != 2:
                continue
            if any(b"\n" in (arg.encode() if isinstance(arg, str) else arg) for arg in command[1:]):
                continue
            yield args, request(args, raw), expected
    for n in (4096, 4097):
        token = b"#"*n
        line = b" "*65535 + b"7"*n
        yield "pattern size", b"W\tL\t1\t"+token+b"\n"+line, line+b"\n" if n == 4096 else None
    for bad in (b"W\tP\n", b"W\tW\t1\n", b"W\tS\t0\n", b"W\tC\t1\t1\n", b"E\t1\n",
                b"W\tA\t1\t2\t3\t0\n1 x", b"W\tM\t2\t1\n3", b"W\tG\t2\t1\t4\n0"):
        yield "invalid header or missing column", bad, None
    yield "short row", b"W\tP\t2\t1\t2\na b\nx\n \t", b"b a b\n x \n  \n"
    yield "binary", b"W\tL\t1\t?##\n\0" + b"50\tX\n?ab", b"\0" + b"50\tX\n"
    yield "tab in pattern", b"W\tE\t1\tx\ty\nx\ty", b""
    for size in (LIMIT//2, LIMIT//2+1):
        key = b"x" * size
        yield "key bytes", b"M\t1\t2\n"+key+b"\t6", key+b"\t6\n" if size == LIMIT//2 else None
    yield "mean missing key", b"M\t2\t1\n5", None
    yield "mean empty key", b"M\t2\t1\n5\t", b"\t5\n"
    yield "rounding", b"M\t1\t2\na\t1\na\t0\na\t0\nb\t-1\nb\t0", b"a\t0.333333\nb\t-0.5\n"
    yield "exponent", b"M\t1\t2\na\t2000000\na\t1", b"a\t1e+06\n"
    for bad in (b"", b"P\t1", b"X\t1\n", b"P\t0\n", b"S\t4097\n", b"G\t1\t1\n",
                b"A\t1\t0\n1\nbad\n", b"P\t1\nOK\n"+b"x"*(LIMIT+1)+b"\n"):
        yield "malformed", bad, None
    for tail in (b"", b"\n"):
        row = b"x"*LIMIT
        yield "max record", b"P\t1\n"+row+tail, row+b"\n"
    yield "binary", b"P\t3\t1\t3\n\xff\t\t\0\r", b"\0\r\t\xff\t\0\r\n"
    yield "extrema", b"S\t1\t2\n-9223372036854775808\t9223372036854775807", (
        b"-9223372036854775808\t9223372036854775807\n")
    yield "capacity", b"P"+b"\t1"*64+b"\n"+b"x"*(LIMIT//32), None


def sessions(work):
    # 587 and 16040 have the same low 18 bits of the IEEE CRC.
    def frame(raw):
        return struct.pack("<I", len(raw)) + raw

    messages = [
        (b"M\t1\t2\n587\t2\n16040\t4\n587\t-1", b"587\t0.5\n16040\t4\n"),
        (b"S\t1\n-2", b"-2\n"),
        (b"M\t1\t2\n16040\t5\n587\t1", b"16040\t5\n587\t1\n"),
        (b"M\t1\t2\n", b""),
        (b"W\tC\t1\n587 x\n16040 x\n587", b"587 2\n16040 1\n"),
        (b"E\t2\tOK\na\tOK", b"a\tOK\n"),
        (b"W\tL\t2\t?\nx  z", b"x  z\n"),
        (b"P\t1\t2\nx y", b"x y\t\n"),
    ]
    for cpu in build.CPUS:
        exe = work / ("session-"+cpu)
        build.build(TASK, exe, cpu+"-linux", session=True)
        cmd = [exe] if cpu == "x86_64" else ["qemu-aarch64-static", exe]
        check({cpu: cmd}, "session", b"".join(frame(req) for req, _ in messages),
              b"".join(frame(resp) for _, resp in messages))


def replay(work, commands, bawk):
    from evaluation.blood.published import SANDBOX
    from evaluation.cli import field_pairs, sparse_fields, paired, words, word_inputs

    peer = ["bwrap", *SANDBOX, "--ro-bind", bawk.resolve(strict=True), "/bawk"]
    for suite, widths, count in ((sparse_fields, sparse_fields.SIZES, 12),
                                 (field_pairs, field_pairs.WIDTHS, 20),
                                 (words, word_inputs.ROWS, 15)):
        archive = json.loads(suite.ARCHIVE.read_bytes())
        if [paired.digest(bawk), bawk.stat().st_size] != archive["binaries"]["bawk"]:
            raise ValueError("expected the archived bawk release")
        if suite.commands() != archive["commands"]:
            raise ValueError("commands changed")
        if suite is words:
            inputs, outputs = word_inputs.inputs(work)
            if inputs != archive["inputs"] or outputs != archive["fixture"]:
                raise ValueError("whitespace tables or expected results changed")
        checked = 0
        for name, width in widths.items():
            path = work / (name if suite is words else name+".tsv")
            if suite is sparse_fields:
                suite.generate(path, *width)
            elif suite is field_pairs:
                suite.generate(path, name, width)
            if paired.digest(path) != archive["inputs"][name]["sha256"]:
                raise ValueError((name, "input changed"))
            raw = path.read_bytes()
            for key, job in archive["commands"].items():
                if job["stdin"] != name:
                    continue
                expected = subprocess.run([*peer, *job["Blood"]], input=raw, timeout=60,
                                          stdout=subprocess.PIPE, check=True).stdout
                paired.verify(expected, key, archive["fixture"][key])
                args = job["SlopLang"][1:]
                if suite is words and key == "count":
                    keys = dict.fromkeys(re.findall(rb"[^ \t]+", row)[1] for row in raw.splitlines())
                    groups = dict(row.rsplit(b" ", 1) for row in expected.splitlines())
                    if keys.keys() != groups.keys() or len(groups) != expected.count(b"\n"):
                        raise ValueError("invalid word counts")
                    expected = b"".join(k+b" "+groups[k]+b"\n" for k in keys)
                elif key == "mean":
                    # The archive allows arbitrary key order. Require Metal to
                    # retain first occurrence order as the standalone CLI does.
                    column = int(args[1]) - 1
                    keys = dict.fromkeys(row.split(b"\t")[column] for row in raw.splitlines())
                    groups = dict(row.split(b"\t") for row in expected.splitlines())
                    if keys.keys() != groups.keys() or len(groups) != expected.count(b"\n"):
                        raise ValueError("invalid groups")
                    expected = b"".join(k+b"\t"+groups[k]+b"\n" for k in keys)
                check(commands, key, request(args, raw), expected)
                checked += 1
                print(name, key, len(raw), sha256(expected).hexdigest(), flush=True)
        if checked != count:
            raise AssertionError((suite.ARCHIVE, checked))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--blood", type=Path, help="replay three studies with the pinned bawk")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        replay_model(work, "StreamFields", {
            "propext": "partialLine finalRecord trackInsert reset",
            "propext, Quot.sound": "join lastLF extend framing partition required billionths",
            "propext, Classical.choice, Quot.sound": "room carry insertBounds",
        })
        commands = targets(work)
        sessions(work)
        count = rejected = 0
        for label, data, expected in cases():
            check(commands, label, data, expected)
            count += 1
            rejected += expected is None
        print(count, "cases including", rejected, "errors per build on Linux x86-64, emulated Arm64 and two Wasm profiles",
              flush=True)
        if args.blood:
            replay(work, commands, args.blood)


if __name__ == "__main__":
    main()
