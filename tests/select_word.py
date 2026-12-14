"""Check the exact x86-64 selection template and the guarded fallbacks."""
from itertools import product
import operator
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest

OPS = {"==": operator.eq, "!=": operator.ne, "<": operator.lt, ">=": operator.ge,
       "<=": operator.le, ">": operator.gt}
CODES = dict(zip(OPS, (0x44, 0x45, 0x4c, 0x4d, 0x4e, 0x4f), strict=True))
LO, HI = -(1 << 63), (1 << 63)-1
MIN, MAX = -(1 << 31), (1 << 31)-1
ENTER = bytes.fromhex("554889e54881ec00000000")
LEAVE = bytes.fromhex("c9c3")
JZ = bytes.fromhex("4885c00f84")


def run(*args):
    return subprocess.run(args, capture_output=True, check=True, timeout=12).stdout


def i32(n):
    return struct.pack("<i", n)


def load(key, slots, cx):
    if key in slots:
        d = slots[key]
        if -128 <= d < 128:
            return bytes([0x48, 0x8b, 0x45 + 8*cx, d & 255])
        return bytes([0x48, 0x8b, 0x85 + 8*cx]) + i32(d)
    return bytes([0x48, 0xc7, 0xc0 + cx]) + i32(key)


def template(a, b, op, yes, no, slots):
    code = load(a, slots, False)
    if b in slots:
        code += load(b, slots, True) + bytes.fromhex("4839c8")
    else:
        code += bytes.fromhex("483d") + i32(b)
    cc = CODES[op]
    if yes == a or no == b:
        cc ^= 1
        yes, no = no, yes
    if no != a:
        code += load(no, slots, False)
    if yes != b or b not in slots:
        code += load(yes, slots, True)
    return code + bytes([0x48, 0x0f, cc, 0xc1])


