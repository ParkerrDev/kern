"""Binary64 as text with text/float_storage.kn and text/float.kn, on both targets.

The reference is Python's repr, which gives the shortest decimal that
reads back to the same binary64 and, among those, the one closest to it.
Its digits are written in serde_json 1.0.157's notation: fixed when the
leading digit's power of ten is from -5 to 15, with ".0" after a whole
number, and otherwise d.ddd, "e", the sign and the exponent. Every text
must also read back, through Python's exact parser, to the bits it came
from.
"""
from pathlib import Path
import decimal
import random
import struct
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
TARGETS = (("x86_64", ROOT / "kern", []), ("aarch64", ROOT / "kern-cross", ["qemu-aarch64-static"]))

# Reads one decimal u64 per line, the bits of a binary64, and writes the
# text sf_text gives for each, one per line.
PROGRAM = """task {
  buf inb[4194304];
  include "text/float_storage.kn"
  buf outb[4194304];
  include "text/float.kn"
  proc main() {
    var n = 0;
    var got = read(0, inb, 0, len(inb));
    while got > 0 {
      n = n + got;
      if n == len(inb) { fail("input too large"); }
      got = read(0, inb, n, len(inb) - n);
    }
    var i = 0;
    var o = 0;
    while i < n {
      var v = 0u;
      while inb[i] != 10 {
        v = v * 10u + u64(inb[i] - 48);
        i = i + 1;
      }
      i = i + 1;
      let k = sf_text(v);
      copybytes(outb, o, sf_out, 0, k);
      outb[o + k] = 10;
      o = o + k + 1;
      if o > len(outb) - 64 {
        write(1, outb, 0, o);
        o = 0;
      }
    }
    write(1, outb, 0, o);
    return 0;
  }
}
"""


def value(bits):
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def expect(bits):
    x = value(bits)
    sign = "-" if bits >> 63 else ""
    if x == 0:
        return sign + "0.0"
    t = decimal.Decimal(repr(abs(x))).as_tuple()
    digits = "".join(map(str, t.digits)).rstrip("0") or "0"
    exp = t.exponent + len(t.digits) - 1
    n = len(digits)
    if -5 <= exp <= 15:
        if n - 1 <= exp:
            return sign + digits + "0" * (exp - n + 1) + ".0"
        if exp >= 0:
            return sign + digits[:exp + 1] + "." + digits[exp + 1:]
        return sign + "0." + "0" * (-exp - 1) + digits
    return sign + digits[0] + ("." + digits[1:] if n > 1 else "") + ("e-" if exp < 0 else "e+") + str(abs(exp))


def cases():
    """Every binary exponent at its ends, the neighbours of powers of ten
    and of a few round values, then random bit patterns and decimals."""
    picked = []
    for e in range(2047):
        picked += [e << 52, (e << 52) | 1, (e << 52) | ((1 << 52) - 1), (e << 52) | (1 << 51)]
    for p in range(-324, 309):
        for d in ("1", "2", "5", "9", "1.5", "9.5", "9.999999999999999"):
            v = float(f"{d}e{p}")
            if 0 < v < float("inf"):
                b = struct.unpack("<Q", struct.pack("<d", v))[0]
                picked += [b - 1, b, b + 1]
    r = random.Random(1)
    picked += [r.getrandbits(63) for _ in range(40000)]
    picked += [struct.unpack("<Q", struct.pack("<d", round(r.uniform(-1e6, 1e6), r.randint(0, 9))))[0]
               for _ in range(10000)]
    picked = [b for b in picked if (b >> 52) & 2047 != 2047]
    picked += [b | (1 << 63) for b in picked[::7]]
    return picked


class FloatText(unittest.TestCase):
    def test_shortest_text_matches_python(self):
        bits = cases()
        stream = "".join(f"{b}\n" for b in bits).encode()
        want = [expect(b) for b in bits]
        for target, compiler, runner in TARGETS:
            with self.subTest(target=target), tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "float.kn"
                path.write_text(PROGRAM)
                command = [compiler, "build", path, "--include", ROOT, "--io", "-o", Path(tmp) / "float"]
                if target == "aarch64":
                    command[3:3] = ["--target", "aarch64"]
                subprocess.run(command, check=True)
                result = subprocess.run(runner + [Path(tmp) / "float"], input=stream, capture_output=True,
                                        timeout=1200)
                self.assertEqual(result.returncode, 0, result.stderr)
                got = result.stdout.decode().split("\n")[:-1]
                self.assertEqual(len(got), len(bits))
                for b, g, w in zip(bits, got, want):
                    self.assertEqual(g, w, hex(b))
                    self.assertEqual(struct.unpack("<Q", struct.pack("<d", float(g)))[0], b, g)


    def test_host_globals_keep_common_names(self):
        """A host's globals may use the names a fragment's locals would
        otherwise take, since those start with fl_."""
        program = """task {
  var i;
  var n;
  var done;
  var carry;
  var e;
  var x;
  include "text/float_storage.kn"
  include "text/float.kn"
  proc main() {
    i = sf_text(to_bits(0.1f64));
    n = i;
    done = 1;
    carry = done;
    e = carry;
    x = e;
    write(1, sf_out, 0, n + x - 1);
    byte(1, 10);
    return 0;
  }
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "host.kn"
            path.write_text(program)
            subprocess.run([ROOT / "kern", "build", path, "--include", ROOT, "--io", "-o", Path(tmp) / "host"],
                           check=True)
            result = subprocess.run([Path(tmp) / "host"], capture_output=True, timeout=60)
            self.assertEqual((result.returncode, result.stdout, result.stderr), (0, b"0.1\n", b""))

if __name__ == "__main__":
    unittest.main()
