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
       "count": b"C", "eq": b"E", "like": b"L", "sum": b"S", "sub": b"R",
       "pad": b"J", "freq": b"F", "blend": b"B", "stats": b"T"}
LIMIT = 16 << 20


def request(args, raw):
    args = [x.encode() if isinstance(x, str) else x for x in args]
    header, output = [], []
    while args and args[0].startswith(b"-"):
        flag = args.pop(0)
        if flag in (b"-w", b"--whitespace"):
            header.append(b"W")
        elif flag in (b"-d", b"-o"):
            value = args.pop(0)
            code = str(value[0]).encode() if len(value) == 1 else b""
            if flag == b"-d":
                header.extend((b"D", code))
            else:
                output = [b"O", code]
        else:
            raise ValueError(flag)
    header.extend(output)
    verb, *terms = args
    verb = verb.decode()
    header.append(OPS[verb])
    if verb == "sub" and len(terms) == 2:
        pattern, replacement = terms
        terms = [str(len(pattern)).encode(), pattern+replacement]
    return b"\t".join(header+terms) + b"\n" + raw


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
            command = args
            while command and command[0] in ("-w", "--whitespace", "-d", b"-d", "-o"):
                command = command[1 if command[0] in ("-w", "--whitespace") else 2:]
            if not command or command[0] == "bad":
                if expected is not None:
                    raise AssertionError(args)
                continue
            # S takes one or more columns. LF terminates the header.
            if command[0] == "sum" and len(command) != 2:
                continue
            if any(b"\n" in (arg.encode() if isinstance(arg, str) else arg) for arg in command[1:]):
                continue
            yield args, request(args, raw), expected
    for n in (0, 4095, 4096, 4097, 8192, 8193):
        yield "word groups", b"W\tF\n"+b"x "*n+b"y", (b"x %d\n" % n if n else b"")+b"y 1\n"
    yield "space", b"D\t32\tO\t58\tP\t2\t3\na  b", b":b\n"
    yield "zero", b"D\t0\tO\t255\tJ\t2\t2\t1\na\0b", b" b\xff a\n"
    yield "long padding", b"J\t65536\t1\nx", b" "*65535+b"x\n"
    yield "late skip", b"B\t1\t2\t3\t4\t4\tx\nbad\t-\t?\ty", b"0\n"
    yield "literal mask", b"B\t1\t2\t3\t2\t4\t#\n1\t2\t3\t5\n1\t2\t3\t#", b"2\n"
    for bad in (b"W\tD\t32\tF", b"D\t10\tF", b"D\t256\tF", b"O\t-1\tF", b"O\t10\tF",
                b"F\t", b"D\t1", b"O\t1\t", b"J\t65537\t1", b"B\t1\t2\t3\t1\t4\tx\n0\t0",
                b"T\t1\t2\nn\tk\n1\tx\n9223372036854775807\tb", b"T\t2\t1\nx\tn\nb\t2\na"):
        yield "malformed", bad+b"\n", None
    heading = b"field:sum:min:max:min_length:max_length:mean:stddev\n"
    for n in (65535, 65536, 65537):
        x = b"z"*n
        yield "key bound", b"O\t58\tT\t1\t2\nn\tk\n-2\t"+x+b"\n-2\t", (
            heading+b"n:-4:-2:-2:2:2:-2:0\nk:NA::"+x+b":0:%d:NA:NA\n" % n if n <= 65536 else None)
        yield "label bound", b"O\t58\tT\t1\t2\n"+x+b"\tk\n0\tA\n0\tAA", (
            heading+x+b":0:0:0:1:1:0:0\nk:NA:A:AA:1:2:NA:NA\n" if n <= 65535 else None)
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
                (b"W\tO\t58\tF\nx y x\ty", b"x:2\ny:2\n"),
                (b"D\t44\tJ\t4\t2\t1\na,b", b"   b,   a\n"),
                (b"B\t1\t2\t3\t2\t4\tx\n3\t4\t6\tx", b"4.5\n"),
                (b"T\t1\t2\nh\tk\n1\ta", None),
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
        (b"F\n587\t16040\t587", b"587\t2\n16040\t1\n"),
        (b"D\t44\tO\t58\tJ\t3\t2\t1\nx,y", b"  y:  x\n"),
        (b"F\nx\ty", b"x\t1\ny\t1\n"),
        (b"B\t1\t2\t1\t2\t3\tx\n1\t3\tx", b"2\n"),
        (b"B\t1\t2\t1\t2\t3\tx\n1\t3\ty", b"0\n"),
        (b"T\t1\t2\nn\tt\n-15\tlong\n-15\tword", b"field\tsum\tmin\tmax\tmin_length\tmax_length\tmean\tstddev\n"
         b"n\t-30\t-15\t-15\t3\t3\t-15\t0\nt\tNA\tlong\tword\t4\t4\tNA\tNA\n"),
        (b"W\tT\t1\t2\nn k\n1 a\n1 a", b"field sum min max min_length max_length mean stddev\n"
         b"n 2 1 1 1 1 1 0\nk NA a a 1 1 NA NA\n"),
        (b"F\nx\tx", b"x\t2\n"),
    ]
    for cpu in build.CPUS:
        exe = work / ("session-"+cpu)
        build.build(TASK, exe, cpu+"-linux", session=True)
        cmd = [exe] if cpu == "x86_64" else ["qemu-aarch64-static", exe]
        check({cpu: cmd}, "session", b"".join(frame(req) for req, _ in messages),
              b"".join(frame(resp) for _, resp in messages))


def replay(work, commands, bawk):
    from evaluation.blood.published import SANDBOX
    from evaluation.cli import field_pairs, sparse_fields, paired, thresholds, words, word_inputs

    peer = ["bwrap", *SANDBOX, "--ro-bind", bawk.resolve(strict=True), "/bawk"]
    for suite, widths, count in ((sparse_fields, sparse_fields.SIZES, 12),
                                 (field_pairs, field_pairs.WIDTHS, 20),
                                 (thresholds, field_pairs.WIDTHS, 28),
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
            # The threshold study reuses those same five files. Recheck
            # every input and command against its own archive below.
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
    parser.add_argument("--blood", type=Path, help="replay four studies with the pinned bawk")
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
            "propext, Quot.sound": "join lastLF extend framing partition required billionths padded batchTally",
            "propext, Classical.choice, Quot.sound": "room carry insertBounds doubleSpaces batchStep summaryRanges",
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
