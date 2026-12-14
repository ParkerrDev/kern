"""UTF-8 validation of byte slices in tasks, on both targets, and the
Unicode case tables and character properties in text/.

The reference is Python's strict UTF-8 decoder: the result of
utf8(b,start,n) must equal start plus the position of the first byte the
decoder rejects, or start+n when the slice decodes.
"""
from pathlib import Path
import random
import struct
import subprocess
import sys
import os
import tempfile
import unicodedata
import unittest

ROOT = Path(__file__).resolve().parents[1]
TARGETS = (("x86_64", ROOT / "kern", []), ("aarch64", ROOT / "kern-cross", ["qemu-aarch64-static"]))

# Prints utf8(b,s,n)-s and the same for the slice that skips the first byte.
SCAN = """task {
  buf data[16777216];
  proc main() {
    var used=0;
    var n=read(0,data,0,len(data));
    while n>0 {
      used=used+n;
      if used==len(data) { fail("input too large"); }
      n=read(0,data,used,len(data)-used);
    }
    var at=0;
    while at<used {
      let f=load32(data,at);
      let s=at+4;
      number(1,utf8(data,s,f)-s);
      byte(1,32);
      if f>0 { number(1,utf8(data,s+1,f-1)-s-1); } else { number(1,-1); }
      byte(1,10);
      at=s+f;
    }
    return 0;
  }
}
"""

# The slice rules shared with the other byte operations.
BOUNDS = """task {
  buf data[8];
  proc main() {
    data[7]=195;
    number(1,utf8(data,8,0)); byte(1,32);
    number(1,utf8(data,0,8)); byte(1,32);
    borrow view=data { number(1,utf8(view,7,1)); }
    byte(1,10);
    if argc()==2 { number(1,utf8(data,-1,1)); }
    if argc()==3 { number(1,utf8(data,1,8)); }
    if argc()==4 { number(1,utf8(data,9,0)); }
    return 0;
  }
}
"""

PROPS = ("alphabetic", "lowercase", "uppercase", "cased", "case_ignorable", "white_space", "numeric")

# Code points with each property in the Unicode 17.0.0 data files.
PROP_COUNTS = {"alphabetic": 147421, "lowercase": 2595, "uppercase": 2006, "cased": 4632,
               "case_ignorable": 2794, "white_space": 25, "numeric": 1924}

WHITE_SPACE = set(range(9, 14)) | {32, 133, 160, 5760} | set(range(8192, 8203)) | {
    8232, 8233, 8239, 8287, 12288}

# Members through Other_Alphabetic, Other_Lowercase and Other_Uppercase,
# and titlecase letters, which are neither lowercase nor uppercase.
PROP_FACTS = [
    ("alphabetic", 0x345, True), ("alphabetic", 0xE31, True), ("alphabetic", 0x2160, True),
    ("alphabetic", 0x24B6, True), ("alphabetic", 0x300, False), ("alphabetic", 0x5F, False),
    ("lowercase", 0xAA, True), ("lowercase", 0x345, True), ("lowercase", 0x2170, True),
    ("lowercase", 0x1C5, False), ("lowercase", 0x295, False),
    ("uppercase", 0x2160, True), ("uppercase", 0x24B6, True), ("uppercase", 0x1F130, True),
    ("uppercase", 0x1C5, False), ("numeric", 0x2160, True), ("numeric", 0xBD, True),
    ("numeric", 0x11DE0, True), ("white_space", 0x200B, False), ("white_space", 0x180E, False),
    ("cased", 0x1C5, True), ("cased", 0xAA, True), ("cased", 0x31, False), ("cased", 0x295, False),
    ("case_ignorable", 0x2E, True), ("case_ignorable", 0x3A, True), ("case_ignorable", 0x27, True),
    ("case_ignorable", 0x300, True), ("case_ignorable", 0x61, False), ("case_ignorable", 0x2C, False),
]

# Prints each run of code points with property PROP as "first last".
DUMP = """task {
  buf out[1048576];
  proc main() {
    var o=0;
    var c=0;
    var inside=0;
    while c<=1114112 {
      var now=0;
      if c<1114112 && is_PROP(c) { now=1; }
      if now!=inside {
        if now==1 {
          o=putnum(out,o,c);
          out[o]=32;
        } else {
          o=putnum(out,o,c-1);
          out[o]=10;
        }
        o=o+1;
        inside=now;
      }
      c=c+1;
    }
    write(1,out,0,o);
    return 0;
  }
}
"""


def prefix(text):
    try:
        text.decode("utf-8")
        return len(text)
    except UnicodeDecodeError as error:
        return error.start


