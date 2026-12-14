"""Shape one paragraph, feed its atoms to greedy and print exclusive UTF-8 ends."""
import argparse
from pathlib import Path
from struct import pack, unpack_from
from subprocess import run
from tempfile import TemporaryDirectory

from rune.font.fixture import HERE, ROOT, bank, build, request, responses

UNIT = 16384


def build_greedy(folder, arch):
    src = Path(folder) / "greedy.kn"
    lib = HERE.parent / "greedy"
    src.write_bytes((lib / "greedy.kn").read_bytes() + (lib / "wrap.kn").read_bytes())
    exe = src.with_suffix("." + arch)
    run([ROOT / "kern-cross", "build", src, "--target", arch, "--io", "-o", exe],
        timeout=45, check=True)
    return exe


def breaks(command, cases):
    data = bytearray()
    for clusters, width, anywhere in cases:
        data.extend(pack("<3i", len(clusters), round(width*UNIT), anywhere))
        for *_, advance, kind, soft in clusters:
            data.extend(pack("<3i", advance, kind, soft))
    result = run(command, input=data, capture_output=True, check=True, timeout=20)
    offset = 0
    for clusters, _, _ in cases:
        n, = unpack_from("<i", result.stdout, offset)
        ends = unpack_from(f"<{n}i", result.stdout, offset+4)
        yield [clusters[i-1][1] if i else 0 for i in ends]
        offset += (n+1)*4
    if offset != len(result.stdout):
        raise ValueError("extra line records")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("font", type=Path)
    parser.add_argument("pixels", type=float)
    parser.add_argument("width", type=float)
    parser.add_argument("text")
    parser.add_argument("--anywhere", action="store_true")
    parser.add_argument("--arch", choices=("x86_64", "aarch64"), default="x86_64")
    args = parser.parse_args()
    with TemporaryDirectory() as folder:
        font = build(folder, args.arch)
        greedy = build_greedy(folder, args.arch)
        data = bank([args.font.read_bytes()]) + request(args.text, args.pixels)
        (_, clusters), = responses([font], data)
        ends, = breaks([greedy], [(clusters, args.width, args.anywhere)])
        print(*ends)


if __name__ == "__main__":
    main()
