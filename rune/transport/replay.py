"""Exercise a persistent control process using the captured Rune state digests."""

import argparse
import json
import platform
import subprocess
import sys
from hashlib import sha256
from pathlib import Path

from . import protocol as wire
from .cases import PENDING, traces

HERE = Path(__file__).resolve().parent
REVISION = "6310d14246e7dc3955f74990ef5604388c18e086"


def corpus():
    report = json.loads((HERE / "reference.json").read_bytes())
    if report["revision"] != REVISION:
        raise ValueError("wrong Rune revision")
    digests = report["digests"]
    inputs = sha256(wire.LENGTH.pack(len(digests)))
    for label, ends, events in traces(report["ends"]):
        inputs.update(wire.LENGTH.pack(len(PENDING.get(label, ()))))
        inputs.update(wire.request(ends, events)[4:])
        yield label, ends, events, digests.pop(label)
    if inputs.hexdigest() != report["input_sha256"]:
        raise ValueError("control inputs differ from the recorded Rune run")
    if digests:
        raise ValueError("missing control traces")


def chunks(name, ends, events, split):
    cut = len(PENDING.get(name, ()))
    if cut:
        for msg, n in group((), events[:cut], split):
            yield msg, n, ()
    for msg, n in group(ends, events[cut:], split):
        yield msg, n, ends


def group(ends, events, split):
    if not split:
        yield wire.request(ends, events), len(events)
        return
    yield wire.request(ends, ()), 0
    # Cross transaction boundaries immediately, then send longer bursts.
    for start, stop in ((0, 1), (1, 2), (2, 5), (5, 17), (17, len(events))):
        batch = events[start:stop]
        if batch:
            yield wire.request((), batch), len(batch)


def check(command):
    total = states = 0
    for name, ends, events, expected in corpus():
        for split in (False, True):
            records = list(chunks(name, ends, events, split))
            data = b"".join(wire.framed(msg) for msg, _, _ in records)
            run = subprocess.run(
                command, input=data, timeout=15, check=False, capture_output=True
            )
            if run.returncode or run.stderr:
                raise ValueError(f"{name} failed with status {run.returncode}")
            offset = 0
            result = sha256()
            for _, n, timeline in records:
                size = wire.REPLY.size + n * wire.SNAP.size
                if run.stdout[offset : offset + 4] != wire.LENGTH.pack(size):
                    raise ValueError(f"{name} reply length")
                offset += 4
                reply = run.stdout[offset : offset + size]
                wire.snapshots(reply, timeline, n)
                result.update(reply[wire.REPLY.size :])
                offset += size
            if result.hexdigest() != expected or offset != len(run.stdout):
                raise ValueError(f"control trace differs for {name}, split={split}")
        total += 1
        states += len(events)
    if (total, states) != (83, 7629):
        raise ValueError("incomplete control corpus")
    return {"sequences": total, "snapshots": states, "passes": 2}


def host(qemu=False):
    arch = platform.machine().lower()
    cpu = {"amd64": "x86_64", "arm64": "aarch64"}.get(arch, arch)
    system = {"linux": "linux", "darwin": "macos", "win32": "windows"}[sys.platform]
    if qemu:
        if (cpu, system) != ("x86_64", "linux"):
            raise ValueError("QEMU replay expects Linux x86-64")
        cpu = "aarch64"
    return f"{cpu}-{system}", ".exe" if system == "windows" else ""


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--kits", type=Path, default=Path.cwd())
    cli.add_argument("--qemu", action="store_true")
    args = cli.parse_args()
    target, suffix = host(args.qemu)
    binary = args.kits / target / ("control" + suffix)
    prefix = ["qemu-aarch64-static"] if args.qemu else []
    stats = check([*prefix, binary])
    print(
        json.dumps(
            dict(
                stats,
                target=target,
                qemu=args.qemu,
                sha256=sha256(binary.read_bytes()).hexdigest(),
            ),
            sort_keys=True,
        )
    )
