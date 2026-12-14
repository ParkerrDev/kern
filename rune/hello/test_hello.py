"""Replay the original Lights example and compare its observable state."""
import ctypes
import subprocess
import tempfile
import unittest
from hashlib import sha256
from math import exp, pi
from pathlib import Path

from native.desktop.build import CPUS, build, module_object
from rune.hello.build import SPEC, compose
from rune.hello.replay import embedded

MIN = -(1 << 63)
MAX = (1 << 63) - 1


class Hello(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        self.source = compose(self.work)
        self.output = self.work / "lights"

    def get(self, state, event, field, x=160, y=116):
        command = [*self.runner, self.output, *map(str, (*state, event, field, x, y))]
        return int(subprocess.check_output(command, timeout=10))

    def transition(self, state, event, x=160, y=116):
        return tuple(self.get(state, event, field, x, y) for field in range(3))

    def replay(self):
        off = (0, 0, 0)
        self.assertEqual(self.get(off, 1, 6, 146, 106), 1)
        self.assertEqual(self.get(off, 1, 6, 145, 106), 0)
        self.assertEqual(self.get(off, 4, 8), 0)
        geometry = [self.get(off, 4, i) for i in (3, 4, 5, 6, 7)]
        self.assertEqual(geometry, [1410000, 1051250, 20000, 1, 0])
        for x, y in [(140, 116), (141, 105), (179, 116), (160, 127), (MIN, MAX), (MAX, MIN)]:
            self.assertEqual(self.transition(off, 1, x, y), off)
        for event in range(1, 5):
            self.assertEqual(self.transition(off, event), (1, 0, 0))
        state = self.transition(off, 1)
        self.assertEqual(self.get(state, 4, 7), 1)
        self.assertEqual(self.get(state, 4, 8), 160000)
        for i in range(1, 67):
            state = self.transition(state, 0)
            self.assertEqual(state[0], 1)
            t = (2 * pi / 0.25) * i / 60
            self.assertAlmostEqual(state[1]/10000, 16*(1-(1+t)*exp(-t)), delta=0.002)
            if i == 6:
                self.assertTrue(0 < state[1] < 160000)
                reversed_state = self.transition(state, 2)
                self.assertEqual(reversed_state, (0, *state[1:]))
                self.assertEqual(self.transition(reversed_state, 3), state)
        self.assertEqual(state, (1, 160000, 0))
        self.assertEqual(self.get(state, 4, 5) - geometry[2], 160000)
        for args in [((2, 0, 0), 0, 0), ((1, 0, MIN), 4, 1), (off, -1, 2), (off, 0, 9)]:
            self.assertEqual(self.get(*args), MIN)

    def test_scene(self):
        for cpu in CPUS:
            with self.subTest(cpu=cpu):
                build(self.source, SPEC, self.output, cpu+"-linux")
                self.runner = ["qemu-aarch64-static"] if cpu == "aarch64" else []
                self.replay()

    def test_window_bridge(self):
        obj, arity = module_object(self.work, self.source, SPEC, "x86_64", "linux")
        self.assertEqual(arity, 7)
        lib = self.work / "lights.so"
        subprocess.run(["clang", "-shared", "-nostdlib", obj, "-o", lib], check=True)
        query = ctypes.CDLL(str(lib)).kern_run
        word = ctypes.c_longlong
        query.argtypes = [ctypes.POINTER(word), ctypes.POINTER(word)]
        query.restype = ctypes.c_int

        def step(state, event):
            values = []
            for field in range(3):
                args = (word * 7)(*state, event, field, 160, 116)
                result = word()
                self.assertEqual(query(args, ctypes.byref(result)), 0)
                values.append(result.value)
            return tuple(values)

        state = step((0, 0, 0), 1)
        for _ in range(6):
            state = step(state, 0)
        self.assertEqual(state, (1, 114468, 818637))
        for _ in range(60):
            state = step(state, 0)
        self.assertEqual(state, (1, 160000, 0))

    def test_packaged_module(self):
        module_object(self.work, self.source, SPEC, "x86_64", "linux")
        payload = (self.work / "module.kpm").read_bytes()
        digest = sha256(payload).hexdigest()
        prefix = b"KPM1" + bytes(64)
        embedded(prefix + payload + bytes(32), digest)
        changed = bytearray(payload)
        changed[40] ^= 1
        for invalid in (prefix, changed, payload[:-1], payload * 2):
            with self.assertRaises(ValueError):
                embedded(invalid, digest)

    def test_wrong_layout_activation_and_motion(self):
        for field, wrong in [(3, "1400000"), (0, "int(on==0)"), (1, "p")]:
            compose(self.work, "fn main(on,p,v,e,f,x,y) = "
                    f"if f=={field} {{ {wrong} }} else {{ lights(on,p,v,e,f,x,y) }}")
            p = subprocess.run(["./kern-cross", "build", self.source, "--spec", SPEC,
                                "--module", "-o", self.output], check=False, capture_output=True, timeout=20)
            self.assertEqual(p.returncode, 1)
            self.assertIn(b"E34", p.stderr)
            self.assertFalse(self.output.exists())


if __name__ == "__main__":
    unittest.main()
