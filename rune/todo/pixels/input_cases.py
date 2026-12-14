"""Replay the recorded picks and pointer gestures in both compiled window tasks."""
import json
import struct

from rune.todo.reference import RECORD as STATE
from rune.todo.stream_cases import event
from rune.todo.test_app import INFO, ROW, run
from . import interaction as ref

BATCH = 12  # At most 51,840 sampled events and 6,220,800 bytes of pick responses.
POINTS = b"".join(event(8, x, y, 0) for x in ref.COLUMNS for y in range(240))
OPS = {"down": 1, "move": 2, "up": 3}


def fixture():
    data = json.loads(ref.RECORD.read_bytes())
    state = json.loads(STATE.read_bytes())
    for key in ("revision", "source_sha256"):
        if data[key] != state[key]:
            raise ValueError("wrong Rune input source")
    for key, expected in (("columns", ref.COLUMNS), ("delay", ref.DELAY),
                          ("taps", ref.TAPS), ("drags", ref.DRAGS)):
        if data[key] != json.loads(json.dumps(expected)):
            raise ValueError(f"interaction inputs changed: {key}")
    if list(data["traces"]) != [key for key, *_ in ref.cases()]:
        raise ValueError("wrong interaction sequences")
    return data


def ticks(n):
    return event(7, (n*1000000+59)//60, 0, 0)


def start(scale, timed, point, age):
    return (event(0, timed, 0, 0) + event(10, scale, 0, 0) + ticks(6) +
            event(1, *point, 1) + ticks(9) + event(3, *point, 1) + ticks(age))


def responses(reply, events):
    pos = 0
    for op, *_ in struct.iter_unpack("<4i", events):
        if op == 10:
            size, = struct.unpack_from("<I", reply, pos)
            pos += 4+60*size
        else:
            fields = INFO.unpack_from(reply, pos)
            pos += INFO.size+ROW.size*min(12, fields[0])
    return pos, fields


def expand(changes):
    # The probe emits only changes of path along the column, including
    # returns to empty space. Force increasing, in-window coordinates.
    result = [-1]*240
    prev = -1
    for y, slot in zip(changes[::2], changes[1::2], strict=True):
        if not prev < y < 240 or not -1 <= slot <= 9:
            raise ValueError("bad Rune path transition")
        result[y:] = [slot]*(240-y)
        prev = y
    return result


def picks(test, cmd, data):
    lines = [expand(changes) for changes in data["lines"]]
    for key, scale, timed, name, point in ref.cases():
        trace = data["traces"][key]
        test.assertEqual(trace["point"], list(point))
        test.assertEqual(len(trace["frames"]), ref.AGES)
        draw = event(10, scale, 0, 0)
        for first in range(0, ref.AGES, BATCH):
            frames = trace["frames"][first:first+BATCH]
            prefix = start(scale, timed, point, first)
            step = ticks(1)+draw
            reply = run(cmd, prefix+(step+POINTS)*len(frames))
            pos, fields = responses(reply, prefix)
            count = fields[0]
            test.assertEqual(count, 4 if name == "add" else 2)
            stride = INFO.size+ROW.size*count
            result = struct.Struct(f"<i40xi{stride-48}x")
            for age, frame in enumerate(frames, first+1):
                size, = struct.unpack_from("<I", reply, pos+stride)
                pos += stride+4+60*size
                for x, line in zip(ref.COLUMNS, data["frames"][frame], strict=True):
                    end = pos+240*stride
                    actual = result.iter_unpack(memoryview(reply)[pos:end])
                    for y, pair in enumerate(actual):
                        expected = (count, lines[line][y])
                        if pair != expected:
                            test.fail(f"{key} tick {age} at {x},{y}: {pair} != Rune {expected}")
                    pos = end
            test.assertEqual(pos, len(reply))


def gestures(test, cmd, data):
    for key, scale, timed, name, point in ref.cases():
        states = data["traces"][key]["states"]
        for gesture, expected in zip(ref.gestures(name), states, strict=True):
            events = start(scale, timed, point, ref.DELAY)
            last = 0
            for age, action, x, y in gesture:
                events += ticks(age-last)+event(OPS[action], x, y, 1)
                last = age
            events += ticks(60)
            reply = run(cmd, events)
            end, info = responses(reply, events)
            test.assertEqual(end, len(reply))
            test.assertEqual((info[6], info[10]), (-1, 0))
            rows = reply[end-info[0]*ROW.size:]
            marks = [(serial+1)*(1 if done else -1) for serial, done, _ in ROW.iter_unpack(rows)]
            test.assertEqual([info[3], *marks], expected, (key, gesture))
