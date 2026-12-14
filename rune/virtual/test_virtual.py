"""Check the complete visible and overscan windows against Rune's extent index."""
from pathlib import Path
from struct import pack, iter_unpack
from subprocess import run
from tempfile import TemporaryDirectory

from rune.harness import ROOT, TARGETS, programs

HERE = Path(__file__).parent
SETS = [(0,0,0,0,100), (1,0,20,30,60), (12,8,4,20,4),
        (130,5,22,11,243), (129,7,0,1,1024)]


def reference():
    for row in (HERE / "reference.kn").read_text().splitlines()[2:-1]:
        sample, offset, pinned, extra, *expected = map(int, row.split())
        n, gap, lead, tail, view = SETS[sample]
        height = 16777217 if sample == 4 else 11
        heights = [71 if i%3 == 1 else height+i for i in range(n)]
        yield (n,gap,lead,tail,view,offset,pinned,extra,*heights), tuple(expected)


def encode(fields):
    return pack(f"<{len(fields)}q", *fields)


def replay(command):
    cases = list(reference())
    assert len(cases) == 240
    cases += [
        ((3,0,0,0,1,0,0,1,0,1,0), (0,1,2,0,3,0,0,1)),
        ((2,5,0,0,2,10,0,0,10,11), (10,1,1,1,1,15,11,26)),
        ((2,0,0,0,1,-2**63,1,0,5,8), (12,1,2,1,2,5,0,13)),
    ]
    n, m = 262144, 2**31-1
    total = (2*n-1)*m
    cases.append(((n,m,m,m,1,2**63-1,0,32,*([m]*n)),
                  (total+2*m-1,n,n,n,n,total,0,total)))
    raw = b"".join(encode(fields) for fields, _ in cases)
    result = run(command, input=raw, capture_output=True, check=True, timeout=15)
    assert not result.stderr
    for i, ((_, expected), actual) in enumerate(zip(cases, iter_unpack("<8q",result.stdout),strict=True)):
        if expected != actual:
            raise AssertionError((i, expected, actual))
    bad = [b"x", encode([1,0,0,0,1,0,0,0])]
    for i, value in [(0,-1), (0,n+1), (1,-1), (2,-1), (3,m+1), (4,0),
                     (4,m+1), (6,2), (7,-1), (7,33), (8,-1), (8,m+1)]:
        fields = [1,0,0,0,1,0,0,0,10]
        fields[i] = value
        bad.append(encode(fields))
    for data in bad:
        result = run(command, input=data, capture_output=True, timeout=5)
        assert result.returncode == 2 and result.stderr and not result.stdout
    print(f"{len(cases)} windows, {len(bad)} rejections")


def main():
    source = HERE / "window.kn"
    for program in programs(source):
        program.check("partition", [((0,30,10,0,1,0),20), ((1,0,5,5,10,0),1),
                                    ((1,1,15,5,10,0),0)])
    with TemporaryDirectory() as folder:
        src = Path(folder) / "virtual.kn"
        src.write_bytes(source.read_bytes() + (HERE / "index.kn").read_bytes())
        for arch, runner in TARGETS:
            binary = src.with_suffix("." + arch)
            run([ROOT / "kern-cross", "build", src, "--target", arch, "--io",
                 "-o", binary], timeout=30, check=True)
            print(arch, end=" ")
            replay([*runner, binary])


if __name__ == "__main__":
    main()