def cases():
    out = [bytes([a]) for a in range(256)]
    out += [bytes([a, b]) for a in range(256) for b in range(256)]
    probes = (0x00, 0x41, 0x7F, 0x80, 0x8F, 0x90, 0x9F, 0xA0, 0xBF, 0xC0, 0xFF)
    out += [bytes([a, b, c]) for a in range(0xC0, 0x100) for b in range(256) for c in probes]
    out += [bytes([a, b, c, d]) for a in range(0xF0, 0xF8) for b in range(256)
            for c in (0x41, 0x80, 0xBF) for d in (0x41, 0x80, 0xBF, 0xC0)]
    pieces = [b"a", b"z", b"\x7f", "é".encode(), "日".encode(), "🦀".encode(), "\U0010ffff".encode(),
              b"\x80", b"\xc3", b"\xed\xa0\x80", b"\xf4\x90\x80\x80", b"\xe6\x97"]
    rng = random.Random(8)
    for _ in range(20000):
        text = b"".join(rng.choice(pieces[:7]) for _ in range(rng.randrange(0, 60)))
        if rng.random() < 0.5 and text:
            at = rng.randrange(len(text))
            text = text[:at] + rng.choice(pieces[7:]) + text[at:]
        out.append(text)
    for run in range(12, 36):
        for tail in pieces:
            out.append(b"x" * run + tail + b"y" * 20)
    return out


def build(compiler, target, source, folder, name):
    path = folder / f"{name}.kn"
    path.write_text(source)
    command = [compiler, "build", path, "--io", "-o", folder / name]
    if target == "aarch64":
        command[4:4] = ["--target", "aarch64"]
    subprocess.run(command, check=True)
    return folder / name


