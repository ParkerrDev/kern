"""Run the Kern access-plan checker on public device misuse traces."""
import argparse
import json
from pathlib import Path
import struct
import subprocess
import tempfile

import trial as t

CODES = ("", "alloc", "launch", "read", "write", "barrier", "sync", "free")


def encode(trace):
    data = bytearray()
    for op, *args in trace:
        if len(args) > 2:
            raise ValueError("too many fields")
        data += struct.pack("<III", CODES.index(op), *(args+[0, 0])[:2])
    return bytes(data)


def probe(command, raw, expected):
    res = subprocess.run(command, input=raw, capture_output=True, timeout=10)
    ok = expected == "OK"
    text = (expected + "\n").encode()
    t.require((res.returncode, res.stdout, res.stderr) ==
              ((0, text, b"") if ok else (2, b"", text)), f"{expected}: {res!r}")
    return dict(input_sha256=t.digest(raw), exit=res.returncode, diagnostic=expected)


def controls(command):
    extras = [
        ([["write", 0, 31], ["read", 0, 0]], "RACE"),
        ([["read", 18, 0], ["read", 18, 31], ["write", 18, 0]], "RACE"),
        ([["read", 0], ["write", 0, 0], ["read", 0]], "OK"),
        ([["read", 0], ["write", 0, 1]], "RACE"),
        ([["read", 0], ["barrier", 32], ["write", 0, 1]], "OK"),
        ([["write", 1023, 32]], "BOUNDS"),
        ([["write", 1024, 1]], "BOUNDS"),
        ([["launch", 1]], "LIFETIME"),
        ([["sync"], ["launch", 1], ["write", 0, 0]], "OK"),
        ([["barrier", 33]], "BARRIER"),
    ]
    for actions, result in extras:
        probe(command, encode([["alloc", 1024], ["launch", 32], *actions, ["sync"], ["free"]]), result)
    for trace, result in [
            ([["alloc", 0]], "BOUNDS"), ([["alloc", 1048577]], "BOUNDS"),
            ([["alloc", 8], ["launch", 0]], "BOUNDS"), ([["alloc", 8]], "LIFETIME"),
            ([["alloc", 8], ["read", 0]], "LIFETIME"), ([["free"]], "LIFETIME")]:
        probe(command, encode(trace), result)
    for size in range(12):
        probe(command, bytes(size), "FORMAT")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("binary", type=Path)
    ap.add_argument("--emulate", action="store_true")
    args = ap.parse_args()
    cmd = (["qemu-aarch64-static"] if args.emulate else [])+[args.binary]
    result = dict(scored=False, device_launch=False, emulated=args.emulate,
                  binary_sha256=t.digest(args.binary.read_bytes()), cases={})
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp)
        for c in t.cases()[14:17]:
            row = t.fixture(c, out, None)
            ident = row["case_id"]
            traces = json.loads((out / (ident+".in")).read_bytes())
            expected = json.loads((out / (ident+".expected")).read_bytes())
            cases = [probe(cmd, encode(trace), want)
                     for trace, want in zip(traces, expected, strict=True)]
            result["cases"][ident] = dict(fixture=row["fixture_digest"], checks=cases)
    controls(cmd)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
