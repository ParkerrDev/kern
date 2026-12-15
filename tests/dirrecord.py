"""Check one directory record against a byte-level reference on both native ISAs."""
from pathlib import Path
import random
from struct import pack
import subprocess
import tempfile

from unsigned import ROOT, build


def reference(packet, pos, limit):
    if not 0 <= pos <= limit <= len(packet) or limit-pos < 20:
        return 0
    size = int.from_bytes(packet[pos+16:pos+18], "little")
    if not 20 <= size <= limit-pos:
        return 1
    name, nul, _ = packet[pos+19:pos+size].partition(b"\0")
    if b"/" in name:
        return 2
    if not nul or not name:
        return 3
    return size + (0 if name in (b".", b"..") else 65536*len(name))


def record(name, width=None):
    return bytes(16) + pack("<H", 19+len(name) if width is None else width) + b"\xff" + name


def cases():
    packet = record(b"one\0/") + record(b"two\0")
    for start in (0, 24):
        for end in (*range(52), 96, 97, -1, 2**63-1):
            yield packet, start, end
    for start in (-2**63, -1, 95, 96, 2**63-1):
        yield packet, start, 96
    for width in (0, 1, 18, 19, 20, 21, 22, 96, 97, 65535):
        yield record(b"a\0", width), 0, 96
    for name in (b".", b"..", b"...", b"", b".a", b"a.", b"\xff", b"a/b", b"/", b"a\0/"):
        for tail in (b"", b"\0", b"\0////"):
            raw = record(name+tail)
            yield raw, 0, len(raw)
    rng = random.Random(636)
    for i in range(1800):
        pos = rng.randrange(20)
        name = rng.randbytes(rng.randrange(54))
        raw = bytes(pos)+record(name + (b"\0" if i % 2 else b"") + rng.randbytes(i % 4))
        yield raw, pos, len(raw)


def compare(work, arch, runner, capacity, inputs):
    request = bytearray()
    expected = bytearray()
    for data, pos, limit in inputs:
        packet = data.ljust(capacity, b"\xa5")
        assert len(packet) == capacity
        request += pack("<qq", pos, limit)+packet
        expected += pack("<Q", reference(packet, pos, limit))
    source = work/"entry.kn"
    source.write_text(f"""task {{
      buf block[{capacity+16}];
      buf data[{capacity}];
      buf result[8];
      proc main() {{
        while true {{
          var n=0;
          while n<len(block) {{
            let got=read(0,block,n,len(block)-n);
            if got==0 {{ if n==0 {{ return 0; }} return 1; }}
            n=n+got;
          }}
          copybytes(data,0,block,16,len(data));
          let at=bitcast_i64(load64(block,0));
          let limit=bitcast_i64(load64(block,8));
          borrow packet=data {{
            store64(result,0,u64(dirrecord(packet,at,limit)));
          }}
          write(1,result,0,8);
        }}
        return 0;
      }}
    }}""")
    for flags in ([], ["--opt"]):
        exe = work/"entry"
        subprocess.run([ROOT/"kern-cross", "build", source, "--target", arch, "--io", "--no-solver",
                        *flags, "-o", exe], check=True, timeout=15)
        run = subprocess.run([*runner, exe], input=request, capture_output=True, timeout=15)
        if run.stdout != expected or run.returncode or run.stderr:
            bad = next((i//8 for i,(x,y) in enumerate(zip(run.stdout,expected)) if x!=y), None)
            raise AssertionError((arch, flags, run.returncode, run.stderr[:80], capacity, bad))
    return len(expected)//8


def check(work, arch, runner):
    total = compare(work, arch, runner, 96, cases())
    long = record(b"x"*65515 + b"\0")
    total += compare(work, arch, runner, 65536, [
        (b"x"+long, 1, 65536), (long, 0, 65534), (long[:-1]+b"x", 0, 65535),
        (long[:-2]+b"/\0", 0, 65535), (long[:20]+b"\0"+long[21:], 0, 65535)])
    build(work, arch, "task {buf x[32];proc main(){borrow var w=x {return dirrecord(x,0,32);}}}", "E96")
    print(arch, total, "directory records in each mode, conflicting borrow rejected")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        check(Path(tmp), "x86_64", [])
        check(Path(tmp), "aarch64", ["qemu-aarch64-static"])
