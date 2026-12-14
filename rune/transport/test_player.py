"""Compare Rune control state, session boundaries and pixels in two live views."""

import os
import select
import subprocess
import unittest
from hashlib import sha256
from pathlib import Path
from struct import pack
from tempfile import TemporaryDirectory

from native.stream import build
from rune.animated import gif_capture
from rune.animated import protocol as image
from rune.harness import TARGETS
from rune.mips.scene import prepare
from rune.paint import build as paint
from rune.paint.scene import pack as scene_packet
from rune.paint.scenes import _paint, _scene
from rune.playback import build as cache_build
from rune.playback.protocol import unpack
from rune.transport import protocol as wire
from rune.transport import replay
from rune.transport.build import compile_task
from rune.transport.player import Player

COUNTER = """task {
  buf record[8];
  var turn;
  proc main() {
    let n = read(0, record, 0, 8);
    turn = turn + 1;
    if n == 0 { return 0; }
    if record[0] == 255 { return 42; }
    store32(record, 0, turn);
    store32(record, 4, n);
    write(1, record, 0, 8);
    if n == 3 { return 7; }
    if n == 4 { write(1, record, 0, 1); }
    return 0;
  }
}"""


def rejects():
    packet = wire.request((0.1, 0.2), [wire.Event("paint", 0, 0.125)])
    yield packet[:-1]
    yield packet + b"x"
    yield b"ERR!" + packet[4:]
    for n, count in ((65537, 1), (2, 4097)):
        yield wire.HEADER.pack(b"KTC1", n, count)
    for ends in (
        (0, 0),
        (0.2, 0.2),
        (0.3, 0.1),
        (0, 0.1),
        (-1, 0.1),
        (0.1, float("nan")),
        (0.1, float("inf")),
    ):
        yield wire.HEADER.pack(b"KTC1", 2, 0) + pack("<dd", *ends)
    for op, reserved, wall, arg in (
        (0, 0, 0, 1),
        (1, 1, 0, 0),
        (1, 0, 2**63, 0),
        (7, 0, 0, 2**32),
        (8, 0, 0, 2),
        (9, 0, 0, 2),
        (10, 0, 0, 0),
    ):
        yield packet[:-24] + wire.EVENT.pack(op, reserved, wall, arg)
    yield wire.request((), [wire.Event("paint", 0, 0)])


def process(cmd, data):
    result = subprocess.run(
        cmd, input=data, capture_output=True, timeout=15, check=False
    )
    return result.returncode, result.stdout, result.stderr