class Text(unittest.TestCase):
    def test_prefixes_match_the_strict_decoder(self):
        inputs = cases()
        stream = b"".join(struct.pack("<I", len(t)) + t for t in inputs)
        expected = "".join(f"{prefix(t)} {prefix(t[1:]) if t else -1}\n" for t in inputs)
        for target, compiler, runner in TARGETS:
            with self.subTest(target=target), tempfile.TemporaryDirectory() as tmp:
                program = build(compiler, target, SCAN, Path(tmp), "scan")
                result = subprocess.run(runner + [program], input=stream, capture_output=True, timeout=600)
                self.assertEqual(result.returncode, 0, result.stderr)
                got = result.stdout.decode().splitlines()
                want = expected.splitlines()
                self.assertEqual(len(got), len(want))
                for text, a, b in zip(inputs, got, want):
                    self.assertEqual(a, b, text)

    def test_slice_bounds(self):
        for target, compiler, runner in TARGETS:
            with self.subTest(target=target), tempfile.TemporaryDirectory() as tmp:
                program = build(compiler, target, BOUNDS, Path(tmp), "bounds")
                ok = subprocess.run(runner + [program], capture_output=True, timeout=60)
                self.assertEqual((ok.returncode, ok.stdout), (0, b"8 7 7\n"))
                for extra in (["a"], ["a", "b"], ["a", "b", "c"]):
                    bad = subprocess.run(runner + [program, *extra], capture_output=True, timeout=60)
                    self.assertEqual((bad.returncode, bad.stdout), (2, b"8 7 7\n"), extra)

    def test_name_stays_a_field_and_a_pure_identifier(self):
        field = """layout Row { utf8:u8 }
task {
  buf row:Row[1];
  proc main() { row[0].utf8=5; number(1,row[0].utf8); return 0; }
}
"""
        pure = "fn utf8(x) = if x < 0 { 0 } else { x / 2 }\nfn main(x) = utf8(x)\n"
        with tempfile.TemporaryDirectory() as tmp:
            program = build(ROOT / "kern", "x86_64", field, Path(tmp), "field")
            self.assertEqual(subprocess.run([program], capture_output=True).stdout, b"5")
            (Path(tmp) / "pure.kn").write_text(pure)
            subprocess.run([ROOT / "kern", "build", Path(tmp) / "pure.kn", "-o", Path(tmp) / "pure"], check=True)
            self.assertEqual(subprocess.run([Path(tmp) / "pure", "9"], capture_output=True).stdout, b"4\n")
    def test_stream_example_carries_split_characters(self):
        rng = random.Random(3)
        inputs = [b"", "h\u00e9llo".encode(), b"ab\xc3", b"ab\xed\xa0\x80", b"\xff" + b"a" * 9]
        for size in (65535, 65536, 65537, 200001):
            text = ("a" + "\u65e5" * size).encode()
            inputs += [text, text + b"\xe6\x97", text[:-1], text + b"\x80" + b"z" * 5]
        inputs.append(b"".join(rng.choice([b"x", "\U0001f980".encode()]) for _ in range(90000)))
        for target, compiler, runner in TARGETS:
            with self.subTest(target=target), tempfile.TemporaryDirectory() as tmp:
                program = Path(tmp) / "utf8"
                command = [compiler, "build", ROOT / "examples/utf8.kn", "--io", "-o", program]
                if target == "aarch64":
                    command[4:4] = ["--target", "aarch64"]
                subprocess.run(command, check=True)
                for text in inputs:
                    result = subprocess.run(runner + [program], input=text, capture_output=True, timeout=60)
                    end = prefix(text)
                    want = (0, b"") if end == len(text) else (1, f"{end}\n".encode())
                    self.assertEqual((result.returncode, result.stdout), want, len(text))

    def test_case_tables_match_unicode(self):
        # Unicode 17.0 added these case pairs. Python 3.14 still has 16.0.
        pairs = [(0xA7CE, 0xA7CF), (0xA7D2, 0xA7D3), (0xA7D4, 0xA7D5)]
        pairs += [(0x16EA0 + i, 0x16EBB + i) for i in range(25)]
        self.assertIn(unicodedata.unidata_version, ("16.0.0", "17.0.0"))
        newer = unicodedata.unidata_version == "16.0.0"
        upper = {small: big for big, small in pairs} if newer else {}
        lower = {big: small for big, small in pairs} if newer else {}
        lines = []
        for c in range(0x110000):
            if 0xD800 <= c < 0xE000:
                continue
            u = [upper[c]] if c in upper else [ord(x) for x in chr(c).upper()]
            l = [lower[c]] if c in lower else [ord(x) for x in chr(c).lower()]
            if u != [c] or l != [c]:
                lines.append(f"{c}:{' '.join(map(str, u))}/{' '.join(map(str, l))}")
        want = "\n".join(lines) + "\n"
        source = (ROOT / "text/case.kn").read_text() + (ROOT / "text/case_check.kn").read_text()
        for target, compiler, runner in TARGETS:
            with self.subTest(target=target), tempfile.TemporaryDirectory() as tmp:
                program = build(compiler, target, source, Path(tmp), "case")
                result = subprocess.run(runner + [program], capture_output=True, timeout=300)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout.decode(), want)

    def test_case_tables_regenerate(self):
        folder = os.environ.get("KERN_UCD")
        if not folder:
            self.skipTest("set KERN_UCD to a folder with the Unicode 17.0.0 data files")
        files = [Path(folder) / name for name in ("UnicodeData.txt", "SpecialCasing.txt")]
        result = subprocess.run([sys.executable, "-B", ROOT / "text/case.py", *files],
                                capture_output=True, check=True)
        self.assertEqual(result.stdout, (ROOT / "text/case.kn").read_bytes())

    def test_props_match_unicode(self):
        sets = {}
        for target, compiler, runner in TARGETS:
            with self.subTest(target=target), tempfile.TemporaryDirectory() as tmp:
                for name in PROPS:
                    source = (ROOT / f"text/props/{name}.kn").read_text() + DUMP.replace("PROP", name)
                    program = build(compiler, target, source, Path(tmp), name)
                    result = subprocess.run(runner + [program], capture_output=True, timeout=300)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    found = set()
                    for line in result.stdout.decode().splitlines():
                        first, last = map(int, line.split())
                        found.update(range(first, last + 1))
                    if name in sets:
                        self.assertEqual(found, sets[name], name)
                    sets[name] = found
        for name, count in PROP_COUNTS.items():
            self.assertEqual(len(sets[name]), count, name)
        self.assertEqual(sets["white_space"], WHITE_SPACE)
        # Python 3.14 has Unicode 16.0. Unicode 17.0 adds these numbers and
        # makes U+0295 a Lo letter instead of Ll.
        numeric_17 = set(range(0x11DE0, 0x11DEA)) | set(range(0x16FF4, 0x16FF7))
        self.assertIn(unicodedata.unidata_version, ("16.0.0", "17.0.0"))
        newer = unicodedata.unidata_version == "16.0.0"
        categories = [unicodedata.category(chr(c)) for c in range(0x110000)]
        numeric = {c for c, cat in enumerate(categories) if cat in ("Nd", "Nl", "No")}
        self.assertEqual(sets["numeric"], numeric | numeric_17 if newer else numeric)
        letters = {c for c, cat in enumerate(categories) if cat[0] == "L" or cat == "Nl"}
        self.assertLessEqual(letters, sets["alphabetic"])
        self.assertLessEqual({c for c, cat in enumerate(categories) if cat == "Lu"}, sets["uppercase"])
        small = {c for c, cat in enumerate(categories) if cat == "Ll"} - ({0x295} if newer else set())
        self.assertLessEqual(small, sets["lowercase"])
        self.assertEqual(sets["cased"], sets["lowercase"] | sets["uppercase"] | {
            c for c, cat in enumerate(categories) if cat == "Lt"})
        marks = {c for c, cat in enumerate(categories) if cat in ("Mn", "Me", "Cf", "Lm", "Sk")}
        self.assertLessEqual(marks, sets["case_ignorable"])
        for name, code, want in PROP_FACTS:
            self.assertEqual(code in sets[name], want, (name, hex(code)))

    def test_props_regenerate(self):
        folder = os.environ.get("KERN_UCD")
        if not folder:
            self.skipTest("set KERN_UCD to a folder with the Unicode 17.0.0 data files")
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run([sys.executable, "-B", ROOT / "text/props.py", folder, tmp], check=True)
            for name in PROPS:
                self.assertEqual((Path(tmp) / f"{name}.kn").read_bytes(),
                                 (ROOT / f"text/props/{name}.kn").read_bytes(), name)


if __name__ == "__main__":
    sys.exit(unittest.main())
