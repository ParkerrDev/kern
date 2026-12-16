"""Contiguous 32-bit fields passed to task procedures and pure helpers."""
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest


def fields(count, capacity, start, change=None):
    names = [f"x{i}" for i in range(count)]
    terms = [f"{i+1}*{name}" for i, name in enumerate(names)]
    args = ["load32(a,p)"] + [f"load32(a,p+{4*i})" for i in range(1, count)]
    if change:
        args[-1] = change
    return f"""task {{
  buf a[{capacity}];
  proc sum({','.join(names)}) {{ return {'+'.join(terms)}; }}
  proc main() {{
    var p={start};
    if read(0,a,0,len(a)) != len(a) {{return 1;}}
    byte(1,65);
    number(1,sum({','.join(args)}));
    return 0;
  }}
}}"""


def weighted(data, start, count):
    words = struct.unpack_from(f"<{count}I", data, start)
    return str(sum((i+1)*v for i, v in enumerate(words))).encode()


class WordArguments(unittest.TestCase):
    def compare(self, text, data, expected, fused):
        with tempfile.TemporaryDirectory(dir="build") as folder:
            path = Path(folder) / "args.metl"
            path.write_text(text)
            exe = path.with_suffix("")
            for opt in (False, True):
                cmd = ["./metal", "build", path, "--io", "-o", exe]
                if opt:
                    cmd.append("--opt")
                subprocess.run([*cmd, "--map"], check=True, timeout=10)
                image = exe.read_bytes()
                subprocess.run(cmd, check=True, timeout=10)
                self.assertEqual(exe.read_bytes(), image)
                self.assertEqual(image.count(bytes.fromhex("41 8b 8c 07")), fused if opt else 0)
                p = subprocess.run([exe], input=data, capture_output=True, timeout=5)
                self.assertEqual((p.returncode, p.stdout), expected)
                if opt:
                    self.assertEqual(p.stderr, errors)
                else:
                    errors = p.stderr

    def test_extents(self):
        for count in (1, 2, 3, 4, 6, 7, 8, 16, 31, 32):
            for pad in (0, 3):
                n = count * 4 + pad
                data = bytes((255 - i * 37) % 256 for i in range(n))
                with self.subTest(count=count, pad=pad):
                    fused = count if count > 1 else 0
                    for start in (pad, pad+1, -1, (1 << 63)-1):
                        expected = (0, b"A"+weighted(data, pad, count)) if start == pad else (2, b"A")
                        self.compare(fields(count, n, start), data, expected, fused)
        for n in (1, 3, 4, 7, 11):
            self.compare(fields(3, n, 0), bytes(n), (2, b"A"), 0)

    def test_fallback(self):
        data = bytes(range(16))
        for replacement, offset in (("load32(a,p+3)", 3), ("load32(a,p+9)", 9),
                                    ("load32(a,p)", 0), ("load32(a,p+4)", 4)):
            answer = weighted(data[:8] + data[offset:offset+4], 0, 3)
            self.compare(fields(3, 16, 0, replacement), data, (0, b"A"+answer), 0)
        other = fields(2, 16, 0, "load32(b,p+4)").replace("buf a[16];", "buf a[16]; buf b[16];")
        self.compare(other, data, (0, b"A"+weighted(data, 0, 1)), 0)
        index = fields(2, 16, 0, "load32(a,q+4)").replace("var p=0;", "var p=0; var q=1;")
        self.compare(index, data, (0, b"A"+weighted(data[:4]+data[5:], 0, 2)), 0)

    def test_effect_order(self):
        for start, output in ((0, b"AB"), (-1, b"A")):
            source = fields(2, 8, start, "load32(a,p+mark())")
            source = source.replace("proc main()", "proc mark(){byte(1,66); return 5;} proc main()")
            self.compare(source, bytes(8), (2, output), 0)
