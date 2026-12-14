"""Regenerate transport digests using the upstream AnimationControl and AnimClock."""

import argparse
import json
from hashlib import sha256
from pathlib import Path
from struct import pack

from rune.animated import capture as timing
from rune.mips import capture as mips
from rune.playback.cases import images

from .cases import PENDING, traces
from .protocol import SNAP, request

HERE = Path(__file__).resolve().parent
REF = HERE / "reference.json"


# Zero-based indices into directly observed Rune snapshots.
WITNESSES = {
    "resume": (2, 5, 7),
    "budget": (4, 6, 7),
    "atlas": (6, 9),
    "pending-wrap": (0, 1, 4),
    "pending-sum": (2, 3),
}


def observation(event, data, i):
    frame, flags, rate, seconds, deadline, prefetch, phase = SNAP.unpack_from(
        data, i * SNAP.size
    )
    waiting = prefetch == 0xFFFFFFFF
    return {
        "event": i,
        "action": event.action,
        "wall_ns": event.wall_ns,
        "value": event.value,
        "frame": frame,
        "seconds": seconds,
        "rate": rate,
        "playing": bool(flags & 1),
        "looping": bool(flags & 2),
        "deadline": None if waiting else deadline,
        "prefetch": None if waiting else prefetch,
        "clock": ("running", "paused", "resuming")[phase],
    }


def capture(source):
    clips = {name: data for _, name, data, *_ in images()}
    scanned = timing.capture(((data, 0, ()) for data in clips.values()), source)
    timelines = {k: row[0] for k, row in zip(clips, scanned, strict=True)}
    entries = list(traces(timelines))
    payload = pack("<I", len(entries)) + b"".join(
        pack("<I", len(PENDING.get(key, ()))) + request(ends, events)[4:]
        for key, ends, events in entries
    )
    results = mips.upstream(source, payload, adapter=HERE / "oracle.rs")
    offset = 0
    digests = {}
    observed = {}
    for key, ends, events in entries:
        end = offset + len(events) * SNAP.size
        digests[key] = sha256(results[offset:end]).hexdigest()
        if key in WITNESSES:
            observed[key] = [
                observation(events[i], results[offset:end], i) for i in WITNESSES[key]
            ]
        offset = end
    if len(results) != offset:
        raise ValueError("incomplete Rune capture")
    base = source / "crates/rune-image/src/animated"
    sources = {
        name: sha256((base / name).read_bytes()).hexdigest()
        for name in ("clock.rs", "control.rs", "control/timeline.rs", "scan.rs")
    }
    return {
        "revision": timing.REVISION,
        "sources": sources,
        "input_sha256": sha256(payload).hexdigest(),
        "observed": observed,
        "ends": timelines,
        "digests": digests,
    }, results


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--upstream", type=Path, default=Path(".research/rune"))
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    report, _ = capture(args.upstream.resolve())
    text = json.dumps(report, indent=2) + "\n"
    if args.check:
        if text != REF.read_text():
            raise SystemExit("control references differ")
    else:
        REF.write_text(text)
