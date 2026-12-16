"""Check text and caret bytes for Rune paste, copy and cut transactions."""
from argparse import ArgumentParser
from itertools import product
from pathlib import Path
from random import Random
from struct import pack
from subprocess import PIPE, run
from tempfile import TemporaryDirectory

from rune.clipboard.test_clipboard import builds, paste
from rune.edit.test_edit import edits
from rune.harness import ROOT, TARGETS

DRIVER = """
task {
  buf edit_text[256];
  buf edit_clip[256];
  buf edit_clean[256];
  buf edit_result[512];
  words edit_ranges[128];
  words edit_work[192];
  words edit_stops[67];
  buf request[1592];
  buf reply[544];
  include "rune/edit/clipboard.kn"

  proc main() {
    while 1==1 {
      var got=0;
      while got<len(request) {
        let k=read(0,request,got,len(request)-got);
        if k==0 { return got; }
        got+=k;
      }
      copybytes(edit_text,0,request,56,256);
      copybytes(edit_clip,0,request,312,256);
      var i=0;
      while i<128 {
        edit_ranges[i]=bitcast_i64(load64(request,568+8*i));
        i+=1;
      }
      let status=edit_clipboard(bitcast_i64(load64(request,32)),
          bitcast_i64(load64(request,0)),bitcast_i64(load64(request,8)),
          bitcast_i64(load64(request,16)),bitcast_i64(load64(request,24)),
          bitcast_i64(load64(request,40)),bitcast_i64(load64(request,48)));
      store64(reply,0,bitcast_u64(status));
      i=0;
      while i<67 {
        store64(reply,8+8*i,bitcast_u64(edit_stops[i]));
        i+=1;
      }
      write(1,reply,0,len(reply));
      write(1,edit_result,0,len(edit_result));
      write(1,edit_clip,0,len(edit_clip));
    }
    return 0;
  }
}
"""

LOADER = """
import {readFileSync} from 'node:fs'
import {loadMetalStream} from './docs/web/metal.mjs'
const task = await loadMetalStream(readFileSync(process.argv[1]))
const {status, fault, output} = task.run(readFileSync(0), Number(process.argv[2]))
if (status || fault) throw new Error('clipboard stream failed')
process.stdout.write(output)
"""


def normalize(text, ranges):
    # Use character offsets and descending string splices. The Metal path
    # instead copies retained UTF-8 runs forward into separate storage.
    def floor(at):
        return len(text.encode()[:at].decode(errors="ignore"))

    ordered = sorted((*sorted((floor(a), floor(b))), i) for i, (a, b) in enumerate(ranges))
    merged = []
    for a, b, i in ordered:
        if merged:
            lo, hi, primary = merged[-1]
            if a < hi or (a == hi and (a == b or lo == hi)):
                merged[-1] = lo, max(b, hi), primary or i == 0
                continue
        merged.append((a, b, i == 0))
    return merged


def reference(text, clip, ranges, single, *, route=True):
    merged = normalize(text, ranges)
    if single:
        clip = clip.translate(dict.fromkeys(map(ord, "\r\n\u2028\u2029")))
    else:
        clip = clip.replace("\r\n", "\n")
    inserts = clip.split("\n")
    if not route or len(inserts) != len(merged):
        inserts = [clip] * len(merged)
    # Carry anchors as suffix lengths while replacing right to left.
    suffixes = []
    for (a, b, primary), s in reversed(list(zip(merged, inserts, strict=True))):
        suffixes.append(len(text[b:].encode()))
        if primary:
            main = suffixes[-1]
        text = text[:a] + s + text[b:]
    result = text.encode()
    stops = sorted({len(result) - length for length in suffixes})
    return result, stops.index(len(result) - main), stops


def clipboard_cases():
    # Compare the byte implementation with the existing strict scalar laws.
    fixtures = ("a\tb\r\nc\u2028d", "\r\n🙂\n", "a\r\r\n\r", "\u2029é\r\n", "\0\n\U0010ffff")
    cases = []
    for clean, route in zip(builds("clean", "s,p,c,n"), builds("route", "c,b,i,n,s"), strict=True):
        for clip, single in product(fixtures, (0, 1)):
            count = clip.count("\n") + 1
            parts = paste(clean, route, clip, single, 0, count)
            text = "|"*(count-1)
            ranges = [(i, i) for i in reversed(range(count))]
            expected = "|".join(parts).encode()
            row = text, clip, ranges, single
            assert reference(*row)[0] == expected, (clean.arch, row)
            if clean.arch == "x86_64":
                cases.append(row)
    return cases


