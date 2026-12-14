"""Full allocation and altered-code checks for the Todo task's reset and time paths."""
import json
import struct

from native.stream import build as stream
from rune.todo.app import build
from tests.program_replay import seal
from tools import todo_task_replay as model
from tools.program_replay import Counterexample
from tools.todo_replay import references


def quotient(x, y):
    return x // y if x >= 0 else -((-x) // y)


def elapsed(arena, us, carry):
    left, fraction = divmod(60*us + carry, 1000000)
    struct.pack_into("<i", arena, 144, fraction)
    mode, = struct.unpack_from("<q", arena, 0x1020b8)
    hover, pos, speed, goal, start, bar = struct.unpack_from("<6q", arena, 0x1020e8)
    size, origin, press, now, busy = struct.unpack_from("<5q", arena, 0x102120)
    # Independent samples of the three curves, indexed after the increment.
    progress = (0, 1131, 2194, 3202, 4157, 5060, 5907, 6696, 7422, 8080, 8661, 9157, 9555,
                9839, 9986, 10000)
    grow = (0, 2603, 4883, 6846, 8438, 9555, 10000)
    shrink = (0, 1896, 3618, 5184, 6587, 7807, 8812, 9555, 9959, 10000)
    for _ in range(left):
        if pos == goal and not speed and press >= 15 and now >= busy:
            break
        now += 1
        if pos != goal or speed:
            if mode:
                bar = min(15, bar+1)
                pos = start + quotient((goal-start)*progress[bar], 10000)
            else:
                delta = pos-goal
                p = goal + quotient(970219338*delta + 13461792*speed, 10**9)
                v = quotient(631887592*speed - 3321564150*delta, 10**9)
                pos = min(624000, max(-312000, p))
                speed = min(12000000, max(-12000000, v))
        if press < 15:
            press += 1
            rate = grow[min(press, 6)] if hover else shrink[min(press, 9)]
            size = origin + quotient((hover*10000-origin)*rate, 10000)
    struct.pack_into("<5q", arena, 0x1020f0, pos, speed, goal, start, bar)
    struct.pack_into("<4q", arena, 0x102120, size, origin, press, now)


def recheck(record, image, ref, part):
    _, program = model.match_model(image, ref)
    if part == "reset":
        return model.verify_reset(image, program)
    if part == "clock":
        return model.verify_clock(image, program)
    return model.verify_update(image, program, record["edit"], record["pointer"],
                               record["reset"], record["clock"])


