"""Replay APNG cases through the actual Windows and macOS stream entries."""

import argparse
import sys
import tempfile
from pathlib import Path

# Import the native namespace before tests/native.py can shadow it.
if not __package__:
    sys.path[0] = str(Path(__file__).resolve().parents[1])
from rune import bundle
from rune.animated import replay
from rune.apng import cases, replay_apng
from rune.apng.build import source

sys.path.insert(0, str(Path(__file__).resolve().parent))
from stream_abi import StreamABI, build, linked
from stream_packets import packets


def exercise(test, cpu, system, bridge, storage, task, probes):
    cases = (p[1:] for p in probes if p[0] == task)
    draws = rejected = pixels = 0
    for name, data, expected, output, status in packets(test, cpu, system, bridge, storage, cases):
        replay.verify(task, name, data, expected, output, status)
        if expected is None:
            rejected += 1
        else:
            draws += 1
            pixels += expected[0] * expected[1]
    return draws, rejected, pixels


def check(root, work):
    probes = list(cases.cases())
    test = StreamABI()
    for target, (cpu, system) in build.TARGETS.items():
        if system == "linux":
            continue
        totals = (0, 0, 0)
        for task in replay_apng.PROGRAMS:
            exe = task + (".exe" if system == "windows" else "")
            image = (root / target / exe).read_bytes()
            bundle.check_target(image, target)
            path = work / f"{task}.kn"
            path.write_text(source(png_disposal=task == "png-disposal"))
            module, storage, entry = build.module(work, path, cpu)
            bridge, _ = linked(work, cpu, system, module, storage, entry)
            test.assertEqual(image.count(bridge), 1, target)
            stats = exercise(test, cpu, system, bridge, storage, task, probes)
            print(target, task, *stats, flush=True)
            totals = tuple(map(sum, zip(totals, stats, strict=True)))
        test.assertEqual(totals, tuple(replay_apng.STATS[k] for k in ("draws", "rejected", "pixels")))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("kits", type=Path)
    args = cli.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        check(args.kits, Path(folder))
