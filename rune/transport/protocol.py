"""Binary control events and frame snapshots for a single animation view."""

from bisect import bisect_right
from math import isfinite
from struct import Struct, pack, unpack
from typing import NamedTuple

from rune.animated.protocol import MAX_FRAMES

EVENTS = 4096
HEADER = Struct("<4sII")
EVENT = Struct("<IIQQ")
REPLY = Struct("<4sI")
SNAP = Struct("<QIfddII")
INPUT = HEADER.size + 8 * MAX_FRAMES + EVENTS * EVENT.size
OUTPUT = REPLY.size + EVENTS * SNAP.size


MIN_RATE = unpack("<f", pack("<f", 0.01))[0]
LENGTH = Struct("<I")
NAMES = (
    "inspect",
    "paint",
    "play",
    "pause",
    "seek",
    "frame",
    "step",
    "rate",
    "loop",
    "freeze",
)


class Event(NamedTuple):
    action: str
    wall_ns: int
    value: int | float | bool | None = None

    def encode(self):
        if type(self.wall_ns) is not int or not 0 <= self.wall_ns < 2**63:
            raise ValueError("expected nonnegative signed wall nanoseconds")
        tag = NAMES.index(self.action)
        v = self.value
        if tag in (0, 2, 3) and v is None:
            bits = 0
        elif tag in (1, 4, 7) and type(v) in (int, float):
            bits = int.from_bytes(pack("<f" if tag == 7 else "<d", v), "little")
        elif tag == 5 and type(v) is int and 0 <= v < 2**64:
            bits = v
        elif tag == 6 and type(v) is int and -(2**63) <= v < 2**63:
            bits = v % 2**64
        elif tag in (8, 9) and type(v) is bool:
            bits = int(v)
        else:
            raise ValueError(f"invalid argument for {self.action}")
        return EVENT.pack(tag, 0, self.wall_ns, bits)


class Snapshot(NamedTuple):
    frame: int
    playing: bool
    looping: bool
    rate: float
    seconds: float
    deadline: float | None
    prefetch: int | None
    phase: str


def request(ends, events):
    if len(ends) > MAX_FRAMES or len(events) > EVENTS:
        raise ValueError("too many frames or events")
    last = 0.0
    for end in ends:
        if not isfinite(end) or end < 0 or len(ends) > 1 and end <= last:
            raise ValueError("expected increasing frame ends")
        last = end
    return (
        HEADER.pack(b"KTC1", len(ends), len(events))
        + b"".join(pack("<d", t) for t in ends)
        + b"".join(event.encode() for event in events)
    )


def framed(payload):
    return LENGTH.pack(len(payload)) + payload


def snapshots(data, ends, count):
    if len(data) != REPLY.size + count * SNAP.size or REPLY.unpack_from(data) != (
        b"KTR1",
        count,
    ):
        raise ValueError("invalid playback state reply")
    result = []
    for frame, flags, rate, t, deadline, prefetch, phase in SNAP.iter_unpack(
        data[REPLY.size :]
    ):
        running, loop = flags & 1, flags >> 1
        if (
            (ends and frame != min(bisect_right(ends, t), len(ends) - 1))
            or loop > 1
            or phase > 2
            or not MIN_RATE <= rate <= 64
            or not isfinite(t)
            or t < 0
            or (ends and t > ends[-1])
            or (len(ends) == 1 and t != 0)
            or not isfinite(deadline)
        ):
            raise ValueError("invalid playback state")
        if prefetch == 0xFFFFFFFF:
            if deadline != 0:
                raise ValueError("deadline without prefetch")
            deadline = prefetch = None
        elif (
            phase != 0
            or not running
            or len(ends) < 2
            or prefetch != (frame + 1) % len(ends)
            or (not loop and prefetch == 0)
        ):
            raise ValueError("invalid prefetch")
        result.append(
            Snapshot(
                frame,
                bool(running),
                bool(loop),
                rate,
                t,
                deadline,
                prefetch,
                ("running", "paused", "resuming")[phase],
            )
        )
    return tuple(result)
