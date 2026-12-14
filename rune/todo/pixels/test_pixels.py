"""Compare complete native Todo frames to the Rune app and scalar reference hashes."""
from hashlib import sha256
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

from blake3 import blake3
from PIL import Image, ImageChops

from native.stream import build as stream
from rune.hello.windows.test import replay as windows
from rune.todo.app import replay
from rune.todo.checksum_cases import ARENA, machine
from rune.todo.reference import CASES, RECORD
from rune.todo.stream_cases import event
from rune.todo.test_app import oracle, run
from tests import desktop_abi as abi
from . import animation, input_cases
from .build import FRAME, INPUT_CAP, MAX_INPUT, OUTPUT_CAP
from .snapshots import SNAPSHOTS, digest, scenarios
from .reference import DRAW, FRAMES, ITEM, REVISION, cases, traces


def rgba(bgra):
    data = bytearray(bgra)
    data[::4], data[2::4] = bgra[2::4], bgra[::4]
    return data


def damaged(host, task):
    off = host.index(task)+32
    return host[:off] + bytes([host[off]^1]) + host[off+1:]


def malformed(full):
    bg = ITEM.pack(0, 0, 0, 360, 240, 0, 0x121314, b"")
    clip = ITEM.pack(3, 24, 40, 312, 149, 0, 0, b"")
    restore = ITEM.pack(4, 0, 0, 0, 0, 0, 0, b"")

    def canvas(*items):
        return struct.pack("<I", len(items))+b"".join(items)

    yield from (b"", b"\xff", bytes(4), bytes(64), full[:-1], full+b"\0",
                canvas(clip, restore), canvas(bg, restore), canvas(bg, clip),
                canvas(bg, clip, clip, restore, restore), canvas(bg, clip, restore, restore),
                canvas(bg, ITEM.pack(3, 0, -1, 4, 4, 0, 0, b""), restore))
    for offset, value in [(0, 94), (0, 0xffffffff), (4, 9), (8, 1), (12, 1),
                          (16, 359), (20, 239), (24, 1), (28, 1 << 24), (60, 1),
                          (64, 5), (76, 361), (80, 241), (84, 13), (88, 0xffffffff)]:
        data = bytearray(full)
        struct.pack_into("<I", data, offset, value)
        yield bytes(data)
    for text in (b"Todo ", b"Todo 0", b"Todo 3", b"Todo 04", b"Todo -1", b"Todo 4x",
                 b"Todo 4294967296", b"Todo 10000000000", b"Todo 4\0bad", b"Remove",
                 b"Write the view!", b"?"*32, b"Todo "+b"9"*27):
        yield canvas(bg, ITEM.pack(1, 64, 50, 202, 16, 0, 0, text))


