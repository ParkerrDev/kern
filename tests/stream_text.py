"""Compare native and Wasm text chunks with Python, including late failures."""
import random
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path[0] = str(ROOT)
from native.stream import build

# Records start on 64-byte boundaries. The slice starts one byte later,
# so both word loads and scans must handle unaligned addresses.
PROBE = """task {
  buf input[65536];
  proc checked(p,n) {
    try let x=sum64(input,p,n) else {byte(1,69);number(1,errno());return 0;}
    number(1,x);
    return 0;
  }
  proc chunk(n) {
    if n%64!=0 {return 2;}
    var p=0;
    while p<n {
      let k=input[p];
      if k>63 {return 2;}
      let start=p+1;
      number(1,utf8(input,start,k)-start);
      let size=k-k%8;
      byte(1,32);
      let status=checked(start,size);
      if status!=0 {return status;}
      byte(1,32);
      number(1,wrap_sum64(input,start,size));
      byte(1,10);
      p=p+64;
    }
    return 0;
  }
  proc main(){return 0;}
}"""


def fixtures():
    for i in range(65536):
        yield i.to_bytes(2, "big")
    for lead in (0xe0, 0xed, 0xef, 0xf0, 0xf4, 0xf5):
        for second in range(256):
            yield bytes([lead, second]) + b"\x80" * (1 if lead < 0xf0 else 2)
    lo, hi = -(1 << 63), (1 << 63)-1
    for words in ((hi,), (lo,), (-1,), (hi, 1, -1), (lo, -1, 1), (hi, lo), (0, 0)):
        yield struct.pack("<" + "q"*len(words), *words)
    rng = random.Random(365)
    for size in range(64):
        yield b"x"*size
        if size:
            yield b"x"*(size-1) + b"\xc2"
        for _ in range(32):
            yield rng.randbytes(size)


def reference(data):
    try:
        data.decode("utf8")
        end = len(data)
    except UnicodeDecodeError as error:
        end = error.start
    overflow = False
    total = 0
    for word, in struct.iter_unpack("<q", data[:len(data)//8*8]):
        total += word
        overflow |= not -(1 << 63) <= total < (1 << 63)
    signed = "E75" if overflow else total
    return f"{end} {signed} {total % (1 << 64)}\n".encode()


def compare(work, source, size, cases, limit=1 << 20):
    commands = {}
    for cpu in build.CPUS:
        exe = work / cpu
        build.build(source, exe, cpu+"-linux", input_limit=size, output_limit=limit, chunks=True)
        commands[cpu] = [exe] if cpu == "x86_64" else ["qemu-aarch64-static", exe]
    for mode in ("scalar", "simd"):
        module = work / (mode+".wasm")
        flags = ["--simd"] if mode == "simd" else []
        subprocess.run([build.COMPILER, "build", source, "--io", "--stream", "--chunks",
                        "--target", "wasm32", *flags, "-o", module], check=True)
        subprocess.run(["wasm-validate", module], check=True)
        commands[mode] = ["node", ROOT / "tests/stream_blocks.mjs", module, str(limit), str(size)]
    for i, (data, status, expected) in enumerate(cases):
        # Use a regular file so the Wasm reader also gets complete records.
        with tempfile.TemporaryFile() as stream:
            stream.write(data)
            for name, cmd in commands.items():
                stream.seek(0)
                r = subprocess.run(cmd, stdin=stream, capture_output=True, timeout=30)
                if (r.returncode, r.stdout, r.stderr) != (status, expected, b""):
                    raise AssertionError((name, source.name, size, i, status, r.returncode,
                                          expected[:80], r.stdout[:80], r.stderr[:300]))


def widths(work):
    # Two full blocks plus one word. Cross decimal and binary width
    # boundaries in both directions and exercise all legal byte values.
    source = work / "width.kn"
    source.write_text("""task {
      buf input[65536];
      proc chunk(n) {
        if n%8!=0 {return 2;}
        var i=0;
        while i<n {
          let v=load64(input,i);
          if v!=wrap_sum64(input,i,8) {return 2;}
          byte(1,input[i]);
          number(1,v);
          byte(1,32);
          number(1,bitcast_i64(v));
          byte(1,10);
          i+=8;
        }
        return 0;
      }
      proc main() {return 0;}
    }""")
    edges = {(sign * base**i + delta) % (1 << 64)
             for base, count in ((10, 20), (2, 65)) for i in range(count)
             for sign in (-1, 1) for delta in (-1, 0, 1)}
    values = sorted(edges | set(range(256)))
    rng = random.Random(9847291)
    values.extend(rng.getrandbits(64) for _ in range(16385-len(values)))
    data = b"".join(v.to_bytes(8, "little") for v in values)
    expected = bytearray()
    for v in values:
        signed = v if v < 1 << 63 else v - (1 << 64)
        expected.append(v % 256)
        expected.extend(f"{v} {signed}\n".encode())
    compare(work, source, 65536, [(data, 0, expected)], limit=len(expected))
    compare(work, source, 65536, [(data, 2, b"")], limit=len(expected)-1)
    print(len(values), "word pairs per target at exact capacity and one byte short")


def main(work):
    probe = work / "probe.kn"
    probe.write_text(PROBE)
    data, expected = bytearray(), bytearray()
    for row in fixtures():
        data.extend(bytes([len(row)]) + row.ljust(63, b"\xff"))
        expected.extend(reference(row))
    compare(work, probe, 65536, [(data, 0, expected), (data+b"!", 2, b"")])
    print(len(data)//64, "records per target")
    widths(work)
    normalize = ROOT / "examples/normalize.kn"
    utf8 = ROOT / "examples/utf8.kn"
    for size in (1, 2, 3, 16, 65536):
        raw = b"a"*(size-1) + b"\r\n\r\r\n" + bytes(range(256)) + b"\r"
        compare(work, normalize, size, [(raw, 0, raw.replace(b"\r\n", b"\n")), (b"", 0, b"")])
        valid = b"x"*(size-1) + "𐀀€ß".encode()
        compare(work, utf8, size, [(valid, 0, b""), (valid[:-1], 1, b""),
                                  (valid+b"\xed\xa0\x80more", 1, b"")])
    compare(work, normalize, 2, [(b"ab\r", 0, b"ab\r"), (b"abc\r", 2, b"")], limit=3)
    print("Text chunks passed on Linux x86-64, emulated AArch64 and scalar and SIMD Wasm")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        main(Path(tmp))
