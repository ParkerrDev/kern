"""Compare focus transitions, prior shifts, both flows and viewport reveals."""
from pathlib import Path
from subprocess import run
from rune.harness import ROOT, programs

HERE = Path(__file__).parent
INVALID = -(2**63)


def cases():
    for line in (HERE / "reference.kn").read_text().splitlines():
        if line.startswith("  ") and line.split()[0].lstrip("-").isdigit():
            *args, expected = map(int, line.split())
            if len(args) == 4:
                yield (1, *args, 0, 0, 0, 0), expected
            else:
                yield (0, *args), expected


def main():
    run([ROOT / "kern-cross", "check", HERE / "reference.kn"], check=True, timeout=10)
    valid = list(cases())
    assert len(valid) == 360
    bad = []
    for i, value in enumerate([2, 2, -1, 2**33, -1, 101, -1, 1, 2]):
        args = [0,1,0,0,100,100,10,2,0]
        args[i] = value
        bad.append((args, INVALID))
    bad += [((1,-2**63,1,2,3,0,0,0,0),INVALID), ((1,0,-1,2,3,0,0,0,0),INVALID)]
    for program in programs(HERE / "offset.kn"):
        program.check("field scroll", valid + bad)
        print(program.arch, len(valid), "offsets and deltas,", len(bad), "rejections")


if __name__ == "__main__":
    main()
