"""Whole-process differential checks of the three 64-column distance programs."""
from itertools import combinations, product
from pathlib import Path
import random
import struct
import subprocess
import tempfile

from evaluation.distance.inputs import expected
from evaluation.distance.test_distance import matrix

ROOT = Path(__file__).resolve().parents[1]


def cases():
    rng = random.Random(148031)
    yield [bytes(seq) for n in range(6) for seq in product(b"ab",repeat=n)]
    # Both orientations, empty inputs, byte values above 127 and several
    # nearly identical strings whose edits fall across stripe boundaries.
    sizes = (0,1,2,31,62,63,64,65,66,95,126,127,128,129,190,191,192,193,255,256,257)
    random_bytes = [bytes(rng.randrange(1,256) for _ in range(n)) for n in sizes]
    yield random_bytes
    yield list(reversed(random_bytes))
    yield [b"z"*n for n in sizes] + [b"z"*n+b"ab" for n in (0,62,63,64,127,128,191)]
    long = bytes(range(1,129))*8
    yield [long, b"", b"z"*1024, long[1:], long[:63]+b"x"+long[64:], long[::-1], long]
    # The pair stream must flush more than one result buffer.
    yield [bytes([n+1])*3 for n in range(128)]


def check(commands, words):
    anchor = expected(words)
    if max(map(len,words)) <= 257:
        full = b"".join(f"{matrix(a,b)}\n".encode() for a,b in combinations(words,2))
        if anchor != full:
            raise AssertionError("oracle disagreement")
    for command in commands:
        result = subprocess.run([*command,*words],capture_output=True,timeout=15)
        if (result.returncode,result.stdout,result.stderr) != (0,anchor,b""):
            raise AssertionError((command,result.returncode,len(words),result.stderr[:160]))
    return anchor.count(b"\n")


def mapped_pair(work, src, arch):
    files, traces = [], []
    for compiler, flags in ((ROOT/"kern-cross", []), (ROOT/"build/kern-head", []),
                            (ROOT/"build/kern-scalar", ["--opt"]), (ROOT/"build/kern-vector", ["--opt"]),
                            (ROOT/"build/kern-stream", ["--opt"]), (ROOT/"kern-cross", ["--opt"])):
        path = work/f"{src}-{arch}-{compiler.name}-{len(files)}"
        args = [compiler, "build", ROOT/f"evaluation/distance/{src}.kn",
                "--io", "--no-solver", "--target", arch, *flags, "-o"]
        subprocess.run([*args, path, "--map"], check=True)
        subprocess.run([*args, work/"plain"], check=True)
        if path.read_bytes() != (work/"plain").read_bytes():
            raise AssertionError(("map changed code", path))
        rows = list(struct.iter_unpack("<QQ", path.with_suffix(".kmap").read_bytes()[48:-8]))
        if not rows or any(a >= b for (a,_),(b,_) in zip(rows, rows[1:])):
            raise AssertionError(("invalid source offsets", path))
        traces.append([line for _,line in rows])
        files.append(path)
    if any(t != traces[0] for t in traces):
        raise AssertionError(("changed source rows", src, arch))
    print(arch, src, "prior, direct, scalar, vector, stream and optimized bytes", *(files[i].stat().st_size for i in (1,0,2,3,4,5)))
    return files


def run(work):
    commands = []
    for arch, prefix in (("x86_64",[]),("aarch64",["qemu-aarch64-static"])):
        for src in ("distance","blocks","buffered"):
            commands.extend([*prefix,path] for path in mapped_pair(work,src,arch))
    c = work/"blocks-c"
    subprocess.run(["cc","-O3","-Wall","-Wextra","-Werror",ROOT/"evaluation/distance/blocks.c",
                    "-o",c],check=True)
    commands.extend([[c],[ROOT/"bench/rust/target/release/blocks"]])
    pairs = sum(check(commands, words) for words in cases())
    for command in commands:
        bad = subprocess.run([*command,"a","x"*1025],capture_output=True,timeout=10)
        if bad.returncode == 0 or bad.stdout:
            raise AssertionError((command,"oversize word accepted"))
    print(len(commands), "executables,",pairs,"distances each, invalid lengths rejected")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as tmp:
        run(Path(tmp))
