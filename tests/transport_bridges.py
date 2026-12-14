"""Run split control transactions through the embedded Windows and macOS entries."""

import argparse
import sys
import tempfile
from hashlib import sha256
from pathlib import Path

if not __package__:
    sys.path[0] = str(Path(__file__).resolve().parents[1])
from rune import bundle
from rune.transport import build as transport
from rune.transport import protocol as wire
from rune.transport.replay import chunks, corpus

sys.path.insert(0, str(Path(__file__).resolve().parent))
from stream_abi import StreamABI, build, linked
from stream_packets import packets


def probes():
    for name, ends, events, digest in corpus():
        for split in (False, True):
            key = (name, split)
            for payload, n, timeline in chunks(name, ends, events, split):
                yield key, payload, (n, timeline, digest)


def check(root, work):
    test = StreamABI()
    path = work / "control.kn"
    path.write_text(transport.source())
    test.assertEqual(path.read_bytes(), (root / path.name).read_bytes())
    for target, (cpu, system) in build.TARGETS.items():
        if system == "linux":
            continue
        program = "control.exe" if system == "windows" else "control"
        image = (root / target / program).read_bytes()
        bundle.check_target(image, target)
        module, storage, entry = build.module(work, path, cpu)
        bridge, _ = linked(work, cpu, system, module, storage, entry)
        test.assertEqual(image.count(bridge), 1, target)
        digests = {}
        expected = {}
        transactions = states = 0
        runs = packets(
            test,
            cpu,
            system,
            bridge,
            storage,
            probes(),
            input_size=128 << 10,
            output_size=192 << 10,
            steps=120_000_000,
            sessions=True,
        )
        for key, _, (n, ends, digest), reply, status in runs:
            test.assertEqual(status, 0, key)
            wire.snapshots(reply, ends, n)
            digests.setdefault(key, sha256()).update(reply[wire.REPLY.size :])
            expected[key] = digest
            transactions += 1
            states += n
        test.assertEqual({k: v.hexdigest() for k, v in digests.items()}, expected)
        test.assertEqual((len(digests), states), (166, 15258))
        print(target, transactions, states, flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("kits", type=Path)
    args = cli.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        check(args.kits, Path(folder))
