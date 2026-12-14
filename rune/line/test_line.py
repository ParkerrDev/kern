"""Bitwise differential replay of a complete flex line, including its origins."""
from hashlib import sha256
from pathlib import Path
from struct import pack
from subprocess import run
from tempfile import TemporaryDirectory

from rune.harness import ROOT, TARGETS, programs
from rune.line.cases import encode, rows

HERE = Path(__file__).parent
DIGEST = "954a1930493007c3ba8ce99dda47b0efee45d5c93d4ef0ae616e0fa03ff9917b"


def source():
    def read(name):
        return (HERE / (name + ".kn")).read_text()
    return read("layout") + read("rules") + "task {\n" + "".join(
        read(name) for name in ("storage", "solve", "main")) + "}\n"


def checks(command, data):
    def replay(raw, expected=None):
        result = run(command, input=raw, capture_output=True, timeout=10)
        if result.returncode or result.stderr or expected is not None and result.stdout != expected:
            raise AssertionError((result.returncode, result.stderr, result.stdout[:80]))
        return result.stdout

    child = (640, -1, -1, 1024, 1024, 0, 0)
    replay(encode(64*34, 128, [child]*3), pack("<6f", 10, 0, 10, 12, 10, 24))
    replay(encode(64*64, 128, [child]*3), pack("<6f", 20, 0, 20, 22, 20, 44))
    replay(encode(64*19, 128, [child]*3), pack("<6f", 5, 0, 5, 7, 5, 14))
    replay(encode(0, 0, [child]*4096), bytes(4096*8))
    bad = [b"\0", encode(1, 0, []), pack("<3i", 4097, 0, 0),
           encode(-1, 0, [child]), encode(1, -1, [child]), encode(1, 0, [child])[:-1],
           encode(1, 0, [(0, 2, 1, 0, 0, 0, 0)])]
    for i in range(7):
        item = list(child)
        item[i] = -2
        bad.append(encode(1, 0, [child, item]))
    for raw in bad:
        result = run(command, input=raw, capture_output=True, timeout=5)
        if result.returncode != 2 or result.stdout or b"flex" not in result.stderr:
            raise AssertionError((raw, result))
    output = replay(data)
    if sha256(output).hexdigest() != DIGEST:
        raise AssertionError(sha256(output).hexdigest())
    print(f"{len(output)//8} widths and origins, 4 boundary rows, {len(bad)} rejections")


def main():
    for program in programs(HERE / "rules.kn", main=(HERE / "main_rules.kn").read_bytes()):
        program.check("freeze", [((2,1,-1,0,0,0),0), ((0,2,3,4,0,0),3), ((1,1,4,3,1,1),1)])
    data = b"".join(encode(*r) for r in rows())
    with TemporaryDirectory() as folder:
        src = Path(folder) / "line.kn"
        src.write_text(source())
        for arch, runner in TARGETS:
            binary = src.with_suffix("." + arch)
            run([ROOT / "kern-cross", "build", src, "--target", arch, "--io",
                 "-o", binary], timeout=30, check=True)
            print(arch, end=" ")
            checks([*runner, binary], data)


if __name__ == "__main__":
    main()