def window_input(command, mode, taps):
    # Each tap lasts 30 ms, followed by 970 ms at rest. Thread the tick
    # remainder through the clock just as the window host does.
    message = event(0, int(mode == "timed"), 0, 0)
    for x, y in taps:
        message += event(1, x, y, 1) + event(7, 30000, 0, 0)
        message += event(3, x, y, 1) + event(7, 970000, 800000, 0)
    reply = run(command, message + DRAW)
    p = 0
    for _ in range(len(message)//16):
        info = struct.unpack_from("<14i", reply, p)
        p += 56 + 16*min(12, info[0])
    if info[10] or info[12]:
        raise ValueError("expected settled rows with no fractional carry")
    return struct.pack("<I", info[8]) + reply[p:]


def animated_commands(cmd, scale, mode, point, duration):
    # Paint after each event tick, including the tick on down and up.
    # Round the cumulative clock, carrying its fractional remainder.
    trace = [event(0, int(mode == "timed"), 0, 0)]
    cursor = carry = 0
    for frame in range(animation.FRAMES):
        if frame == animation.PRESS:
            trace.append(event(1, *point, 1))
        if frame == animation.PRESS + duration:
            trace.append(event(3, *point, 1))
        elapsed = ((frame+1)*1000000+59)//60
        trace.append(event(7, elapsed-cursor, carry, 0))
        carry = (60*(elapsed-cursor)+carry) % 1000000
        trace.append(event(10, scale, 0, 0))
        cursor = elapsed
    # A spring can still have velocity after its final visible movement.
    # Check the next four ticks for quiescence outside the image comparison.
    trace.append(event(7, 66667, carry, 0))
    reply = run(cmd, b"".join(trace))
    offset = 0
    expected = 3
    for message in trace:
        if message[0] != 10:
            info = struct.unpack_from("<14i", reply, offset)
            if message[0] == 3 and point in animation.EDITS.values():
                expected = 4 if point == animation.EDITS["add"] else 2
            if info[0] != expected:
                raise ValueError("unexpected row change")
            offset += 56+expected*16
            continue
        count, = struct.unpack_from("<I", reply, offset)
        end = offset + 4 + count*60
        if count > 93 or end > len(reply):
            raise ValueError("invalid motion reply")
        width = max(0, min(312000, info[8]))
        yield f"RT{scale}X".encode()+struct.pack("<I", width)+reply[offset:end]
        offset = end
    if offset != len(reply) or info[10]:
        raise ValueError("motion reply did not end at rest")


def compare_frame(reference, bgra):
    if len(bgra) != 4*reference.width*reference.height:
        raise ValueError("incomplete frame")
    actual = Image.frombytes("RGBA", reference.size, bgra, "raw", "BGRA")
    if actual == reference:
        return 0, 0
    diff = ImageChops.difference(actual, reference)
    red, green, blue, alpha = diff.split()
    if alpha.getbbox():
        raise ValueError("non-opaque animated frame")
    delta = ImageChops.lighter(red, ImageChops.lighter(green, blue))
    return delta.width*delta.height - delta.histogram()[0], delta.getextrema()[1]


class Pixels(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.work = Path(tmp.name)
        cls.kits = cls.work / "kits"
        subprocess.run([sys.executable, "-B", "-m", "rune.todo.app.build", "--pixels",
                        "-o", cls.kits], check=True, timeout=90)
        cls.canvases = dict(cases(oracle(cls.work)))
        cls.hashes = json.loads(FRAMES.read_bytes())
        cls.window = json.loads(SNAPSHOTS.read_bytes())
        cls.commands = {}
        for cpu in stream.CPUS:
            root = cls.kits / f"{cpu}-linux"
            for name, module, cap, limit in (("todo", "module", 1 << 20, 8 << 20),
                                             ("pixels", "pixels", INPUT_CAP, OUTPUT_CAP)):
                exe = cls.work / f"{cpu}-{name}"
                stream.build(root / (name+".kn"), exe, cpu+"-linux",
                             input_limit=cap, output_limit=limit)
                if exe.read_bytes().count((root / (module+".ksm")).read_bytes()) != 1:
                    raise ValueError("standalone and desktop tasks disagree")
                cls.commands[cpu, name] = [exe] if cpu == "x86_64" else ["qemu-aarch64-static", exe]

    def test_frames(self):
        self.assertEqual(self.hashes["revision"], REVISION)
        expected = self.hashes["frames"]
        self.assertEqual(self.canvases.keys(), expected.keys())
        events = dict(traces())
        for name, canvas in self.canvases.items():
            self.assertEqual(sha256(canvas).hexdigest(), expected[name]["canvas_sha256"])
            for cpu in stream.CPUS:
                with self.subTest(name=name, cpu=cpu):
                    if name in events:
                        data = run(self.commands[cpu, "todo"], events[name]+DRAW)
                        self.assertEqual(data[-len(canvas):], canvas)
                    frame = run(self.commands[cpu, "pixels"], canvas)
                    self.assert_frame(name, frame)

    def assert_frame(self, name, frame):
        self.assertEqual(len(frame), FRAME)
        self.assertEqual(blake3(rgba(frame)).hexdigest(), self.hashes["frames"][name]["rgba_blake3"])

    def test_application_snapshots(self):
        self.assertEqual(self.window["revision"], REVISION)
        self.assertEqual(self.window["source_sha256"], json.loads(RECORD.read_bytes())["source_sha256"])
        taps_hash = sha256(json.dumps(CASES, separators=(",", ":")).encode()).hexdigest()
        self.assertEqual(taps_hash, self.window["taps_sha256"])
        hashes = self.window["rgba_sha256"]
        self.assertEqual(set(hashes), {name for name, *_ in scenarios()})
        for cpu in stream.CPUS:
            replies = {}
            for case, scale, mode, taps in scenarios():
                with self.subTest(cpu=cpu, case=case):
                    key = mode, tuple(taps)
                    if key not in replies:
                        replies[key] = window_input(self.commands[cpu, "todo"], mode, taps)
                    packet = f"RT{scale}X".encode() + replies[key]
                    bgra = run(self.commands[cpu, "pixels"], packet)
                    self.assertEqual(len(bgra), FRAME*scale*scale)
                    self.assertEqual(sha256(rgba(bgra)).hexdigest(), hashes[case])

    def test_animations(self):
        self.compare_motion(False)

    def test_reflow(self):
        self.compare_motion(True)

    def compare_motion(self, rows):
        index, data = animation.load(rows)
        self.assertEqual(index["revision"], REVISION)
        self.assertEqual(index["source_sha256"], self.window["source_sha256"])
        self.assertEqual((index["fps"], index["frame_count"], index["press"]), (60, 68, 6))
        self.assertEqual(list(index["traces"]), [case[0] for case in animation.cases(rows)])
        self.assertEqual(len(index["traces"]), 16 if rows else 24)
        known = None
        for cpu in stream.CPUS:
            fingerprint = sha256()
            refs = animation.references(index, data, rows)
            mismatches = pixels = changed = peak = largest = 0
            for case, scale, mode, point, ticks, _ in animation.cases(rows):
                frames = animated_commands(self.commands[cpu, "todo"], scale, mode, point, ticks)
                for frame, packet in zip(range(68), frames, strict=True):
                    name, number, original = next(refs)
                    self.assertEqual((case, frame), (name, number))
                    actual = run(self.commands[cpu, "pixels"], packet)
                    fingerprint.update(actual)
                    count, error = compare_frame(original, actual)
                    pixels += original.width*original.height
                    changed += count
                    mismatches += int(count != 0)
                    peak = max(peak, error)
                    largest = max(largest, count)
                    with self.subTest(cpu=cpu, case=case, frame=frame):
                        self.assertLessEqual(error, 1)
                        self.assertLessEqual(count, 110 if rows else 8)
            if known is None:
                known = fingerprint.digest()
            self.assertEqual(fingerprint.digest(), known)
            self.assertIsNone(next(refs, None))
            if rows:
                self.assertEqual(pixels, 235008000)
                print(cpu, "row frames", 1088-mismatches, "exact,", changed,
                      "changed pixels, peak", peak, "most pixels in a frame", largest)
                self.assertLessEqual(mismatches, 564)
                self.assertLessEqual(changed, 11631)
                continue
            self.assertEqual(pixels, 352512000)
            result = (mismatches, changed, peak)
            self.assertLessEqual(mismatches, 19, result)
            self.assertLessEqual(changed, 52, result)
            print(cpu, "animated frames", 1632-mismatches, "exact,", changed, "changed pixels, peak", peak)

    def test_animated_picks(self):
        data = input_cases.fixture()
        for cpu in stream.CPUS:
            with self.subTest(cpu=cpu):
                input_cases.picks(self, self.commands[cpu, "todo"], data)

    def test_animated_capture(self):
        data = input_cases.fixture()
        for cpu in stream.CPUS:
            with self.subTest(cpu=cpu):
                input_cases.gestures(self, self.commands[cpu, "todo"], data)

    def test_pointer_limits(self):
        for cpu in stream.CPUS:
            cmd = self.commands[cpu, "todo"]
            for scale in (1, 2):
                # The row captured at tick six disappears before release.
                # Its successor must not inherit that click at the same slot.
                trace = input_cases.start(scale, 0, animation.EDITS["remove"], 6)
                trace += event(1, 44, 71, 1)+event(9, 1, 0, 1)+input_cases.ticks(6)
                trace += event(3, 44, 71, 1)
                reply = run(cmd, trace)
                end, info = input_cases.responses(reply, trace)
                self.assertEqual((end, info[0], info[1], info[6]), (len(reply), 1, 0, -1))
                self.assertEqual(struct.unpack_from("<II", reply, end-16), (2, 0))
                for bound in (-2147483648, 2147483647):
                    for x, y in ((bound, 71), (44, bound)):
                        events = trace+event(8, x, y, 0)
                        _, fields = input_cases.responses(run(cmd, events), events)
                        self.assertEqual(fields[11], -1)

    def test_interruptions(self):
        # Start two row springs one tick apart, remove the row ahead
        # of them, then reverse the first spring without advancing time.
        tick = event(7, 16667, 0, 0)
        trace = (event(0, 0, 0, 0)+event(9, 2, 0, 1)+tick+
                 event(9, 4, 0, 1)+tick+event(9, 1, 0, 1))

        def checks(command, data, scale):
            raw = run(command, data+event(10, scale, 0, 0))
            start = 0
            for _ in range(len(data)//16):
                info = struct.unpack_from("<14i", raw, start)
                start += 56+min(12, info[0])*16
            records = ITEM.iter_unpack(raw[start+4:])
            return [(y, ink) for kind, _, y, _, _, _, ink, _ in records if kind == 6]

        for cpu in stream.CPUS:
            cmd = self.commands[cpu, "todo"]
            initial = checks(cmd, trace, 1)
            self.assertEqual([y for y, _ in initial], [50, 90])
            self.assertGreater(initial[0][1], initial[1][1])
            self.assertGreater(initial[1][1], 0)
            reverse = trace+event(9, 0, 0, 1)
            self.assertEqual(checks(cmd, reverse, 2), initial)
            later = checks(cmd, reverse+tick, 1)
            self.assertGreater(later[0][1], initial[0][1])
            self.assertGreater(later[1][1], initial[1][1])
            self.assertEqual(checks(cmd, reverse+event(0, 1, 0, 0), 2), [])

    def test_invalid_animation(self):
        bg = ITEM.pack(0, 0, 0, 360, 240, 0, 0x121314, b"")
        track = ITEM.pack(0, 24, 24, 312, 4, 2, 0x262728, b"")

        def box(kind=6, x=36, width=16, radius=0, ink=0, tail=b""):
            return ITEM.pack(kind, x, 90, width, 16, radius, ink, tail)

        invalid = [box(9), box(x=35), box(width=17), box(radius=1), box(ink=0x3f800001),
                   box(ink=0x7fc00000), box(tail=bytes([16])), box(tail=bytes([1, 10])),
                   box(tail=bytes([0, 0, 32])), box(tail=bytes(3)+b"x"),
                   box(7, radius=32, tail=b"Ship it"), box(8, tail=b"Ship it"),
                   box(7, ink=0x7f800000, tail=b"Ship it"), box(8, tail=b"Unknown")]
        for bits in (0, 0x7f800000, 0x7fc00000, 0x441c0001):
            invalid.append(ITEM.pack(5, 24, 24, 312, 4, bits, 0x4392f7, b""))
        packets = [b"RT1X"+struct.pack("<II", 0, 3)+bg+track+record for record in invalid]
        packets.append(struct.pack("<I", 2)+bg+box())
        for cpu in stream.CPUS:
            for i, data in enumerate(packets):
                with self.subTest(cpu=cpu, case=i):
                    reply = subprocess.run(self.commands[cpu, "pixels"], input=data,
                                           capture_output=True, timeout=8)
                    self.assertEqual((reply.returncode, reply.stdout), (64, b""))

    def test_window_clock(self):
        # Window motion continues after the scalar task has settled.
        # Initialize again on the same arena before checking scalar time.
        for cpu in stream.CPUS:
            for density in (1, 2):
                messages = []
                for scale in (density, 0):
                    messages.extend([event(0, 1, 0, 0), event(10, scale, 0, 0),
                                     event(9, 6, 0, 1), event(7, 250000, 0, 0),
                                     event(7, 450000, 0, 0)])
                data = run(self.commands[cpu, "todo"], b"".join(messages))
                offset = 0
                ticks = []
                for message in messages:
                    if message[0] == 10:
                        offset += 4+60*struct.unpack_from("<I", data, offset)[0]
                        continue
                    info = struct.unpack_from("<14i", data, offset)
                    offset += 56+16*info[0]
                    if message[0] == 7:
                        ticks.append(info[10])
                self.assertEqual(ticks, [1, 0, 0, 0])
                self.assertEqual(offset, len(data))

    def test_invalid_row_motion(self):
        bg = ITEM.pack(0, 0, 0, 360, 240, 0, 0x121314, b"")
        end = ITEM.pack(4, 0, 0, 0, 0, 0, 0, b"")

        def clip(edge=0x431c0000, tail=b""):
            return ITEM.pack(10, 24, 40, 312, 116, edge, 0, tail)

        def row(top=0x42200000, alpha=0x3f800000, tail=b""):
            return ITEM.pack(9, 24, 40, 312, 36, top, alpha, tail)

        def add(ticks=1, span=0, text=b"Add a todo"):
            return ITEM.pack(11, 24, 168, 63, 16, ticks, span, text)

        invalid = [(row(),), (clip(),), (clip(), clip(), end), (clip(), add(), end),
                   (clip(0), end), (clip(0x7fc00000), end), (clip(tail=b"X"), end),
                   (add(0),), (add(16),), (add(160),), (add(span=0x7f800000),),
                   (add(text=b"Remove"),), (add(text=b"Add a todo\0x"),)]
        for bad in [row(0), row(0x7fc00000), row(-0x3de00000), row(alpha=0x3f800001),
                    row(alpha=-0x00800000), row(tail=b"X"), row(tail=b"\1x")]:
            invalid.append((clip(), bad, end))
        for cpu in stream.CPUS:
            for i, records in enumerate(invalid):
                with self.subTest(cpu=cpu, case=i):
                    packet = b"RT1X"+struct.pack("<II", 0, 1+len(records))+bg+b"".join(records)
                    reply = subprocess.run(self.commands[cpu, "pixels"], input=packet,
                                           capture_output=True, timeout=8)
                    self.assertEqual((reply.returncode, reply.stdout), (64, b""))

    def test_window_boundary(self):
        bg = ITEM.pack(0, 0, 0, 360, 240, 0, 0x121314, b"")
        track = ITEM.pack(0, 24, 24, 312, 4, 2, 0x262728, b"")
        for cpu in stream.CPUS:
            cmd = self.commands[cpu, "pixels"]
            def bar(v):
                return run(cmd, struct.pack("<4sII", b"RT2X", v, 2)+bg+track)
            before, after = bar(249), bar(250)
            self.assertEqual(len(before), OUTPUT_CAP)
            self.assertEqual(after, bar(499))
            self.assertEqual([i//4 for i in range(0, len(after), 4) if after[i:i+4] != before[i:i+4]],
                             [720*j+48 for j in range(48, 56)])

    def test_bad_input(self):
        self.assertEqual(len(self.canvases["crowded"]), MAX_INPUT)
        for cpu in stream.CPUS:
            full = self.canvases["crowded"]
            bad = list(malformed(full))
            tag = b"RT2X"
            prefix = tag+struct.pack("<I", 52000)
            bad.extend([tag, tag+bytes(4), b"RT3X"+bytes(4)+full, prefix+full+b"x",
                        tag+struct.pack("<I", 312001)+full, tag+bytes(4)+full,
                        prefix+full[:28]+struct.pack("<I", 0x262728)+full[32:]])
            for i, data in enumerate(bad):
                with self.subTest(cpu=cpu, case=i):
                    p = subprocess.run(self.commands[cpu, "pixels"], input=data,
                                       capture_output=True, timeout=8)
                    self.assertEqual((p.returncode, len(p.stdout)), (64, 0))

    def test_linux(self):
        kit = self.kits / "x86_64-linux"
        self.assertIn("pixels_sha256", replay.replay(kit))
        exe = kit / "todo"
        for mode in ("default", "timed"):
            png = self.work / (mode+".png")
            subprocess.run([exe, "--scene", mode, "--snap", png], check=True, timeout=10)
            self.assertEqual(digest(png, 2), self.window["rgba_sha256"][f"2-{mode}-initial"])
        changed = self.work / "damaged"
        changed.write_bytes(damaged(exe.read_bytes(), (kit / "pixels.ksm").read_bytes()))
        changed.chmod(0o700)
        self.assertEqual(subprocess.run([changed, "--test"], timeout=10).returncode, 65)
        with self.assertRaisesRegex(ValueError, "embedded task"):
            replay.verify(kit, changed)

    def test_windows(self):
        for cpu in stream.CPUS:
            kit = self.kits / f"{cpu}-windows"
            exe = kit / "Todo.exe"
            replay.verify(kit, exe)
            data = exe.read_bytes()
            cmd = '"Todo.exe" /test'
            self.assertEqual(windows(cpu, data, cmd), 0)
            changed = damaged(data, (kit / "pixels.ksm").read_bytes())
            self.assertEqual(windows(cpu, changed, cmd), 65)

    def test_macos(self):
        for cpu in stream.CPUS:
            kit = self.kits / f"{cpu}-macos"
            symbols = subprocess.check_output(["llvm-nm", "-g", kit / "bridge.a"], text=True)
            for entry in ("_kern_stream", "_kern_pixels"):
                self.assertEqual(symbols.count(" T "+entry+"\n"), 1)
            obj = subprocess.check_output(["llvm-ar", "p", kit / "bridge.a", "pixels.o"])
            task = (kit / "pixels.ksm").read_bytes()
            self.assertEqual(obj.count(task), 1)
            self.assertEqual(obj[104:110], b"__text")
            start, = struct.unpack_from("<I", obj, 152)
            code = obj[start:obj.index(task, start)+len(task)]
            self.macos_call(cpu, code, task, FRAME, 0)
            self.macos_call(cpu, code, task, FRAME-1, 2)
            self.macos_call(cpu, code, task, OUTPUT_CAP, 0, window=True)
            self.macos_call(cpu, code, task, OUTPUT_CAP-1, 2, window=True)
            self.macos_call(cpu, damaged(code, task), task, FRAME, 65)
            for mode, action in (("default", "remove"), ("timed", "add")):
                frames = animated_commands(self.commands[cpu, "todo"], 1, mode, animation.EDITS[action], 9)
                packet = next(data for i, data in enumerate(frames) if i == 20)
                self.macos_call(cpu, code, task, FRAME, 0, packet=packet)

    def macos_call(self, cpu, code, task, cap, status, window=False, packet=None):
        size, = struct.unpack_from("<I", task, 8)
        vm, reg, pc, sp, saved = machine(cpu, "macos", code, size)
        page = abi.PAGE
        vm.mem_map(abi.INPUT+page, page, abi.RW)
        length = OUTPUT_CAP if window else FRAME
        vm.mem_map(abi.OUTPUT+page, length//page*page, abi.RW)
        data = packet if packet is not None else self.canvases["crowded"]
        if window:
            data = b"RT2X"+window_input(self.commands[cpu, "todo"], "timed", CASES["overflow"])
        vm.mem_write(abi.INPUT, data)
        poison = b"\xa5"*(length+16)
        vm.mem_write(abi.OUTPUT, poison)
        vm.mem_write(ARENA+32, struct.pack("<6Q", abi.INPUT, len(data), 0, abi.OUTPUT+8, cap, 0))
        before = [vm.reg_read(reg(r)) for r in saved]
        arm = cpu == "aarch64"
        vm.reg_write(reg("X0" if arm else "RDI"), ARENA)
        vm.emu_start(abi.CODE, abi.RETURN, timeout=10_000_000)
        self.assertEqual(vm.reg_read(pc), abi.RETURN)
        self.assertEqual(vm.reg_read(sp), abi.TOP)
        self.assertEqual(vm.reg_read(reg("X0" if arm else "RAX")), status)
        self.assertEqual([vm.reg_read(reg(r)) for r in saved], before)
        consumed, = struct.unpack("<Q", vm.mem_read(ARENA+48, 8))
        written, = struct.unpack("<Q", vm.mem_read(ARENA+72, 8))
        self.assertEqual(consumed, 0 if status == 65 else len(data))
        self.assertEqual(written, 0 if status else length)
        out = vm.mem_read(abi.OUTPUT, len(poison))
        if status:
            self.assertTrue(out == poison)
        else:
            self.assertEqual(out[:8]+out[-8:], poison[:16])
            if packet is not None:
                local = run(self.commands[cpu, "pixels"], packet)
                self.assertEqual(sha256(out[8:-8]).digest(), sha256(local).digest())
            elif window:
                digest_value = sha256(rgba(out[8:-8])).hexdigest()
                self.assertEqual(digest_value, self.window["rgba_sha256"]["2-timed-overflow"])
            else:
                self.assert_frame("crowded", out[8:-8])
