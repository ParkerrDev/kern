"""Compare text hits with UTF-8 slice boundaries and a disjoint interval map."""
from argparse import ArgumentParser
from pathlib import Path
from random import Random
from struct import pack
from subprocess import PIPE, run
from tempfile import TemporaryDirectory

from rune.harness import ROOT, TARGETS, programs

DRIVER = """
include "rune/text/hit_rules.kn"
task {
  buf ar[131080];
  buf hit_ranges[262144];
  buf query[12];
  include "rune/text/hit.kn"

  proc main() {
    var got=0;
    while got<len(ar) {
      let k=read(0,ar,got,len(ar)-got);
      if k==0 { return 1; }
      got=got+k;
    }
    got=0;
    while got<len(hit_ranges) {
      let k=read(0,hit_ranges,got,len(hit_ranges)-got);
      if k==0 { return 1; }
      got=got+k;
    }
    while 1==1 {
      got=0;
      while got<12 {
        let k=read(0,query,got,12-got);
        if k==0 { return got; }
        got=got+k;
      }
      let op=load32(query,0);
      let a=load32(query,4);
      let b=load32(query,8);
      var pos=0;
      if op==0 { pos=text_span(a,b); }
      if op==1 { pos=text_caret(8,load32(ar,0),a,b); }
      if op==2 { pos=text_edge(8,load32(ar,0),a); }
      if op>=3 {
        let x=bitcast_i64(load64(query,4));
        if op==3 { pos=text_caret(8,load32(ar,0),0,x); }
        if op==4 { pos=text_caret(8,load32(ar,0),x,0); }
        if op==5 { pos=text_edge(x,0,0); }
        if op==6 { pos=text_edge(8,x,0); }
      }
      store32(query,0,pos);
      write(1,query,0,4);
    }
    return 0;
  }
}
"""


def cases():
    rng = Random(115)
    text = ("z\u0301字👨‍👩‍👧‍👦🇵🇱س\r\n" * 3000).encode()[:131072].decode(errors="ignore")
    encoded = text.encode()
    data = bytearray(pack("<II", len(encoded), 0) + encoded.ljust(131072, b"\0"))
    answers = bytearray()

    def ask(op, a, b, expected):
        data.extend(pack("<III", op, a, b))
        answers.extend(pack("<I", expected))

    hits = {}
    p = 0
    for i in range(32768):
        a = p+rng.randrange(4)
        p = a+rng.randrange(1, 6)
        data.extend(pack("<II", a, p))
        for at in range(a, p):
            hits[at] = i+1
    for at in range(p+2):
        ask(0, 32768, at, hits.get(at, 0))
    for count in (0, 1, 2, 3, 7, 511, 32767, 32769, 0xffffffff):
        for at in range(0, p+1, 131):
            hit = hits.get(at, 0)
            ask(0, count, at, hit if hit <= count <= 32768 else 0)
    edges = [0]
    for c in text:
        edges.append(edges[-1]+len(c.encode()))
    offsets = {p: i for i, p in enumerate(edges)}
    for at in range(len(encoded)+2):
        steps = rng.randrange(10)
        i = offsets.get(at)
        ask(1, at, steps, 0 if i is None else 1+edges[min(i+steps, len(text))])
    for at in (0, edges[1], edges[-1], 0xffffffff):
        ask(1, at, 0xffffffff, len(encoded)+1 if at in offsets else 0)
    return data, answers


def boundary_cases():
    # Touching intervals, gaps and unsigned endpoints across the sign bit.
    spans = [(1, 2), (2, 4), (7, 10), (0x7fffffff, 0x80000001), (0xfffffffe, 0xffffffff)]
    ranges = b"".join(pack("<II", *span) for span in spans)
    data = bytearray(bytes(131080) + ranges.ljust(262144, b"\0"))
    answers = bytearray()
    for count in range(len(spans)+1):
        for span in spans:
            for at in (span[0]-1, span[0], span[1]-1, span[1]):
                data.extend(pack("<III", 0, count, at))
                index = next((i+1 for i, (a, b) in enumerate(spans[:count]) if a <= at < b), 0)
                answers.extend(pack("<I", index))
    return data, answers


