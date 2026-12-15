"""Exercise native entropy decoding and hashing independently of the search utility."""
from pathlib import Path
import random
from struct import pack, pack_into
import subprocess
import tempfile

from unsigned import ROOT, build, require


def changed(raw, at, value):
    return raw[:at] + pack("<I", value) + raw[at+4:]


def sequences():
    history = bytes(range(256))
    literals = b"ABCDEF"+bytes(4)
    source = bytes(16)
    for distance in (1, 2, 3, 4, 7, 8, 9, 16, 17, 30):
        for length in (3, 4, 5, 7, 8, 9, 13, 16, 17, 27, 65, 96, 97, 220):
            n = (length+distance) % 7
            table = bytearray(12352)
            pack_into("<13I", table, 0, 30, 256, 30, 6, 32, 32, 1, 1, 4, 8, 0, 1024, 512)
            for index, value in ((0, n), (1024, length), (512, distance+3)):
                pack_into("<I", table, 64+8*index, value)
            result = bytearray(history[:30]+literals[:n])
            for _ in range(length):
                result.append(result[-distance])
            expected = result+history[len(result):]+pack("<5I", len(result), distance, 1, 4, n)
            yield (history, bytes(table), source, literals), expected

    # Read 1, 2, 1 bits in LL, ML, OF order. The second sequence has
    # an empty literal run and uses the second repeat distance.
    pack_into("<13I", table, 0, 30, 256, 30, 6, 32, 36, 2, 8, 4, 1, 0, 1024, 512)
    for index, value, width in ((0, 2, 1), (1024, 9, 2), (512, 1, 1)):
        pack_into("<IHBB", table, 64+8*index, value, index, width, 0)
    for index, value in ((1, 0), (1026, 5), (513, 1)):
        pack_into("<I", table, 64+8*index, value)
    source = bytes(4)+bytes([0b1101])+bytes(11)
    result = bytearray(history[:30]+b"AB")
    for distance in [8]*9+[4]*5:
        result.append(result[-distance])
    good = bytes(table)
    yield (history, good, source, literals), result+history[len(result):]+pack("<5I", 46, 4, 8, 1, 2)
    for offset, value in ((0, 257), (4, 45), (4, 257), (8, 7), (12, 7), (12, 1), (16, 33),
                          (16, 31), (20, 72), (24, 0), (24, 98048), (28, 0), (28, 33), (32, 0),
                          (40, 512), (44, 1023), (44, 1536), (48, 511), (48, 768),
                          (64, 2**32-1), (68, 0xffff), (68, 10<<16), (68, 17<<24),
                          (64+8*512, 0), (68+8*512, 32<<24), (64+8*1024, 2), (64+8*1024, 2**32-1)):
        yield (history, changed(good, offset, value), source, literals), None


