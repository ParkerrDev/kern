"""Count guest instructions inside the exact search helper from two lfields images."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import io
from pathlib import Path
import re
import struct
import subprocess
import tempfile

from evaluation.cli.paired import verify
from evaluation.cli.sparse_fields import JOBS, SIZES, generate, reference

HERE = Path(__file__).resolve().parent
START = 0x210100
CAP = 8192
IMAGES = {
    # ELF hash, offset, helper size, helper hash
    "previous": ("a41c52d3e71ee536a1c1181d7d6c68696c8edf50b8169dd11d8303f8f13ae2a5",
                 0x8cc0, 100, "c4531b3e9f915afe61d4772e7919d30dbd1cd0de2ace870ca547ecadbf27fd99"),
    "current": ("5f54dd15a2aa955a6833d501a25b3377abed33f0483cd99c4722024665968b05",
                 0x8cc0, 336, "63d519b2b5684149a2f7dc998e90152fbe9898b1410b93869161fdb089006f9c"),
}


def cases(work):
    # Query the last column of a row from each of the x86-64 studies.
    for width in (64, 97, 257):
        path = work/str(width)
        generate(path, 1, width)
        row = path.read_bytes()[:-1]
        yield f"column-{width}", row, 9, width-2
    for n in (0, 1, 15, 16, 17, 63, 64, 65, 127, 128, 129):
        yield f"last-{n}", b"x"*max(0, n-1)+b"\xff"*(n > 0), 255, 0
    for name, text, rank in (
        ("near", b"\t"+b"x"*1023, 0),
        ("second", b"\t\t"+b"x"*1022, 1),
        ("first-block", b"\t"*1024, 16),
        ("last-in-block", b"\t"*1024, 63),
        ("next-block", b"\t"*1024, 64),
        ("every-byte", b"\t"*4096, 4095),
        ("one-in-four", b"123\t"*1024, 1023),
        ("few", b"\t"+b"x"*4095, 2),
        ("absent", b"x"*4096, 57),
        ("partial", b"x\t"*128+b"x"*7, 128),
        ("end", b"\t"*129, 129),
    ):
        yield name, text, 9, rank


def check_trace(log, code):
    blocks = re.findall(r"^0x([0-9a-f]+): *\nOBJD-T: ([0-9a-f]+)$", log, re.M)
    if not blocks or len(blocks) != log.count("OBJD-T:"):
        raise ValueError("expected one raw encoding per translation")
    sites = {}
    for pc, word in blocks:
        offset = int(pc, 16)-START
        if not (0 <= offset < len(code) and offset % 4 == 0 and
                code[offset:offset+4] == bytes.fromhex(word)):
            raise ValueError("wrong instruction bytes or address")
        sites[offset] = word
    trace = re.findall(r"^Trace \d+: .*?\[[0-9a-f]+/([0-9a-f]+)/", log, re.M)
    visits = Counter(int(pc, 16)-START for pc in trace)
    if (len(trace) != log.count("Trace ") or visits[0] != 1 or visits.keys() != sites.keys()
            or sites[int(trace[-1], 16)-START] != "c0035fd6"
            or sum(n for pc, n in visits.items() if sites[pc] == "c0035fd6") != 1):
        raise ValueError("incomplete helper trace")
    return len(trace)


def measure(folder, label, image, queries):
    digest, offset, length, fingerprint = IMAGES[label]
    code = image[offset:offset+length]
    if sha256(image).hexdigest() != digest or sha256(code).hexdigest() != fingerprint:
        raise ValueError("unrecognized utility or helper")
    (folder/"helper.bin").write_bytes(code)
    blank = b"\xa5"*(40+CAP)
    (folder/"packet.bin").write_bytes(blank)
    for cmd in (["clang", "--target=aarch64-linux-gnu", "-c", HERE/"entry.s", "-o", "entry.o"],
                ["ld.lld", "-static", "-Ttext=0x210000", "entry.o", "-o", "probe"]):
        subprocess.run(cmd, cwd=folder, check=True, timeout=20)
    probe = folder/"probe"
    template = probe.read_bytes()
    if template.count(blank) != 1:
        raise ValueError("ambiguous packet")
    results = []
    for name, raw, key, skip in queries:
        base = 13
        hits = [i for i, x in enumerate(raw) if x == key]
        answer = base + (hits[skip] if skip < len(hits) else len(raw))
        packet = struct.pack("<5Q", base+len(raw), base, len(raw), key, skip)
        packet += bytes([key])*base + raw
        if len(packet) > len(blank):
            raise ValueError("packet too large")
        probe.write_bytes(template.replace(blank, packet.ljust(len(blank), bytes([key]))))
        out = subprocess.run(["qemu-aarch64-static", "-one-insn-per-tb", "-d", "exec,nochain,in_asm",
                              "-dfilter", f"{START:#x}+{length}", "-D", "trace", "./probe"],
                             cwd=folder, check=True, capture_output=True, timeout=20)
        if out.stdout != struct.pack("<Q", answer) or out.stderr:
            raise ValueError(f"wrong result on {name}")
        results.append(check_trace((folder/"trace").read_text(), code))
    return results


def compare(old, new, work):
    queries = list(cases(work))
    before = measure(work, "previous", old, queries)
    after = measure(work, "current", new, queries)
    result = io.StringIO()
    rows = csv.writer(result, lineterminator="\n")
    rows.writerow(["case", "bytes", "key", "skip", "previous_instructions", "current_instructions"])
    for (name, raw, key, skip), first, last in zip(queries, before, after, strict=True):
        rows.writerow([name, len(raw), key, skip, first, last])
    return result.getvalue()


def check_programs(work, programs):
    # End-to-end correctness only. Keep these executions out of the
    # instruction counts, which cover just the extracted helper.
    tasks = [(SIZES[file][1], args) for file, args, _ in JOBS.values()]
    for width in (73, 129, 513):
        tasks.extend([(width, f"pick {width} 17 1 {width}"),
                      (width, f"sums {width-1} 4 21"),
                      (width, f"above {width} 0 3 0 62 0")])
    for width, args in tasks:
        path = work/f"sample-{width}"
        if not path.exists():
            generate(path, 113, width)
        expected = reference(path, args)
        for program in programs:
            run = subprocess.run(["qemu-aarch64-static", "-cpu", "cortex-a53", program, *args.split()],
                                 input=path.read_bytes(), check=True, capture_output=True, timeout=20)
            if run.stderr:
                raise ValueError("unexpected diagnostic")
            verify(run.stdout, args, expected)
    return len(tasks)*len(programs)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("previous", type=Path)
    cli.add_argument("current", type=Path)
    args = cli.parse_args()
    with tempfile.TemporaryDirectory(dir="build") as tmp:
        result = compare(args.previous.read_bytes(), args.current.read_bytes(), Path(tmp))
        runs = check_programs(Path(tmp), (args.previous, args.current))
    print(result, end="")
    if result != (HERE/"counts.csv").read_text():
        raise SystemExit("different instruction counts")
    print(runs, "whole-program output checks passed")