def caret_cases():
    # One example for every legal leading byte, plus encoding boundaries.
    points = [*range(128), *range(128, 2048, 64), 0x7ff, 0x800,
              *range(0x1000, 0x10000, 0x1000), 0xd7ff, 0xe000, 0xffff,
              0x10000, *range(0x40000, 0x110000, 0x40000), 0x10ffff]
    text = "".join(map(chr, points))
    assert {c.encode()[0] for c in text} == {*range(128), *range(194, 245)}
    encoded = text.encode()
    data = bytearray(pack("<II", len(encoded), 0) + encoded.ljust(131072, b"\0") + bytes(262144))
    answers = bytearray()
    edges = [len(text[:i].encode()) for i in range(len(text)+1)]
    for at in range(len(encoded)+2):
        data.extend(pack("<III", 2, at, 0))
        answers.extend(pack("<I", at in edges))
        for n in (0, 1, 2, 0xffffffff):
            data.extend(pack("<III", 1, at, n))
            want = 1+edges[min(edges.index(at)+n, len(text))] if at in edges else 0
            answers.extend(pack("<I", want))

    # Signed arguments include empty slices just at and beyond the buffer end.
    for x in (-(1 << 63), -1, 0, 1, 131072, 131073, 131080, 131081, (1 << 63)-1):
        targets = (1+edges[min(x, len(text))] if x >= 0 else 0,
                   1+x if x in edges else 0, 0 <= x <= 131080, 0 <= x <= 131072)
        for op, expected in enumerate(targets, 3):
            data.extend(pack("<Iq", op, x))
            answers.extend(pack("<I", expected))
    return data, answers


def check_wasm(src, batches):
    # Wasm streams require standalone procedures instead of pure functions.
    stream = DRIVER.replace('include "rune/text/hit_rules.kn"', '')
    stream = stream.replace('  include "rune/text/hit.kn"',
                            '  include "rune/text/hit_stream.kn"\n  include "rune/text/hit.kn"')
    src = src.with_name("stream.kn")
    src.write_text(stream)
    binary = src.with_suffix(".wasm")
    run([ROOT/"kern-cross", "build", src, "--target", "wasm32", "--io", "--stream",
         "--include", ROOT, "-o", binary], check=True, timeout=30)
    loader = """
import {readFileSync} from 'node:fs'
import {loadMetalStream} from './docs/web/metal.mjs'
const task = await loadMetalStream(readFileSync(process.argv[1]))
const {status, fault, output} = task.run(readFileSync(0), Number(process.argv[2]))
if (status || fault) throw new Error('text lookup failed')
process.stdout.write(output)
"""
    for data, expected in batches:
        result = run(["node", "--input-type=module", "-e", loader, binary, str(len(expected))],
                     cwd=ROOT, input=data, stdout=PIPE, check=True, timeout=30)
        assert result.stdout == expected, ("wasm32", len(result.stdout))
    print("wasm32", sum(len(e)//4 for _, e in batches), "text hits")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--wasm", action="store_true", help="also replay the stream with Node")
    args = parser.parse_args()
    rules = Path(__file__).with_name("hit_rules.kn")
    entry = b"fn main(c, start, at) = if c < 0 { hit_upper(start, at) } else { hit_width(c) }\n"
    for executable in programs(rules, main=entry):
        executable.check("hit rules", [((65, 5, 4), 1), ((240, 5, 5), 4), ((-1, 5, 5), 1)])
    batches = (cases(), boundary_cases(), caret_cases())
    with TemporaryDirectory() as tmp:
        src = Path(tmp)/"hits.kn"
        src.write_text(DRIVER)
        if args.wasm:
            check_wasm(src, batches)
        for arch, prefix in TARGETS:
            for opt in ([], ["--opt"]):
                binary = src.with_suffix("."+arch)
                run([ROOT/"kern-cross", "build", src, "--target", arch, "--io", *opt,
                     "--include", ROOT, "-o", binary], check=True, timeout=30)
                for data, expected in batches:
                    out = run([*prefix, binary], input=data, capture_output=True, check=True, timeout=30).stdout
                    assert out == expected, (arch, opt, len(out))
                print(arch, "optimized" if opt else "direct", sum(len(e)//4 for _, e in batches), "text hits")


if __name__ == "__main__":
    main()
