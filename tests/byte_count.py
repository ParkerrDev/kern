"""Differential tests for counted byte comparisons and their scalar exits."""
from itertools import permutations
import operator
from pathlib import Path
import random
import subprocess
import tempfile
import unittest

OPS = {"<": operator.lt, "<=": operator.le, ">": operator.gt, ">=": operator.ge,
       "==": operator.eq, "!=": operator.ne}
MAX = 2**63 - 1


def program(op, start=0, limit=255, initial=0, order="vij", pad=0):
    values = dict(v=initial, i=limit, j=start)
    locals_ = "".join(f"var k{i}={i};" for i in range(pad))
    locals_ += "".join(f"var {name}={values[name]};" for name in order)
    uses = "".join(f" + k{i}" for i in range(pad))
    return f"""task {{
      buf a[256];
      buf b[257];
      proc count() {{
        {locals_}
        while j < i {{
          if a[j] {op} b[i] {{
            v = v + 1;
          }}
          j = j + 1;
        }}
        return v{uses};
      }}
      proc main() {{
        if read(0,a,0,256) != 256 {{return 1;}}
        if read(0,b,0,257) != 257 {{return 1;}}
        byte(1,65);
        number(1,count());
        return 0;
      }}
    }}"""


class ByteCount(unittest.TestCase):
    def compare(self, text, data, answer, vector=True):
        with tempfile.TemporaryDirectory(dir="build") as folder:
            path = Path(folder) / "count.kn"
            path.write_text(text)
            exe = path.with_suffix("")
            for opt in (False, True):
                cmd = ["./metal", "build", path, "--io", "-o", exe]
                if opt:
                    cmd.append("--opt")
                subprocess.run(cmd, check=True, timeout=10)
                image = exe.read_bytes()
                self.assertEqual(bytes.fromhex("660ff6d3") in image, opt and vector, text)
                subprocess.run([*cmd, "--map"], check=True, timeout=10)
                self.assertEqual(image, exe.read_bytes())
                p = subprocess.run([exe], input=data, capture_output=True, timeout=5)
                result = p.returncode, p.stdout, p.stderr
                if answer is None:
                    self.assertGreater(p.returncode, 0)
                    self.assertEqual(p.stdout, b"A")
                else:
                    self.assertEqual(result, (0, f"A{answer}".encode(), b""))
                if opt:
                    self.assertEqual(result, baseline)
                else:
                    baseline = result

    def test_lanes(self):
        rng = random.Random(9217)
        for op, test in OPS.items():
            for n in (*range(15, 33), 127, 128, 253, 256):
                start = 3 if n < 256 else 0
                data = bytearray(rng.randbytes(513))
                pivot = data[256+n] = (0, 1, 127, 128, 254, 255)[n % 6]
                data[n-1] = data[start] = pivot
                answer = sum(test(x, pivot) for x in data[start:n])
                self.compare(program(op, start, n), data, answer)

    def test_registers(self):
        for order in permutations("vij"):
            for pad in range(4):
                self.compare(program("<", order=order, pad=pad),
                             bytes(256) + bytes([255])*257, 255 + sum(range(pad)))

    def test_exits(self):
        data = bytes(256) + bytes([255])*257
        for start, limit in ((0, 0), (41, 40), (3, -1)):
            self.compare(program("<", start, limit), data, 0)
        for start, limit in ((-1, 40), (0, 257), (256, 257)):
            self.compare(program("<", start, limit), data, None)
        # The pivot is valid but the input is one byte short. Conversely
        # the last valid pivot may equal the exact input capacity.
        shorter = program("<", limit=193).replace("a[256]", "a[192]").replace("a,0,256) != 256", "a,0,192) != 192")
        self.compare(shorter, bytes(192) + bytes([255])*257, None)
        self.compare(shorter.replace("i=193", "i=192"), bytes(192) + bytes([255])*257, 192)
        for initial in (MAX, MAX-15, MAX-254):
            self.compare(program("<", initial=initial), data, None)
        self.compare(program("<", initial=MAX-255), data, MAX)
        self.compare(program("<", initial=MAX), bytes(513), MAX)
        self.compare(program("<").replace("j + 1", "j + 2"), data, 128, False)
        self.compare(program("<").replace("v + 1", "v + 2"), data, 510, False)
        self.compare(program("<").replace("v + 1", "v - 1"), data, -255, False)
        self.compare(program("<").replace("b[i]", "b[j]"), data, 255, False)
        self.compare(program("<").replace("j < i", "j <= i"), data, 256, False)


if __name__ == "__main__":
    unittest.main()
