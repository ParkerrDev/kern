"""Check the linked Windows and macOS stream entries with the complete corpus."""

import argparse
import sys
import tempfile
from pathlib import Path

if not __package__:
    sys.path[0] = str(Path(__file__).resolve().parents[1])
from rune import bundle
from rune.playback import build as playback
from rune.playback import cases, replay

sys.path.insert(0, str(Path(__file__).resolve().parent))
from stream_abi import StreamABI, build, linked
from stream_packets import packets


def check(root, work):
    probes = list(cases.cases())
    test = StreamABI()
    path = work / "playback.kn"
    path.write_text(playback.source())
    test.assertEqual(path.read_bytes(), (root / path.name).read_bytes())
    for target, (cpu, system) in build.TARGETS.items():
        if system == "linux":
            continue
        exe = "playback.exe" if system == "windows" else "playback"
        image = (root / target / exe).read_bytes()
        bundle.check_target(image, target)
        module, storage, entry = build.module(work, path, cpu)
        bridge, _ = linked(work, cpu, system, module, storage, entry)
        test.assertEqual(image.count(bridge), 1, target)
        passed = rejected = 0
        replies = packets(
            test,
            cpu,
            system,
            bridge,
            storage,
            probes,
            input_size=128 << 10,
            output_size=512 << 10,
            steps=500_000_000,
        )
        for name, _, expected, output, status in replies:
            replay.verify(name, expected, output, status)
            if expected is None:
                rejected += 1
            else:
                passed += 1
        test.assertEqual((passed, rejected), (186, 46))
        print(target, passed, rejected, flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("kits", type=Path)
    args = cli.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        check(args.kits, Path(folder))