class Select(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.src = Path(tmp.name) / "program.kn"
        self.exe = self.src.with_suffix(".elf")

    def build(self, text, *flags):
        self.src.write_text(text)
        run("./kern", "build", self.src, *flags, "-o", self.exe)
        image = self.exe.read_bytes()
        return image[176:int.from_bytes(image[24:32], "little")]

    def result(self, want, *args):
        self.assertEqual(run(self.exe, *map(str, args)), f"{want}\n".encode())

    def test_operand_combinations(self):
        forms = [("x", "y"), ("x", MIN), (MAX, "x"), (MIN, MAX), ("x", "x")]
        for (a, b), op in product(forms, OPS):
            slots = [s for s in ("x", "y") if s in (a, b)]
            offsets = {s: 16+8*i for i, s in enumerate(reversed(slots))}
            arms = sorted({a, b, MIN, MAX, -1, 0}, key=str)
            for yes, no in product(arms, repeat=2):
                text = f"fn main({','.join(slots)})=if {a}{op}{b} {{{yes}}} else {{{no}}}"
                with self.subTest(text=text):
                    body = self.build(text, "--no-solver")
                    shape = template(a, b, op, yes, no, offsets)
                    if a == "x" and b == MIN and (yes == "x") != (no == "x"):
                        expected = bytes.fromhex("488b442408") + shape[4:] + b"\xc3"
                    else:
                        expected = ENTER + shape + LEAVE
                    self.assertEqual(body, expected)
                    for x, y in [(LO, HI), (HI, LO), (MIN, MIN), (MAX, MAX), (-1, 0)]:
                        env = {"x": x, "y": y}
                        choose = OPS[op](env.get(a, a), env.get(b, b))
                        take = yes if choose else no
                        self.result(env.get(take, take), *(env[s] for s in slots))
                        if not slots:
                            break

    def test_offsets(self):
        # Slots 120 and 128 straddle the signed byte boundary.
        params = [f"x{i}" for i in range(15)]
        stmt = "if x0<x1 {x0} else {x1}"
        expr = stmt
        for name in params[2:]:
            expr = f"max({expr},{name})"
        code = self.build(f"fn main({','.join(params)})={expr}", "--no-solver")
        self.assertIn(template("x0", "x1", "<", "x0", "x1", {"x0": 128, "x1": 120}), code)
        self.result(4, 5, 4, *([LO]*13))
        for n in (1, 16, 17):
            values = "let v0=x;" + "".join(f"let v{i}=v{i-1};" for i in range(1, n))
            key = f"v{n-1}"
            code = self.build(f"fn main(x)={{{values} if {key}>0 {{{key}}} else {{0}}}}", "--no-solver")
            self.assertIn(template(key, 0, ">", key, 0, {key: -8*n}), code)
            self.result(0, LO)
            self.result(HI, HI)

    def test_preserve_conditional_evaluation(self):
        for text, value, answer in [
            ("fn main(x)=if x==0 {7} else {42/x}", 0, 7),
            ("fn part(x)=x\nfn main(x)=if x==0 {part(x)} else {1}", 0, 0),
            ("fn main(x)={keep y=x; if x>0 {y} else {0}}", HI, HI),
            ("fn main(x)=if x>0 {4294967296} else {x}", 9, 4294967296),
            ("fn main(x)=if x>0 {x} else {if x==0 {7} else {0}}", 0, 7),
        ]:
            with self.subTest(text=text):
                self.assertIn(JZ, self.build(text))
                self.result(answer, value)
        self.assertIn(JZ, self.build("fn main(x,y)=if x>2 {y} else {x}"))
        self.result(HI, 3, HI)

    def test_lean_images(self):
        root = Path(__file__).resolve().parents[1]
        folder = self.src.parent
        sources = {name: f"fn main(x,y)=if x{op}y {{-2147483648}} else {{x}}"
                   for name, op in zip(("eq", "ne", "lt", "ge", "le", "gt"), OPS, strict=True)}
        sources["max"] = "fn main(x,y)=if x>=y {x} else {y}"
        sources["node"] = "fn main(x)=if x==65535 {-65536} else {x}"
        sources["packed"] = """fn start(x)=if x==3 {42} else {x}
fn middle(x)=start(if x==5 {3} else {x})
fn main(x)=middle(if x==7 {5} else {x})"""
        for name, source in sources.items():
            self.build(source, "--no-solver")
            self.exe.rename(folder / name)
        lean = ["lean", "-j1", "-DwarningAsError=true"]
        run(*lean, "-o", folder / "Select.olean", "proofs/Select.lean")

        chain = run("env", f"LEAN_PATH={folder}", *lean, "proofs/RegisterChain.lean")
        self.assertIn(b"RegisterChain.internalEntry", chain)
        self.assertNotIn(b"sorryAx", chain)

        def proof():
            return subprocess.run([*lean, root / "proofs/SelectImage.lean"], cwd=folder,
                                  env=dict(os.environ, LEAN_PATH=str(folder)),
                                  capture_output=True, timeout=45)

        checked = proof()
        self.assertEqual(checked.returncode, 0, checked.stdout + checked.stderr)
        self.assertNotIn(b"sorryAx", checked.stdout)
        for name in ("signed", "inverted", "node", "packed"):
            self.assertIn(f"'Select.{name}' depends on axioms".encode(), checked.stdout)
        # Exchanging two intact groups changes the composition at x=7.
        packed = folder / "packed"
        original = packed.read_bytes()
        packed.write_bytes(original[:181]+original[198:215]+original[181:198]+original[215:])
        shuffled = proof()
        self.assertNotEqual(shuffled.returncode, 0)
        self.assertRegex((shuffled.stdout + shuffled.stderr).lower(), rb"type mismatch|tactic .rfl. failed")
        packed.write_bytes(original)
        # The Lean decoder ignores the checksum. Invert a valid condition
        # code and require the result theorem itself to fail.
        path = folder / "eq"
        image = bytearray(path.read_bytes())
        cc = int.from_bytes(image[24:32], "little") - 4
        self.assertEqual(image[cc], 0x44)
        image[cc] = 0x45
        path.write_bytes(image)
        changed = proof()
        self.assertNotEqual(changed.returncode, 0)
        self.assertIn(b"type mismatch", (changed.stdout + changed.stderr).lower())

    def test_contract_and_map(self):
        text = "fn main(x,y)=if x>=y {x} else {y}"
        plain = self.build(text, "--no-solver")
        laws = self.src.with_suffix(".laws.kn")
        laws.write_text("law same(a,b)=main(a,b)==max(a,b)")
        checked = self.build(text, "--strict", "--laws", laws, "--map")
        self.assertEqual(plain, checked)
        self.assertTrue(Path(str(self.exe)+".kmap").is_file())
        self.result(HI, LO, HI)
        run("./kern", "audit", self.exe)


if __name__ == "__main__":
    unittest.main()