def prefixes():
    rng = random.Random(271)
    sentinel = bytes(144)
    for streams in (1, 4):
        for n in range(6, 131):
            plan = bytearray(72)
            pack_into("<4I", plan, 0, 7, n, 2, streams)
            src = bytearray(64)
            stride = (n+streams-1)//streams
            letters = bytes(rng.randrange(4) for _ in range(n))
            for i in range(streams):
                chunk = letters[i*stride:(i+1)*stride]
                floor = 16 + i*2*stride
                pack_into("<II", plan, 16+8*i, floor, floor+len(chunk)*2)
                for j, c in enumerate(reversed(chunk)):
                    at = floor+2*j
                    src[at//8] |= c << (at%8)
            plan[64:] = bytes([0, 2, 1, 2, 2, 2, 3, 2])
            yield (sentinel, bytes(src), bytes(plan)), bytes(7)+letters+bytes(137-n)
    for i, value in ((0, 15), (4, 140), (8, 0), (8, 3), (8, 12), (12, 2), (16, 1),
                     (20, 481), (24, 100), (32, 147), (44, 254), (64, 0), (68, 0x03030302)):
        yield (sentinel, bytes(src), changed(bytes(plan), i, value)), None


def stripes():
    rng = random.Random(109)
    mask = 2**64-1
    for n in (0, 32, 64, 96, 128):
        for offset in range(9):
            state = [rng.getrandbits(64) for _ in range(4)]
            initial = pack("<4Q", *state)
            src = rng.randbytes(136)
            for i in range(n//8):
                word = int.from_bytes(src[offset+8*i:offset+8*i+8], "little")
                value = (state[i%4]+word*14029467366897019727) & mask
                state[i%4] = ((value<<31 | value>>33)*11400714785074694791) & mask
            yield (initial, src, pack("<QQ", offset, n)), pack("<4Q", *state)
    for offset, n in ((9, 128), (137, 0), (0, 31), (0, 33), (mask, 0), (0, mask)):
        yield (initial, src, pack("<QQ", offset, n)), None


def probe(work, arch, runner, buffers, call, report, cases):
    packets, expected = bytearray(), bytearray()
    for args, reply in cases:
        require([len(x) for x in args] == list(buffers.values()), call)
        packets.extend(b"".join(args))
        expected.append(int(reply is None))
        if reply is not None:
            expected.extend(reply)
    size = sum(buffers.values())
    declarations, load = "", ""
    start = 0
    for name, width in buffers.items():
        declarations += f"buf {name}[{width}];\n"
        load += f"copybytes({name},0,data,{start},{width});\n"
        start += width
    code = f"""task {{
      buf data[{size}];
      {declarations}
      proc main() {{
        while true {{
          var pos=0;
          while pos<len(data) {{
            let got=read(0,data,pos,len(data)-pos);
            if got==0 {{ if pos!=0 {{return 3;}} return 0; }}
            pos=pos+got;
          }}
          {load}
          let status={call};
          byte(1,status);
          if status==0 {{ {report} }}
        }}
        return 0;
      }}
    }}"""
    source = work/"decoder.kn"
    source.write_text(code)
    for opts in ([], ["--opt"]):
        exe = work/"decoder"
        subprocess.run([ROOT/"kern-cross", "build", source, "--target", arch, "--io", "--no-solver",
                        *opts, "-o", exe], check=True, timeout=10)
        run = subprocess.run([*runner, exe], input=packets, capture_output=True, timeout=15)
        if run.returncode or run.stderr or run.stdout != expected:
            first = next((i for i, (x,y) in enumerate(zip(run.stdout, expected)) if x != y), None)
            raise AssertionError((arch, call, opts, run.returncode, run.stderr[:80], first, len(run.stdout), len(expected)))


def check(work, arch, runner):
    groups = [
        (dict(h=256, p=12352, s=16, lit=10), "zstdseq(h,p,s,lit)",
         "write(1,h,0,256);write(1,p,0,4);write(1,p,28,12);write(1,p,52,4);", list(sequences())),
        (dict(h=144, s=64, p=72), "huffread(h,s,p)", "write(1,h,0,144);", list(prefixes())),
        (dict(h=32, s=136, p=16), "xxhstripes(h,s,bitcast_i64(load64(p,0)),bitcast_i64(load64(p,8)))",
         "write(1,h,0,32);", list(stripes())),
    ]
    for group in groups:
        probe(work, arch, runner, *group)
    for stmt, error in (
        ("return zstdseq(x,x,y,y);", "E74"), ("return zstdseq(x,y,y,y);", "E74"),
        ("return zstdseq(x,y,z,x);", "E74"), ("return huffread(x,y,x);", "E74"),
        ("borrow var w=x {return xxhstripes(w,w,0,32);}", "E74"),
        ("borrow var w=x {return huffread(w,w,y);}", "E74"),
        ("borrow w=x {return xxhstripes(w,y,0,32);}", "E97"),
    ):
        build(work, arch, "task {buf x[32];buf y[32];buf z[32];proc main(){"+stmt+"}}",error)
    for call in ("huffread(x,y,z)", "zstdseq(x,y,z,z)", "xxhstripes(x,y,0,z[0])"):
        exe = build(work, arch, "task {buf x[1];buf y[1];buf z[1];proc main(){return "+call+";}}")
        run = subprocess.run([*runner,exe],capture_output=True,timeout=10)
        require((run.returncode,run.stdout,run.stderr)==(1,b"",b""), (arch, call, run))
    print(arch, sum(len(g[-1]) for g in groups), "cases on each backend, 7 static rejections and 3 short buffers")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        check(Path(tmp), "x86_64", [])
        check(Path(tmp), "aarch64", ["qemu-aarch64-static"])
