"""Compare native and Wasm wordspans implementations with Python byte ranges."""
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


def extended():
    rng = random.Random(2168)
    for size in (31,32,33,47,48,49,63,64,65,95,96,97,127,128,129,191,192,193,223,224,225,240):
        for start in (0, 1, 7, 11, 15):
            if size+start > 248:
                continue
            for q in range(24):
                if q < 4:
                    value = (b" "*size, b"x"*size, (b"a "*size)[:size], (b"\tb"*size)[:size])[q]
                else:
                    value = bytes(rng.choices((0,9,10,32,32,255), k=size))
                for cap in (0,1,2,7,8,15,16,17,31,32,33,64,124):
                    yield start, value, cap


def inputs(path, cases=records, width=64):
    expected = bytearray()
    with path.open("wb") as file:
        for i, (start, value, cap) in enumerate(cases(), 1):
            file.write(bytes([start, len(value), cap]) + (b"!"*start+value).ljust(width, b"!"))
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
            replay_model(work, "WordFields", {"propext, Quot.sound": "lane split parity pair pairCarry wasmCarry",
                         "propext, Classical.choice, Quot.sound": "ordered bounded overlap range32 wasmMask wasmOutput wasmOffset"})
            stream = ("task {buf input[16];words s[2];proc chunk(n){return wordspans(input,0,n,s,1);}"
                      "proc main(){return 0;}}")
            for mode in ([], ["--simd"]):
                result = build(stream, "--stream", "--chunks", *mode, target="wasm32")
                require(result.returncode == 0, result.stderr)
        count, expected = inputs(work/"records")
        large, wanted = inputs(work/"extended", extended, 248)
        require((count, large) == (139653, 33696), "word span coverage changed")
        for flags in ([], ["--opt"]):
            result = build(PROBE, *flags)
            require(result.returncode == 0, result.stderr)
            with (work/"records").open("rb") as stream:
                run = subprocess.run(command, stdin=stream, capture_output=True, timeout=45)
            require(run.returncode == 0 and not run.stderr and run.stdout == expected, (arch, flags, run.stderr))
            # A 248-byte slice plus three header bytes keeps all offsets
            # encodable in the one-byte output probe. Leave one sentinel slot.
            result = build(PROBE.replace("67", "251").replace("65", "249"), *flags)
            require(result.returncode == 0, result.stderr)
            with (work/"extended").open("rb") as stream:
                run = subprocess.run(command, stdin=stream, capture_output=True, timeout=45)
            require(run.returncode == 0 and not run.stderr and run.stdout == wanted, (arch, flags, run.stderr))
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
        print(arch, count+large, "word slices in each mode, 14 range checks and 3 static rejections")


def wasm():
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as tmp:
        work = Path(tmp)
        src = work/"probe.kn"
        for cases, width, count in ((records, 64, 139653), (extended, 248, 33696)):
            raw = work/"records"
            n, expected = inputs(raw, cases, width)
            require(n == count, n)
            src.write_text(PROBE.replace("67", str(width+3)).replace("65", str(width+1)))
            modules = []
            for simd in (False, True):
                path = work/("simd.wasm" if simd else "scalar.wasm")
                cmd = [ROOT/"kern", "build", src, "--target", "wasm32", "--io", "--stream",
                       "--no-solver", "-o", path]
                subprocess.run(cmd + (["--simd"] if simd else []), check=True, timeout=15)
                modules.append(path)
            with raw.open("rb") as stream:
                run = subprocess.run(["node", ROOT/"tests/stream_fields.mjs", *modules, str(len(expected))],
                                     stdin=stream, capture_output=True, timeout=60)
            require(run.returncode == 0 and run.stdout == expected and not run.stderr,
                    (width, run.returncode, run.stderr[:500]))
            print(count, "word slices, scalar and SIMD Wasm")
    subprocess.run(["node", ROOT/"tests/wasm_word_spans.mjs"], check=True, timeout=60)


if __name__ == "__main__":
    wasm()
