"""Replay Metal and ZeroLang and count x86-64 instructions in two factor loops."""
import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path
import re
import struct
import subprocess
import tempfile
import zipfile

from evaluation.matched.cases import TASKS, cases
from evaluation.residues.indexed import SOURCES, archived, digest, require

IMAGES = (
    "88f714b4b87eba0919ca05f4e60fd83da50d66a1dfbb3f96983361f6648401f5",
    "8754dbda8334bd61616a94e61739074621e9e59badb2ecdcb36bc24bc28f0c8e",
)
# First procedure line, first loop line, first statement after this loop.
ROWS = {"totient": (26, 33, 37), "factors": (71, 78, 82)}
TRACE = re.compile(rb"^Trace \d+: \S+ \[[0-9a-f]+/([0-9a-f]+)/")


def execute(command, task, folder):
    batch = cases(task)
    args = [str(list(TASKS).index(task)), *(s for s, _ in batch)]
    result = subprocess.run([*command, *args], cwd=folder, timeout=30, check=True,
                            capture_output=True)
    expected = "".join(f"{answer}\n" for _, answer in batch).encode()
    require(not result.stderr and result.stdout == expected, task)


def zero_loop(folder, task):
    # The study's non-PIE binary has the same 80-byte loop in q2 and q5.
    # Match the exact text and count one execution at every instruction
    # in the guard and every taken copy of the body.
    with zipfile.ZipFile("docs/bench-linux.zip") as archive:
        raw = archive.read("native/0")
    require(sha256(raw).hexdigest() == archived()["entries"]["ZeroLang"]["tool"],
            "unrecognized ZeroLang executable")
    start = {"totient": 0x40457c, "factors": 0x40833a}[task]
    pos = start-0x400000
    code = raw[pos:pos+80]
    require(sha256(code).hexdigest() ==
            "8d04ecbc73be317e3dd5b6c49b791a7185f53c02c998084029ecd4779a3e99fd",
            "unexpected ZeroLang loop")
    image = folder/"zero"
    image.write_bytes(raw)
    image.chmod(0o700)
    log = folder/"zero.trace"
    execute(["qemu-x86_64-static", "-one-insn-per-tb", "-d", "exec,nochain",
             "-dfilter", f"{start:#x}+80", "-D", log, image], task, folder)
    visits = Counter(pc-start for pc in addresses(log))
    guard = (0, 4, 5, 9, 12, 13, 15, 18, 21, 22, 32, 35, 36, 39, 42, 45, 47)
    body = (53, 57, 58, 62, 65, 66, 68, 71, 75)
    require(set(visits) == set(guard+body), "incomplete ZeroLang trace")
    for group in (guard, body):
        require(len({visits[pc] for pc in group}) == 1, "unexpected branch")
    return len(code), visits[0], visits[53], visits[15]+visits[68], sum(visits.values())


def addresses(log):
    with log.open("rb") as stream:
        for line in stream:
            match = TRACE.match(line)
            require(match is not None, "unexpected trace record")
            yield int(match[1], 16)


def count(folder, image, task, rows):
    raw = image.read_bytes()
    entry = int.from_bytes(raw[24:32], "little")
    first, start, stop = [rows[line] for line in ROWS[task]]
    log = folder/"trace"
    execute(["qemu-x86_64-static", "-one-insn-per-tb", "-d", "exec,nochain",
             "-D", log, image], task, folder)
    visits = Counter()
    for n, pc in enumerate(addresses(log)):
        if n == 0:
            base = pc-entry
        offset = pc-base
        require(0 <= offset < len(raw), "outside suite")
        visits[offset] += 1
    require(visits[first] == len(cases(task)), "procedure calls")
    require(raw[offset:offset+2] == b"\x0f\x05", "missing exit syscall")
    loop = {pc: hits for pc, hits in visits.items() if start <= pc < stop}
    divisions = sum(hits for pc, hits in loop.items()
                    if raw.startswith((b"\xf7\xf1", b"\x48\xf7\xf9"), pc))
    return stop-start, visits[start], visits[rows[ROWS[task][1]+1]], divisions, sum(loop.values())


def replay(folder, compilers):
    with zipfile.ZipFile(SOURCES) as archive:
        source = archive.read("kn/Suite.kn")
        zero = archive.read("0/Suite.0")
        require(sha256(zero).hexdigest() == archived()["entries"]["ZeroLang"]["sources"]["Suite.0"],
                "ZeroLang source drift")
    pin = archived()["entries"]["Metal"]["sources"]["Suite.kn"]
    require(sha256(source).hexdigest() == pin, "source drift")
    (folder/"Suite.kn").write_bytes(source)
    results = {}
    for compiler, pin in zip(compilers, IMAGES, strict=True):
        image = folder/"suite"
        subprocess.run([compiler.resolve(), "build", "Suite.kn", "--io", "--opt", "--map",
                        "-o", image], cwd=folder, check=True, timeout=30)
        require(digest(image) == pin, "unrecognized compiler output")
        rows = {line: pos for pos, line in struct.iter_unpack(
            "<QQ", image.with_suffix(".kmap").read_bytes()[48:-8])}
        for task in TASKS:
            execute([image], task, folder)
        for task in ROWS:
            results.setdefault(task, []).append(count(folder, image, task, rows))
    print("task,build,bytes,tests,updates,divisions,instructions")
    for task, (old, new) in results.items():
        require(old[1:3] == new[1:3] and old[3] == old[1]+old[2] and new[3] == new[1], task)
        require(old[0]-new[0] == 68 and old[4] > new[4], task)
        peer = zero_loop(folder, task)
        require(old[1:4] == peer[1:4], "different loop visits")
        for name, row in zip(("previous", "current", "ZeroLang"), (old, new, peer), strict=True):
            print(task, name, *row, sep=",")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous", type=Path)
    parser.add_argument("current", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        replay(Path(tmp).resolve(), (args.previous, args.current))
