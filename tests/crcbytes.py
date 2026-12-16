"""Differential and boundary checks for native incremental IEEE CRC-32."""
from pathlib import Path
import random
import struct
import subprocess
import tempfile
import zlib

from call_registers import replay_model
from unsigned import ROOT, build, fail, require


PROGRAM = """task {
  buf input[536];
  buf answer[16];
  proc main() {
    while true {
      var pos=0;
      while pos<len(input) {
        let n=read(0,input,pos,len(input)-pos);
        if n==0 { if pos!=0 {return 3;} return 0; }
        pos+=n;
      }
      let start=bitcast_i64(load64(input,0));
      let n=bitcast_i64(load64(input,8));
      let prior=bitcast_i64(load64(input,16));
      borrow view=input {
        let crc=crcbytes(view,start,n,prior);
        let split=n/3;
        let combined=crcbytes(view,start+split,n-split,crcbytes(view,start,split,prior));
        store64(answer,0,u64(crc));
        store64(answer,8,u64(combined));
      }
      write(1,answer,0,16);
      write(1,input,0,len(input));
    }
    return 0;
  }
}"""


def packet(start, n, seed, raw=bytes(512)):
    return struct.pack("<qqq", start, n, seed)+raw


def samples():
    rng = random.Random(8787)
    yield packet(24, 9, 0, b"123456789"+bytes(503))
    for n in range(513):
        start = rng.randrange(513-n)
        for offset in {start, 512-n}:
            yield packet(24+offset, n, rng.getrandbits(32), rng.randbytes(512))
    # Isolate every input bit through the four lanes and two batch folds.
    for bit in range(192*8):
        yield packet(25, 192, 0xffffffff, (1 << (bit+8)).to_bytes(512, "little"))
    for bit in range(32):
        yield packet(24, 512, 0xffffffff ^ (1 << bit))


def rejection_cases():
    for bad in (-1, -(1 << 63), (1 << 63)-1):
        yield packet(bad, 0, 0)
        yield packet(24, bad, 0)
        yield packet(24, 128, bad)
    yield packet(537, 0, 0)
    yield packet(536, 1, 0)
    yield packet(25, 512, 0)
    yield packet(24, 0, 1 << 32)


def check_crc(work):
    replay_model(work, "CrcBytes", {
        "propext": "compose multipliers",
        "propext, Quot.sound": "linear distribute cancel_shift multiply fold batch",
    })
    inputs, expected = bytearray(), bytearray()
    for raw in samples():
        start, n, prior = struct.unpack_from("<qqq", raw)
        crc = zlib.crc32(raw[start:start+n], prior)
        inputs.extend(raw)
        expected.extend(struct.pack("<QQ", crc, crc)+raw)
    for arch in ("x86_64", "aarch64"):
        runners = [[], ["qemu-x86_64-static", "-cpu", "qemu64,-pclmulqdq"],
                   ["qemu-x86_64-static", "-cpu", "max"]] if arch == "x86_64" else [["qemu-aarch64-static"]]
        for flags in ([], ["--opt"]):
            src, exe = work/"crc.kn", work/"crc"
            src.write_text(PROGRAM)
            subprocess.run([ROOT/"kern-cross", "build", src, "--target", arch, "--io", "--no-solver",
                            *flags, "-o", exe], check=True, timeout=10)
            for runner in runners:
                result = subprocess.run([*runner, exe], input=inputs, capture_output=True, timeout=20)
                require((result.returncode, result.stderr) == (0, b""), (arch, flags, runner, result.stderr))
                require(result.stdout == expected, (arch, flags, runner, "CRC, split or input mismatch"))
                for raw in rejection_cases():
                    fail([*runner, exe], raw)
        build(work, arch, "task {buf x[1];proc main(){return crcbytes(x,0,1,0u);}}", "E10")
        print(arch, len(inputs)//536, "whole and split CRCs,", len(list(rejection_cases())),
              "range rejections per build and CPU mode")
    src.write_text("task {buf input[16];proc chunk(n){return crcbytes(input,0,n,0);}proc main(){return 0;}}")
    bad = subprocess.run([ROOT/"kern-cross", "build", src, "--target", "wasm32", "--io", "--stream",
                          "--chunks", "-o", work/"crc.wasm"], capture_output=True, timeout=10)
    require(bad.returncode and b"E09 crcbytes requires a native target" in bad.stderr, bad.stderr)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        check_crc(Path(directory))
