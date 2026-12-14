"""Build deterministic desktop replay kits. Publish only sizes and input receipts."""
import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
import shutil
import tempfile

from native.desktop.build import ROOT, TARGETS, build
from native.desktop.replay import replay
from rune.hello.build import compose, SPEC

LO, HI = -(2**63), 2**63-1
EDGE = (LO, -1, 0, 1, 99, 100, 101, HI)
TRIPLES = ((LO, 0, HI), (HI, -1, LO), (6, 3, 6), (2, 2, 2), (2, 3, 0), (2, 0, 1))


def programs(cpu, work):
    compact, specs = ROOT / "bench/compact", ROOT / "examples/specs"
    yield "clamp", compact/"clamp.kn", specs/"clamp.kn", [([x], min(max(x, 0), 100)) for x in EDGE]
    yield "interval", compact/"between.kn", specs/"between.kn", [
        ((a, b, c), int(a <= b <= c)) for a, b, c in TRIPLES]
    yield "median", ROOT/"examples/sensors.kn", specs/"median.kn", [
        (xs, sorted(xs)[1]) for xs in TRIPLES]
    yield "odd", ROOT/f"examples/ports/odd-{cpu}.kn", specs/"odd.kn", [
        ([x], (2*x+1-LO) % (1 << 64) + LO) for x in EDGE]
    yield "lights", compose(work), SPEC, [
        ([0, 0, 0, 1, 0, 160, 116], 1), ([1, 0, 0, 2, 0, 0, 0], 0),
        ([1, 0, 0, 4, 7, 0, 0], 1), ([1, 160000, 0, 0, 5, 0, 0], 180000),
        ([0, 0, 0, 1, 6, 146, 106], 1), ([0, 0, 0, 1, 6, 145, 106], 0),
        ([0, 0, 0, 0, 6, HI, LO], 0), ([1, 160000, 0, 0, 8, 0, 0], 160000)]


def word_programs(cpu):
    specs = ROOT / "examples/specs"
    # Disjoint damage across all three inputs, one shared error and
    # individual positions covering the high and low ends of a word.
    examples = (*TRIPLES, (43, 40, 46), (43, 42, 43), (LO, HI, -1), (-1, 0, LO))
    yield "vote-bits", ROOT/f"examples/ports/vote-bits-{cpu}.kn", specs/"vote-bits.kn", [
        ((x, y, z), (x & y) | (x & z) | (y & z)) for x, y, z in examples]
    yield "mask", ROOT/"examples/mask.kn", specs/"mask.kn", [
        ((x, y, m), y ^ ((x ^ y) & m)) for x, y, m in examples]


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def checks(good):
    tail = [0]*(len(good[0][0])-1)
    invalid = [[], [*tail, 0, 0], *[[bad, *tail] for bad in ("-", "+1", "1x", HI+1, LO-1)]]
    return [(args, 0, result) for args, result in good] + [(args, 64, None) for args in invalid]


def manifest(target, cases):
    return (json.dumps(dict(target=target, programs=cases), indent=2)+"\n").encode()


def prepare(target, folder, run_linux=True):
    cpu, system = TARGETS[target]
    folder.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT/"native/desktop/replay.py", folder/"replay.py")
    cases = []
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        work = Path(tmp)
        for name, source, spec, good in (*programs(cpu, work), *word_programs(cpu)):
            flags = ("--order", "--no-solver") if name in ("vote-bits", "mask") else ()
            output = folder / (name + (".exe" if system == "windows" else ""))
            build(source, spec, output, target, flags)
            image = output.read_bytes()
            build(source, spec, work / "repeat", target, flags)
            if image != (work / "repeat").read_bytes():
                raise ValueError(f"{target} {name} differs on repeat")
            cases.append(dict(name=output.name, bytes=len(image), sha256=digest(output),
                              source_sha256=digest(source), spec_sha256=digest(spec), cases=checks(good)))
    path = folder / "cases.json"
    path.write_bytes(manifest(target, cases))
    if run_linux and system == "linux":
        count = replay(folder, target, ["qemu-aarch64-static"] if cpu == "aarch64" else [])
        print(f"{target} passed {count} cases")
    print(target, digest(path), flush=True)
    return [[target, row["name"], row["bytes"], row["sha256"], row["source_sha256"],
             row["spec_sha256"], digest(path)] for row in cases]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", choices=sorted(TARGETS))
    parser.add_argument("--build-only", action="store_true",
                        help="defer Linux execution to the native replay jobs")
    parser.add_argument("--out", type=Path, default=ROOT/"build/desktop")
    args = parser.parse_args()
    rows = []
    for target in [args.target] if args.target else sorted(TARGETS):
        rows.extend(prepare(target, args.out / target, not args.build_only))
    name = (args.target or "desktop") + ".csv"
    with (args.out / name).open("w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["target", "program", "bytes", "sha256", "source_sha256", "spec_sha256", "cases_sha256"])
        writer.writerows(rows)


if __name__ == "__main__":
    main()