def examples():
    yield from clipboard_cases()
    for old, first, other, insert, _, _, marked in edits():
        positions = [len(marked[:i].replace("@", "").replace("#", "").encode())
                     for i, ch in enumerate(marked) if ch in "@#"]
        primary = int("#" in marked and marked.index("#") < marked.index("@"))
        expected = marked.replace("@", "").replace("#", "").encode()
        assert reference(old, insert, [first, other], False) == (expected, primary, positions)
        yield old, insert, [first, other], 0

    # Rune multi_caret_tests.rs at 6310d14, including stale selection offsets.
    vectors = [
        ("foo bar foo baz foo", "one\ntwo\nthree", [(0, 3), (8, 11), (16, 19)],
         "one bar two baz three", 0, [3, 11, 21]),
        ("one bar two baz three", "!", [(3, 3), (11, 11), (21, 21)],
         "one! bar two! baz three!", 0, [4, 13, 24]),
        ("é", "z", [(0, 0), (7, 7)], "zéz", 0, [1, 4]),
        ("ab", "字\r\n", [(2, 1), (0, 1)], "字", 0, [3]),
        ("a🙂b", "x\ny", [(5, 5), (2, 3)], "ax🙂yb", 1, [2, 7]),
        ("abc", "1\n2", [(1, 2), (3, 2), (0, 1)], "1\n21\n21\n2", 1, [3, 6, 9]),
    ]
    for text, clip, ranges, result, primary, stops in vectors:
        assert reference(text, clip, ranges, False) == (result.encode(), primary, stops)
        yield text, clip, ranges, 0

    for a, b, c, d in product(range(5), repeat=4):
        for clip in ("", "x\ny", "🙂"):
            yield "αbc", clip, [(a, b), (c, d)], 0
    rng = Random(0xabc0)
    alphabet = "x字ש🙂\u0301\n\r\u2028\u2029\t\0"
    for _ in range(700):
        text = "".join(rng.choices(alphabet, k=rng.randrange(50)))
        size = len(text.encode())
        clip = "".join(rng.choices(alphabet, k=rng.randrange(20)))
        ranges = []
        for _ in range(rng.randint(1, 16)):
            a, b = rng.choices(range(size + 3), k=2)
            ranges.append((a, rng.choice([a, b])))
        yield text, clip, ranges, rng.randrange(2)
    yield "one! bar two! baz three!", "one\ntwo", [(0, 3), (9, 12)], 0
    # The joined copy and cut need 257 bytes including the separator.
    yield "x"*256, "", [(0, 128), (128, 256)], 0
    yield "x"*64, "y", [(i, i+1) for i in reversed(range(64))], 0
    yield "x"*256, "y"*256, [(0, 0)], 0
    yield "xy", "z"*256, [(0, 1), (1, 2)], 0
    yield "xy!", "z"*256, [(0, 1), (1, 2)], 0
    yield "é", "!", [(2**63-1, 1)], 0


