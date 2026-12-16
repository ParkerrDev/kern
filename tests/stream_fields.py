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
       "count": b"C", "eq": b"E", "like": b"L", "sum": b"S", "sub": b"R"}
LIMIT = 16 << 20


def request(args, raw):
    words = args[0] == "-w"
    verb, *terms = args[1:] if words else args
    header = [OPS[verb], *(x.encode() if isinstance(x, str) else x for x in terms)]
    if verb == "sub":
        op, pattern, replacement = header
        header = [op, str(len(pattern)).encode(), pattern+replacement]
    return (b"W\t" if words else b"") + b"\t".join(header) + b"\n" + raw


def targets(work, *, chunks=False, output_limit=2*LIMIT):
    commands = {}
    flags = ["--io", "--stream", "--no-solver"]
    if chunks:
        flags.append("--chunks")
    for cpu in build.CPUS:
        exe = work / cpu
        subprocess.run([build.COMPILER, "check", TASK, *flags, "--target", cpu], check=True)
        build.build(TASK, exe, cpu+"-linux", input_limit=(1 << 20) if chunks else 3*LIMIT,
                    output_limit=output_limit, chunks=chunks)
        commands[cpu] = [exe] if cpu == "x86_64" else ["qemu-aarch64-static", exe]
    modules = []
    for mode in ([], ["--simd"]):
        path = work / ("simd.wasm" if mode else "scalar.wasm")
        args = [TASK, *flags, "--target", "wasm32", *mode]
        subprocess.run([build.COMPILER, "check", *args], check=True)
        subprocess.run([build.COMPILER, "build", *args, "-o", path], check=True)
        subprocess.run(["wasm-validate", path], check=True)
        modules.append(path)
    if chunks:
        for path in modules:
            commands[path.stem] = ["node", ROOT / "tests/stream_blocks.mjs", path, str(output_limit)]
    else:
        commands["wasm"] = ["node", ROOT / "tests/stream_fields.mjs", *modules, str(output_limit)]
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
    for bad in (b"R\t0\tab", b"R\t1", b"R\t-1\tab", b"R\t3\tab", b"R\t1\ta"+b"b"*4097,
                b"R\t4097\t"+b"x"*4097, b"R\t9223372036854775807\tx"):
        yield "invalid substitution", bad+b"\nx", None
    yield "binary replacement", b"R\t2\t\0\t\t\0\n\0\ta\0\t", b"\t\0a\t\0\n"
    yield "max substitution", b"R\t4096\t"+b"x"*4096+b"z"*4096+b"\n"+b"x"*4096, b"z"*4096+b"\n"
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


def splits(work):
    for size in (1, 3, 17, 127):
        native = work / "small"
        build.build(TASK, native, "x86_64-linux", chunks=True, input_limit=size, output_limit=64)
        commands = {"x86_64": [native]}
        for mode in ("scalar", "simd"):
            commands[mode] = ["node", ROOT / "tests/stream_blocks.mjs", work/(mode+".wasm"), "64", str(size)]
        for data, expected in [
                (b"W\tC\t2\n1 cat\n\t2 dog\t\n3 cat", b"cat 2\ndog 1\n"),
                (b"R\t3\tapitool\napiapi\nap\ni\napi", b"tooltool\nap\ni\ntool\n"),
                (b"M\t1\t2\nabc\t12\nabc\t-2", b"abc\t5\n"),
                (b"R\t1\txy\n"+b"x"*63, b"y"*63+b"\n"),
                (b"P\t1\n"+b"z\n"*33, None),
                (b"A\t1\t0\n"+b"1\n"*30+b"bad", None)]:
            check(commands, ("split", size), data, expected)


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
        (b"R\t2\taab\naaaa", b"bb\n"),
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


def large_replay(work, bawk):
    """Stream the original ten jobs, including the table larger than 1 GiB."""
    from evaluation.blood.published import SANDBOX
    from evaluation.cli import fields as study, paired

    archive = json.loads(study.ARCHIVE.read_bytes())
    if [paired.digest(bawk), bawk.stat().st_size] != archive["binaries"]["bawk"]:
        raise ValueError("expected the archived bawk release")
    if study.commands() != archive["commands"]:
        raise ValueError("commands changed")
    peer = ["bwrap", *SANDBOX, "--ro-bind", bawk.resolve(strict=True), "/bawk"]
    commands = targets(work, chunks=True, output_limit=64 << 20)
    prefix = work / "header"
    jobs = 0
    for name, size in study.SIZES.items():
        path = work / name
        rows = study.make_input(path, name, size)
        meta = dict(size=path.stat().st_size, rows=rows, sha256=paired.digest(path))
        if meta != archive["inputs"][name]:
            raise ValueError((name, "input changed"))
        for key, job in archive["commands"].items():
            if job["stdin"] != name:
                continue
            with path.open("rb") as src:
                expected = subprocess.run([*peer, *job["Blood"]], stdin=src, timeout=180,
                                          stdout=subprocess.PIPE, check=True).stdout
            paired.verify(expected, key, archive["fixture"][key])
            if key == "count":
                with path.open("rb") as src:
                    keys = dict.fromkeys(row.partition(b"\t")[0] for row in src)
                groups = dict(row.split(b"\t") for row in expected.splitlines())
                if keys.keys() != groups.keys() or len(groups) != expected.count(b"\n"):
                    raise ValueError("invalid groups")
                expected = b"".join(k+b"\t"+groups[k]+b"\n" for k in keys)
            prefix.write_bytes(request(job["SlopLang"][1:], b""))
            for target, cmd in commands.items():
                # Send a single request. The parent never holds the full input.
                with subprocess.Popen(["cat", prefix, path], stdout=subprocess.PIPE) as feed:
                    try:
                        run = subprocess.run(cmd, stdin=feed.stdout, capture_output=True, timeout=300)
                    finally:
                        feed.stdout.close()
                    if feed.wait() or run.returncode or run.stderr or run.stdout != expected:
                        raise AssertionError((key, target, run.returncode, run.stderr[:400],
                                              run.stdout[:100], expected[:100]))
            print("chunked", name, key, size, sha256(expected).hexdigest(), flush=True)
            jobs += 1
        path.unlink()
    if jobs != 10:
        raise AssertionError(jobs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--blood", type=Path, help="replay three studies with the pinned bawk")
    parser.add_argument("--large", action="store_true", help="replay all ten original field jobs with --blood")
    parser.add_argument("--chunks", action="store_true", help="also replay the suite with bounded input blocks")
    args = parser.parse_args()
    if args.large and not args.blood:
        parser.error("--large requires --blood")
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        if args.large:
            large_replay(work, args.blood)
            return
        replay_model(work, "StreamFields", {
            "propext": "partialLine finalRecord trackInsert reset",
            "propext, Quot.sound": "join lastLF extend framing partition required billionths",
            "propext, Classical.choice, Quot.sound": "room carry insertBounds",
        })
        commands = targets(work)
        if args.chunks:
            steps = work / "blocks"
            steps.mkdir()
            commands.update(("chunked-"+k, v) for k, v in targets(steps, chunks=True).items())
            splits(steps)
        sessions(work)
        count = rejected = 0
        for label, data, expected in cases():
            check(commands, label, data, expected)
            count += 1
            rejected += expected is None
        print(count, "cases including", rejected, "errors per build on Linux x86-64, emulated Arm64 and two Wasm profiles,",
              "buffered and chunked" if args.chunks else "buffered",
              flush=True)
        if args.blood:
            replay(work, commands, args.blood)


if __name__ == "__main__":
    main()