class Transport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        cls.work = Path(directory.name)
        cls.controllers = {}
        for cpu, prefix in TARGETS:
            path = cls.work / cpu
            compile_task(path, cpu + "-linux")
            cls.controllers[cpu] = [*prefix, path]

    def test_reference(self):
        for cpu, cmd in self.controllers.items():
            with self.subTest(cpu=cpu):
                self.assertEqual(
                    replay.check(cmd), {"sequences": 83, "snapshots": 7629, "passes": 2}
                )

    def test_session(self):
        task = self.work / "counter.kn"
        task.write_text(COUNTER)
        for cpu, prefix in TARGETS:
            exe = self.work / "counter"
            build.build(
                task, exe, cpu + "-linux", input_limit=8, output_limit=8, session=True
            )
            cmd = [*prefix, exe]
            first = wire.framed(b"") + wire.framed(b"A" * 8)
            ok = wire.framed(b"") + wire.framed(pack("<II", 2, 8))
            for tail, code in (
                (b"", 0),
                (b"x", 2),
                (pack("<I", 9), 2),
                (pack("<I", 2) + b"x", 2),
                (wire.framed(b"\xff"), 42),
                (wire.framed(b"abc"), 7),
                (wire.framed(b"abcd"), 2),
            ):
                with self.subTest(cpu=cpu, tail=tail):
                    self.assertEqual(process(cmd, first + tail), (code, ok, b""))
            # Each byte can arrive separately. A reply precedes the next
            # request, so a host that waits for EOF cannot pass this test.
            with subprocess.Popen(
                cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE
            ) as child:
                for byte in first:
                    child.stdin.write(bytes((byte,)))
                    child.stdin.flush()
                reply = bytearray()
                while len(reply) < len(ok):
                    ready, _, _ = select.select([child.stdout], [], [], 5)
                    self.assertTrue(ready, "no session reply before EOF")
                    chunk = os.read(child.stdout.fileno(), len(ok) - len(reply))
                    self.assertTrue(chunk, "short session reply")
                    reply.extend(chunk)
                self.assertEqual(reply, ok)
                self.assertEqual(
                    child.communicate(wire.framed(b"z"), timeout=5)[0],
                    wire.framed(pack("<II", 3, 1)),
                )
                self.assertEqual(child.returncode, 0)

    def test_reject(self):
        initial = wire.framed(wire.request((1, 2), ()))
        reply = wire.framed(wire.REPLY.pack(b"KTR1", 0))
        for cpu, cmd in self.controllers.items():
            for packet in rejects():
                with self.subTest(cpu=cpu, packet=packet):
                    self.assertEqual(process(cmd, wire.framed(packet)), (64, b"", b""))
            self.assertEqual(process(cmd, initial * 2), (64, reply, b""))
            packet = wire.request(
                (), [wire.Event("paint", 0, 0), wire.Event("pause", 1)]
            )
            self.assertEqual(
                process(cmd, initial + wire.framed(packet[:-1])), (64, reply, b"")
            )

    def test_boundaries(self):
        ends = tuple(range(1, 65537))
        events = [wire.Event("step", 0, -1)] * wire.EVENTS
        request = wire.request(ends, events)
        self.assertEqual(len(request), wire.INPUT)
        for cmd in self.controllers.values():
            status, reply, errors = process(cmd, wire.framed(request))
            self.assertEqual((status, errors), (0, b""))
            self.assertEqual(reply[:4], wire.LENGTH.pack(wire.OUTPUT))
            states = wire.snapshots(reply[4:], ends, len(events))
            self.assertEqual(
                [s.frame for s in states], list(range(65535, 65535 - len(events), -1))
            )

    def test_paint(self):
        for cpu, prefix in TARGETS:
            decoder, renderer = self.work / "decode", self.work / "paint"
            cache_build.compile_task(decoder, cpu)
            paint.build(paint.renderer(compact=True, pages=True)[0], cpu, renderer)
            cmd = self.controllers[cpu]
            for name, data, w, h, _, hashes in gif_capture.examples():
                with self.subTest(cpu=cpu, name=name):
                    packet = subprocess.check_output(
                        [*prefix, decoder], input=image.pack(data), timeout=10
                    )
                    cache = unpack(packet)
                    with Player(None, cmd) as left, Player(cache, cmd) as right:
                        left.update("step", -1, wall_ns=0)
                        with self.assertRaises(ValueError):
                            left.paint(0)
                        left.attach(cache)
                        with self.assertRaises(ValueError):
                            left.attach(cache)
                        a, first = left.paint(110, wall_ns=1)
                        b, second = right.paint(110, wall_ns=1)
                        self.assertEqual(
                            (a.frame, a.playing, b.frame), (len(hashes) - 1, False, 0)
                        )
                        self.assertIs(
                            first.levels[0].pixels.obj, second.levels[0].pixels.obj
                        )
                        left.update("frame", 0, wall_ns=2)
                        for i, digest in enumerate(hashes):
                            if i:
                                left.update("step", 1, wall_ns=3)
                            state, chain = left.paint(200, wall_ns=4)
                            self.assertEqual(
                                (state.frame, state.deadline, state.prefetch),
                                (i, None, None),
                            )
                            box = (0, 0, w, h)
                            draw = _paint(
                                7, box, params=(0, 4, 0), fill=(0, 0, 0, 1), clip=box
                            )
                            scene = _scene(dict(draw, texture="clip"), size=(w, h))
                            scene["textures"] = {"clip": chain}
                            ready = prepare(scene, None, side=512, pages=True)
                            pixels = subprocess.check_output(
                                [*prefix, renderer],
                                input=scene_packet(ready, compact=True),
                                timeout=10,
                            )
                            self.assertEqual(sha256(pixels).hexdigest(), digest)
                        self.assertEqual(right.paint(110, wall_ns=5)[0].frame, 0)

    def test_invalid_api(self):
        for op, value in (
            ("rate", True),
            ("freeze", 1),
            ("frame", -1),
            ("step", 2**63),
            ("inspect", 0),
            ("seek", None),
        ):
            with self.assertRaises(ValueError):
                wire.Event(op, 0, value).encode()
        for bad in (
            b"",
            wire.REPLY.pack(b"KTR1", 1),
            wire.REPLY.pack(b"KTR1", 0) + bytes(40),
        ):
            with self.assertRaises(ValueError):
                wire.snapshots(bad, (1, 2), 1)


if __name__ == "__main__":
    unittest.main()