def corpus():
    data, replies = bytearray(), bytearray()
    stops, result = [0]*67, bytearray(512)

    def append(text, clip, ranges, header, answer=None, op=0, readonly=0, secure=0, copied=None):
        row = [v for pair in ranges for v in pair]
        data.extend(pack("<7q256s256s128q", *header, op, readonly, secure,
                         text, clip, *row, *([0]*(128-len(row)))))
        status = -1
        clipboard = bytearray(clip.ljust(256, b"\0"))
        if copied is not None and len(copied) > len(clipboard):
            answer, copied = None, None
        if answer is not None and len(answer[0]) <= len(result):
            output, primary, points = answer
            status = len(output)
            result[:status] = output
            stops[:3+len(points)] = [status, len(points), primary, *points]
        if copied is not None:
            status = len(copied)
            clipboard[:status] = copied
        # Include the previous output on failure and all untouched tails.
        replies.extend(pack("<68q", status, *stops))
        replies.extend(result)
        replies.extend(clipboard)

    for text, clip, ranges, single in examples():
        header = len(text.encode()), len(clip.encode()), len(ranges), single
        append(text.encode(), clip.encode(), ranges, header, reference(text, clip, ranges, single))
        selected = "\n".join(text[a:b] for a, b, _ in normalize(text, ranges) if a < b).encode()
        append(text.encode(), clip.encode(), ranges, header, op=1, readonly=1, copied=selected)
        append(text.encode(), clip.encode(), ranges, header, reference(text, "", ranges, 0),
               op=2, copied=selected)
    for op in range(3):
        append(b"abc", b"old", [(0, 3)], (3, 3, 1, 0), op=op, secure=-1)
        append(b"abc", b"old", [(0, 3)], (3, 3, 1, 0), op=op, readonly=2)
        append(b"abc", b"old", [(0, 3), (0, -1)], (3, 3, 2, 0), op=op)
        append(b"\xff", b"old", [(0, 1)], (1, 3, 1, 0), op=op)
        append(b"abc", b"old", [(0, 3)], (3, 3, 1, 0), op=op, secure=1)
        append(b"abc", b"old", [(0, 3)], (3, 3, 1, 0), op=op, readonly=-1)
        if op != 1:
            append(b"abc", b"old", [(0, 3)], (3, 3, 1, 0), op=op, readonly=1)
    for op in (-1, 3):
        append(b"abc", b"old", [(0, 3)], (3, 3, 1, 0), op=op)
    for bad in (b"\xff", b"\xc0\xaf", b"\xed\xa0\x80", b"\xf4\x90\x80\x80", b"\xe2\x80"):
        append(bad, b"x", [], (len(bad), 1, 1, 0))
        append(b"x", bad, [], (1, len(bad), 1, 0))
    for i, limit in enumerate((256, 256, 64, 1)):
        for value in (-2**63, -1, limit+1, 2**63-1):
            header = [1, 1, 1, 0]
            header[i] = value
            append(b"x", b"y", [], header)
    append(b"x", b"y", [], (1, 1, 0, 0))
    append(b"x", b"y", [(0, 0), (-1, 0)], (1, 1, 2, 0))
    append(b"x", b"y", [(0, -2**63)], (1, 1, 1, 0))
    return data, replies


def manual(tmp, arch, prefix, flags):
    readme = Path(__file__).with_name("README.md").read_text()
    section = readme.split("## Copy, cut and paste at multiple selections", 1)[1]
    src = Path(tmp)/"example.kn"
    src.write_text(section.split("```metal\n", 1)[1].split("```", 1)[0])
    image = src.with_suffix("."+arch)
    run([ROOT/"kern-cross", "build", src, "--target", arch, "--io", *flags,
         "--include", ROOT, "-o", image], check=True, timeout=30)
    result = run([*prefix, image], stdout=PIPE, check=True, timeout=5)
    assert result.stdout == b"one bar two baz three"


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--wasm", action="store_true")
    args = parser.parse_args()
    data, expected = corpus()
    with TemporaryDirectory() as tmp:
        src = Path(tmp)/"clipboard.kn"
        src.write_text(DRIVER)
        targets = [(arch, prefix, flags) for arch, prefix in TARGETS for flags in ([], ["--opt"])]
        if args.wasm:
            targets.append(("wasm32", (), ["--stream"]))
        for arch, prefix, flags in targets:
            if arch != "wasm32":
                manual(tmp, arch, prefix, flags)
            image = src.with_suffix("."+arch)
            run([ROOT/"kern-cross", "build", src, "--target", arch, "--io", *flags,
                 "--include", ROOT, "-o", image], check=True, timeout=30)
            cmd = [*prefix, image]
            if arch == "wasm32":
                cmd = ["node", "--input-type=module", "-e", LOADER, image, str(len(expected))]
            out = run(cmd, cwd=ROOT, input=data, stdout=PIPE, timeout=30, check=True).stdout
            if out != expected:
                k = next((i for i, (a, b) in enumerate(zip(out, expected)) if a != b), len(out))
                raise AssertionError((arch, flags, "case", k//1312, "byte", k%1312))
            print(arch, *flags, len(expected)//1312, "clipboard checks")


if __name__ == "__main__":
    main()
