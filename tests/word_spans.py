"""Compare both native wordspans implementations with Python byte ranges."""
from pathlib import Path
import random
import re
import subprocess
import tempfile

from call_registers import replay_model
from loop_registers import ROOT, require

PROBE = """task {
  buf data[67];
  buf result[65];
  words spans[65];
  proc main() {
    while read(0,data,0,67)==67 {
      var i=0;
      while i<65 { spans[i]=-1; i=i+1; }
      let n=wordspans(data,3+data[0],data[1],spans,data[2]);
      result[0]=n;
      i=0;
      while i<2*n { result[1+i]=spans[i]; i=i+1; }
      while i<65 {
        if spans[i]!=-1 { return 3; }
        i=i+1;
      }
      write(1,result,0,1+2*n);
    }
    return 0;
  }
}"""


def records():
    # Every transition mask with a clear carry, then with the preceding
    # block ending inside a word. Exercise both spellings of a separator.
    for mask in range(1 << 16):
        body = bytes(255 if mask >> j & 1 else (9 if j % 2 else 32) for j in range(16))
        yield 1, body, 32
        yield 0, b"\0"*16+body, 32
    rng = random.Random(174)
    for n in range(65):
        for start in range(65-n):
            alphabet = (0, 9, 32, 10, 32, 9, 33, 255)
            value = bytes(rng.choices(alphabet, k=n))
            for cap in (0, 1, rng.randint(2, 31), 32):
                yield start, value, cap
    yield 0, b"a "*32, 32


def inputs(path):
    expected = bytearray()
    with path.open("wb") as file:
        for i, (start, value, cap) in enumerate(records(), 1):
            file.write(bytes([start, len(value), cap]) + (b"!"*start+value).ljust(64, b"!"))
            fields = list(re.finditer(rb"[^ \t]+", value))[:cap]
            expected.append(len(fields))
            for field in fields:
                expected.extend(3+start+offset for offset in field.span())
    return i, expected


def check(emulate):
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as tmp:
        work = Path(tmp)
        arch = "aarch64" if emulate else "x86_64"
        binary = work/"scan"
        command = ["qemu-aarch64-static", binary] if emulate else [binary]
        src = work/"probe.kn"

        def build(program, *flags, target=arch):
            src.write_text(program)
            return subprocess.run([ROOT/"slop-cross", "build", src, "--io", "--no-solver",
                                   "--target", target, *flags, "-o", binary], capture_output=True, timeout=15)

        if not emulate:
            replay_model(work, "WordFields", {"propext, Quot.sound": "lane split parity",
                         "propext, Classical.choice, Quot.sound": "ordered bounded overlap"})
            stream = ("task {buf input[16];words s[2];proc chunk(n){return wordspans(input,0,n,s,1);}"
                      "proc main(){return 0;}}")
            bad = build(stream, "--stream", "--chunks", target="wasm32")
            require(bad.returncode and b"E09 wordspans requires a native target" in bad.stderr, bad.stderr)
        count, expected = inputs(work/"records")
        for flags in ([], ["--opt"]):
            result = build(PROBE, *flags)
            require(result.returncode == 0, result.stderr)
            with (work/"records").open("rb") as stream:
                run = subprocess.run(command, stdin=stream, capture_output=True, timeout=45)
            require(run.returncode == 0 and not run.stderr and run.stdout == expected, (arch, flags, run.stderr))
            for args in ("-1,0,s,0", "3,2,s,0", "4,1,s,1", "0,-1,s,1", "0,0,s,-1",
                         "0,0,s,2", "0,0,s,9223372036854775807"):
                result = build("task {buf b[4];words s[3];proc main(){let n=wordspans(b,"+args+
                               ");number(1,n);return 0;}}", *flags)
                require(result.returncode == 0, result.stderr)
                run = subprocess.run(command, capture_output=True, timeout=10)
                require(run.returncode == 2 and not run.stdout, (args, run))
        for decl, body in (("buf s[8];", "return wordspans(b,0,4,s,1);"),
                           ("words s:u64[2];", "return wordspans(b,0,4,s,1);"),
                           ("words s[2];", "borrow t=s {return wordspans(b,0,4,t,1);} return 0;")):
            bad = build("task {buf b[4];"+decl+"proc main(){"+body+"}}")
            require(bad.returncode != 0 and bad.stderr, (decl, body))
        print(arch, count, "word slices in each mode, 14 range checks and 3 static rejections")