class ClockCases:
    def test_reset(self):
        for record in json.loads(model.REPORT.read_bytes())["models"]:
            cpu = record["cpu"]
            image = model.embedded(self.kits, cpu)
            size = stream.HEADER.unpack_from(image)[2]
            for mode in (0, 1):
                for fill in (0, 0xa5):
                    with self.subTest(cpu=cpu, mode=mode, fill=fill):
                        original = bytes([fill])*size
                        arena = bytearray(original)
                        for i in range(3):
                            struct.pack_into("<IIq", arena, 152+16*i, i, int(i == 0), 0)
                        for i in range(16):
                            struct.pack_into("<q", arena, 152+16*65536+32*i+24, 0)
                        struct.pack_into("<22q", arena, 0x1020a0, 3, 1, 3, mode, 0, -1, 0, -1, -1, 0,
                                         104000, 0, 104000, 104000, 15, -1, 0, 0, 15, 15, 0, 0)
                        self.invoke(image, cpu, record["update"]["entry"], (0, mode, -50, 1), original, arena)

    def test_intervals(self):
        # Idle, deadline only, timed, press, release, spring with overshoot.
        # Order is mode, hover, position, velocity, bar frame, press frame, deadline.
        states = [(1, 0, 104000, 0, 15, 15, 27), (1, 0, 104000, 0, 15, 15, 34),
                  (1, 1, 125000, 0, 0, 0, 27), (1, 1, 104000, 0, 15, 5, 27),
                  (1, 0, 125000, 0, 14, 8, 27), (0, 0, -312000, -12000000, 15, 15, 27),
                  (0, 1, 624000, 12000000, 15, 5, 42)]
        durations = ((0, 0), (1, 999939), (1, 999940), (16666, 40), (250000, 99), (1000000, 999999))
        for record in json.loads(model.REPORT.read_bytes())["models"]:
            cpu = record["cpu"]
            image = model.embedded(self.kits, cpu)
            pc = record["update"]["entry"]
            for state in states:
                mode, hover, pos, speed, frame, press, deadline = state
                initial, _ = self.snapshot(image)
                struct.pack_into("<q", initial, 0x1020b8, mode)
                struct.pack_into("<6q", initial, 0x1020e8, hover, pos, speed, 104000, 125000, frame)
                struct.pack_into("<5q", initial, 0x102120, 6250, 6250, press, 27, deadline)
                for us, carry in durations:
                    with self.subTest(cpu=cpu, state=state, us=us, carry=carry):
                        arena = initial.copy()
                        elapsed(arena, us, carry)
                        self.invoke(image, cpu, pc, (7, us, carry, 0), bytes(initial), arena)
                # Split the last interval at a nonintegral tick. Feed the
                # native remainder and all persistent state into the next call.
                part = initial.copy()
                elapsed(part, 333333, 999999)
                mid = self.invoke(image, cpu, pc, (7, 333333, 999999, 1), bytes(initial), part)
                carry, = struct.unpack_from("<i", mid, 144)
                whole = initial.copy()
                elapsed(whole, 1000000, 999999)
                self.invoke(image, cpu, pc, (7, 666667, carry, 1), mid, whole)

    def test_timer_instructions(self):
        # Loop bounds, backedges, moving and tick calls, decrement, carry address.
        locations = [(0x21cf, 0x21d1, 0x227e, 0x4f47, 0x4f71, 0x4f88, 0x4f90, 0x4fee),
                     (0x3015, 0x3018, 0x30fd, 0x75f0, 0x7628, 0x763d, 0x7648, 0x76a4)]
        records = json.loads(model.REPORT.read_bytes())["models"]
        refs = references(build.SPEC.read_bytes())
        for record, ref, changes in zip(records, refs, locations, strict=True):
            data = model.embedded(self.kits, record["cpu"])
            for pc in changes:
                with self.subTest(cpu=record["cpu"], pc=pc):
                    image = bytearray(data)
                    image[pc] ^= 1
                    with self.assertRaises(ValueError):
                        part = "reset" if pc < record["reset"]["end"] else "update"
                        recheck(record, seal(bytes(image)), ref, part)

    def test_timer_meaning(self):
        changes = (
            ((0x2290, 1, 0), (0x310c, 32, 0), "reset", "reset"),             # initial checked bit
            ((0x219f, 0, 1), (0x2fd8, 0, 32), "reset", "reset"),             # stale deadline
            ((0x33e6, 1, 0), (0x4d38, 32, 0), "clock", "motion"),            # frozen clock
            ((0x33aa, 15, 14), (0x4cd4, 224, 192), "clock", "motion"),       # stop too early
            ((0x3493, 14, 15), (0x4e78, 192, 224), "clock", "motion"),       # wrong progress curve
            ((0x3582, 1, 0), (0x4ff0, 32, 0), "clock", "motion"),            # frozen press
            ((0x4ecb, 60, 59), (0x752c, 128, 96), "update", "time"),         # wrong rate
            ((0x4ef4, 64, 65), (0x758c, 0, 32), "update", "time"),           # wrong quotient
            ((0x4fa3, 64, 63), (0x765d, 72, 71), "update", "time"),          # wrong remainder
            ((0x4ebe, 7, 0), (0x750c, 224, 0), "update", "time"),            # skip clock
        )
        records = json.loads(model.REPORT.read_bytes())["models"]
        refs = references(build.SPEC.read_bytes())
        for i, (record, ref) in enumerate(zip(records, refs, strict=True)):
            data = model.embedded(self.kits, record["cpu"])
            for change in changes:
                (pc, old, new), part, case = change[i], change[2], change[3]
                with self.subTest(cpu=record["cpu"], pc=pc):
                    self.assertEqual(data[pc], old)
                    forged = seal(data[:pc] + bytes([new]) + data[pc+1:])
                    with self.assertRaisesRegex(Counterexample, "counterexample to " + case) as err:
                        recheck(record, forged, ref, part)
                    if case == "time":
                        self.assertEqual(err.exception.model["arg12"], 7)
