"""Deterministic event sequences with separate wall and paint clocks."""

from hashlib import shake_256
from math import inf, nan, nextafter
from struct import iter_unpack

from .protocol import Event


def trace(*rows):
    return tuple(Event(name, ms * 1_000_000, *args) for ms, name, *args in rows)


def scripted():
    ends = (0.1, 0.2, 0.211)
    yield (
        "resume",
        ends,
        trace(
            (0, "inspect"),
            (0, "paint", 0),
            (10, "paint", 0.15),
            (20, "pause"),
            (60, "inspect"),
            (80, "paint", 5),
            (90, "play"),
            (90, "paint", 5),
            (110, "paint", 5.04),
            (120, "paint", 5.051),
        ),
    )
    yield (
        "end",
        ends,
        trace(
            (0, "loop", False),
            (1, "paint", 0),
            (2, "paint", 0.2),
            (3, "paint", 0.211),
            (5, "pause"),
            (6, "play"),
            (10, "paint", 10),
            (11, "seek", inf),
            (12, "inspect"),
            (13, "play"),
            (14, "paint", 20),
            (15, "seek", 0.211),
            (16, "paint", 30),
            (17, "frame", 2),
            (20, "play"),
            (21, "paint", 0),
            (200, "inspect"),
            (202, "play"),
            (205, "paint", 1),
        ),
    )
    yield (
        "budget",
        (1.0, 2.0, 3.0),
        trace(
            (0, "paint", 10),
            (125, "rate", 2),
            (100, "rate", 3),
            (150, "inspect"),
            (200, "loop", False),
            (400, "rate", 0.5),
            (410, "rate", 5),
            (600, "inspect"),
            (620, "pause"),
            (630, "play"),
            (640, "paint", 400),
            (700, "paint", 400.1),
            (800, "paint", 396),
        ),
    )
    yield (
        "atlas",
        ends,
        trace(
            (0, "paint", 1.0),
            (1, "paint", 1.12),
            (20, "freeze", True),
            (100, "paint", 15),
            (101, "rate", 2),
            (200, "freeze", False),
            (300, "inspect"),
            (300, "freeze", True),
            (400, "freeze", False),
            (500, "paint", 1e9),
            (510, "paint", 1e9 + 0.02),
            (520, "freeze", True),
            (550, "step", -1),
            (600, "paint", 1e9 + 0.1),
            (700, "play"),
            (750, "paint", 1e9 + 0.15),
            (780, "freeze", False),
            (790, "paint", 1e9 + 0.4),
            (800, "paint", 1e9 + 0.5),
        ),
    )
    yield (
        "rates",
        ends,
        tuple(
            Event("rate", i, value)
            for i, value in enumerate((0, -2, -inf, inf, nan, 1e-20, 0.01, 1, 64, 80))
        ),
    )
    yield (
        "bounds",
        ends,
        trace(
            (0, "seek", nan),
            (1, "seek", -inf),
            (2, "frame", 2**64 - 1),
            (3, "step", -(2**63)),
            (4, "step", 2**63 - 1),
            (6, "step", 0),
            (7, "loop", False),
            (8, "step", 2**63 - 1),
            (9, "step", -(2**63)),
            (10, "paint", inf),
            (11, "play"),
            (12, "paint", nan),
            (15, "seek", inf),
            (16, "loop", True),
            (17, "paint", -1),
            (20, "paint", 1e15),
        ),
    )


def mixed(seed, count):
    data = shake_256(seed.encode("ascii")).digest(8 * count)
    wall = 0
    for (x,) in iter_unpack("<Q", data):
        wall += (x >> 40) * 13
        action = (
            "inspect",
            "paint",
            "paint",
            "pause",
            "step",
            "frame",
            "rate",
            "seek",
            "play",
            "freeze",
            "loop",
            "paint",
        )[x % 12]
        value = None
        if action == "paint":
            value = wall / 1e9 + (0, 1e9, -1, 0)[(x >> 8) % 4]
        if action == "step":
            value = x - (2**63)
        if action == "frame":
            value = (x >> 16) % 31
        if action == "rate":
            value = (x >> 12) % 400 / 30
        if action == "seek":
            value = (x >> 18) % 1024 / 200
        if action in ("freeze", "loop"):
            value = bool((x >> 8) & 1)
        yield Event(action, wall, value)


def traces(timelines):
    yield from scripted()
    for label, before in PENDING.items():
        yield (
            label,
            (1.0, 2.0, 3.0),
            before
            + trace(
                (10, "inspect"),
                (12, "loop", False),
                (13, "loop", True),
                (14, "paint", 50),
                (20, "play"),
                (21, "paint", 60),
                (22, "paint", 60.25),
            ),
        )
    for key, ends in timelines.items():
        times = [0.0]
        for end in ends:
            times.extend((nextafter(end, 0), end, nextafter(end, inf)))
        events = tuple(Event("paint", i, time) for i, time in enumerate(times))
        yield key, ends, events + tuple(mixed(key, 24))
    for i, ends in enumerate(
        (
            (0.0,),
            (0.1,),
            (0.01, 0.011),
            (0.1, 0.2, 0.211),
            (0.1, 0.11, 0.4, 0.5, 1.0),
            tuple(t / 13 for t in range(1, 98)),
        )
    ):
        key = f"mixed-{i}"
        yield key, ends, tuple(mixed(key, 4096 if i == 5 else 256))


# Controls sent before the view has a decoded image. Resolve these only
# once the image supplies its timeline. Include carries in both directions.
PENDING = {
    "pending-frame": trace((0, "pause"), (1, "frame", 2)),
    "pending-time": trace((0, "pause"), (1, "seek", 1.5)),
    "pending-wrap": trace((0, "step", -1)),
    "pending-sum": trace(
        (0, "step", 2**63 - 1), (1, "step", 2**63 - 1), (2, "step", 5)
    ),
    "pending-negative": trace(
        (0, "step", -(2**63)), (1, "step", -(2**63)), (2, "step", -1)
    ),
    "pending-cancel": trace(
        (0, "frame", 2**64 - 1), (1, "step", -(2**63)), (2, "step", 2**63 - 1)
    ),
    "pending-clamp": trace((0, "seek", inf), (1, "step", -1), (2, "loop", False)),
    "pending-reset": trace(
        (0, "step", -1), (1, "seek", 1.2), (2, "step", 2), (3, "play"), (4, "rate", 3)
    ),
    "pending-end": trace((0, "loop", False), (1, "pause"), (2, "seek", inf)),
}
