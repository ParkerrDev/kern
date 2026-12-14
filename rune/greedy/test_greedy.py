"""Compare all lines in order, preserving byte boundaries and final empty lines."""
from pathlib import Path
from struct import pack, unpack_from
from subprocess import run
from tempfile import TemporaryDirectory

from rune.harness import ROOT, TARGETS, programs

HERE = Path(__file__).parent


def request(width, anywhere, atoms):
    return pack("<3i", len(atoms), width, anywhere) + b"".join(pack("<3i", *a) for a in atoms)


def cases():
    for line in (HERE / "reference.kn").read_text().splitlines():
        _, name, _, *fields, _ = line.split()
        data = list(map(int, fields))
        if name.startswith("atoms"):
            atoms, ends = [], [0]
            previous = 0
            for end, advance, kind in zip(*[iter(data[1:])]*3, strict=True):
                atoms.append((advance, kind, int(previous == 1 and kind == 0)))
                ends.append(end)
                previous = kind
            assert data[0] == len(atoms)
        else:
            _, mode, width = name.split("_")
            # The shaper supplies one placeholder byte for empty text.
            expected = [ends.index(end) for end in data] if atoms else [0]
            yield name, request(int(width)*1024, int(mode), atoms), expected


def replay(command):
    tests = list(cases())
    assert len(tests) == 308
    tests += [
        ("exact", request(8, 1, [(4,0,0), (4,0,0), (1,0,0)]), [2,3]),
        ("zero", request(0, 1, [(0,0,0), (4,0,1), (4,0,0)]), [2,3]),
        ("word", request(5, 1, [(2,0,0), (2,0,1), (2,0,0)]), [1,3]),
        ("limit", request(1, 0, [(0,2,0)]*65536), [*range(1,65537),65536]),
    ]
    result = run(command, input=b"".join(t[1] for t in tests), capture_output=True,
                 check=True, timeout=10)
    assert not result.stderr
    pos = 0
    for name, _, expected in tests:
        n, = unpack_from("<i", result.stdout, pos)
        actual = unpack_from(f"<{n}i", result.stdout, pos+4)
        if list(actual) != expected:
            raise AssertionError((name, actual[:25], expected[:25]))
        pos += 4*(n+1)
    assert pos == len(result.stdout)
    bad = [b"x", pack("<3i", 65537, 0, 0), request(-1, 0, []), request(0, 2, []),
           request(1, 0, [(1,0,0)])[:-1]]
    bad += [request(3, 0, [atom]) for atom in [(-1,0,0), (0,3,0), (1,0,-1), (1,0,2)]]
    for raw in bad:
        result = run(command, input=raw, capture_output=True, timeout=5)
        assert result.returncode == 2 and result.stderr and not result.stdout
    print(f"{len(tests)} paragraphs, {len(bad)} rejections")


def main():
    source = HERE / "greedy.kn"
    for program in programs(source):
        program.check("break", [((0,3,2,6,6,1,0,1),2), ((1,3,2,6,1,0,0,0),3)])
    with TemporaryDirectory() as folder:
        src = Path(folder) / "greedy.kn"
        src.write_bytes(source.read_bytes() + (HERE / "wrap.kn").read_bytes())
        for arch, runner in TARGETS:
            binary = src.with_suffix("." + arch)
            run([ROOT / "kern-cross", "build", src, "--target", arch, "--io",
                 "-o", binary], timeout=30, check=True)
            print(arch, end=" ")
            replay([*runner, binary])


if __name__ == "__main__":
    main()
