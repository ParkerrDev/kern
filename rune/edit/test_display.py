"""Check Rune's displayed bytes, offsets and decoration fragments during composition."""
from argparse import ArgumentParser
from hashlib import sha256
from itertools import product
from pathlib import Path
from random import Random
from struct import pack, unpack_from
from subprocess import PIPE, run
from tempfile import TemporaryDirectory

from rune.edit import test_compose as compose
from rune.edit.test_multi import LOADER
from rune.harness import ROOT, TARGETS

REQUEST = 872
HEADER = 16*8
PIN = "ba3ccde05f59dec1d613f60b63132842cf326649392a2b8306429118b2a8e35d"


def driver(capacity, size):
    src = compose.driver(capacity).replace("request[872]", "request[896]")
    src = src.replace('  include "rune/edit/history.kn"', f'''
  buf ime_view[{size}];
  include "rune/edit/view_storage.kn"
  include "rune/edit/history.kn"''')
    return src.replace('  proc main()', '''  include "rune/edit/display.kn"
  proc main()''').replace("      store64(reply,0,bitcast_u64(status));", """
      let p=bitcast_i64(load64(request,872));
      let start=bitcast_i64(load64(request,880));
      let stop=bitcast_i64(load64(request,888));
      let shown=ime_display(history_size,secure);
      let parts=view_range(start,stop);
      store64(reply,0,bitcast_u64(shown));
      store64(reply,8,bitcast_u64(view_left));
      store64(reply,16,bitcast_u64(view_stop));
      store64(reply,24,bitcast_u64(view_cursor));
      store64(reply,32,bitcast_u64(view_focus));
      i=0;
      while i<6 {
        store64(reply,40+8*i,bitcast_u64(view_offset(p,i)));
        i+=1;
      }
      store64(reply,88,bitcast_u64(parts));
      i=0;
      while i<4 {
        store64(reply,96+8*i,bitcast_u64(view_pieces[i]));
        i+=1;
      }
      if view_offset(p,6)!=-1 || view_offset(p,-1)!=-1 { return 8; }
      write(1,reply,0,128);
      write(1,ime_view,0,len(ime_view));
      store64(reply,0,bitcast_u64(status));""")


def model(case, mark, query, capacity):
    inputs, state, text, pairs, _ = case
    (size, a, b, _), data = mark
    p, start, end = query
    left, right = sorted(pairs[0]) if size else (0, 0)
    shown = text[:left] + data[:size] + text[right:]
    if inputs[6] or not state[2] or len(shown) > capacity:
        return (-1,)*16, b""
    marked = (left, left+size) if size else (-1, -1)
    cursor = (left+a, left+b) if a >= 0 else (-1, -1)

    def edges(original, inserted, p):
        if p < 0:
            return -1, -1
        if p < left or (original and p == left):
            return p, p
        if p > left+original or (original and p == left+original):
            q = p-original+inserted
            return q, q
        return left, left+inserted

    forward = edges(right-left, size, min(p, len(text)))
    reverse = edges(size, right-left, min(p, len(shown)))
    near = reverse[int(2*(p-left) >= size)]
    pieces = []
    if min(start, end) >= 0:
        x, y = compose.floor(text, start), compose.floor(text, end)
        # Retain the visible scalar intervals, breaking at the preedit
        # even for an insertion that removes no model bytes.
        positions = [0]
        for c in text.decode():
            positions.append(positions[-1]+len(c.encode()))
        for i, j in zip(positions, positions[1:]):
            if i < x or j > y or (i < right and j > left):
                continue
            shift = 0 if i < left else size-(right-left)
            if pieces and pieces[-1] == i+shift:
                pieces[-1] = j+shift
            else:
                pieces.extend((i+shift, j+shift))
    count = len(pieces)//2 if min(start, end) >= 0 else -1
    assert count <= 2
    return (len(shown), *marked, *cursor, *forward, *reverse, near, reverse[0],
            count, *pieces, *([-1]*(4-len(pieces)))), shown


def exhaustive():
    e = compose.Composition(8192)
    text = "a日🦀b"
    offsets = (0, 1, 4, 8, 9)
    samples = []
    for a, b in product(offsets, repeat=2):
        e.event(9, document=text, selection=[(a, b)], limit=24)
        samples.append((a, 0, 9))
        for raw, cursor in (("に\u0301", (4, 1)), ("🙂", (-1, -1)), ("\0x", (1, 1))):
            e.event(0, raw, cursor, limit=24)
            samples.append((b, 0, 9))
            for i, j in product(range(11), repeat=2):
                e.event(3, limit=24)
                samples.append(((i*11+j) % 18, i, j))
    return e, samples


def queries(e):
    rng = Random(8713)
    for _, _, text, _, _ in e.cases:
        values = [0, len(text), len(text)+1, 512, rng.randrange(len(text)+1)]
        yield rng.choice(values), rng.choice(values), rng.choice(values)


def upstream(e, samples, oracle, digest):
    def words(*values):
        return pack("<"+"I"*len(values), *values)

    payload = bytearray(words(len(e.cases)))
    expected = bytearray()
    for i, (case, mark, query) in enumerate(zip(e.cases, e.marks, samples, strict=True)):
        (op, n, m, count, single, _, _, _), _, text, pairs, clip = case
        a, b, limit, unit, _ = unpack_from("<5q", e.requests, i*REQUEST+832)
        payload += words(op, limit, unit, single)
        if op == 9:
            payload += words(n) + text + words(*pairs[0], count-1)
            for pair in pairs[1:]:
                payload += words(*pair)
        if op in (0, 1):
            payload += words(m) + clip[:m]
        if op in (0, 2):
            payload += words(257, 257) if a == -1 else words(a, b)
        payload += words(*query)
        fields, shown = model(case, mark, query, 504)
        # Rune's public map has five queries. Backward stepping is private.
        public = fields[:10] + fields[11:12+2*fields[11]]
        expected += words(*(x if x >= 0 else 65535 for x in public)) + shown
    if oracle:
        result = run([oracle, "display"], input=payload, stdout=PIPE, check=True, timeout=30).stdout
        if result != expected:
            mismatch = next((i for i, pair in enumerate(zip(result, expected)) if pair[0] != pair[1]),
                            min(len(result), len(expected)))
            raise AssertionError((mismatch, result[mismatch:mismatch+32], expected[mismatch:mismatch+32]))
    digest.update(expected)


def boundaries():
    e = compose.Composition(160)
    e.event(9, document="a"*256, selection=[(256, 256)])
    e.event(0, "🦀"*62, (248, 0))
    e.event(0, "x", (0, 1))
    e.event(6)
    e.event(9, document="a日b", selection=[(4, 1)])
    for width in (4, 5, 6, 7, 8, 9, 0):
        e.event(0, "y"*width, (0, width))
    e.event(0, "かな", (5, 2))
    e.event(5)
    e.event(7)
    e.event(8)
    e.event(0, "xx")
    e.event(6, secure=1)
    e.event(9, document="日", selection=[(0, 0)])
    for _ in range(5):
        e.event(0, "A\0", (0, 1))
    e.event(10)
    samples = [(compose.MAX, 0, compose.MAX)]*len(e.cases)
    samples[-6:-1] = [(-1, -1, 4), (0, 0, -1), (1, 0, 0), (3, 3, 1), (5, 0, 4)]
    return e, samples


def replay(image, arch, prefix, flags, size, e, samples):
    data = bytearray()
    for i, query in enumerate(samples):
        data += e.requests[i*REQUEST:(i+1)*REQUEST] + pack("<3q", *query)
    width = HEADER+size+compose.REPLY
    command = [*prefix, image]
    if arch == "wasm32":
        command = ["node", "--input-type=module", "-e", LOADER, image, str(width*len(e.cases))]
    result = run(command, cwd=ROOT, input=data, stdout=PIPE, timeout=60, check=True).stdout
    assert len(result) == width*len(e.cases)
    history = bytearray()
    for i, (case, mark, query) in enumerate(zip(e.cases, e.marks, samples, strict=True)):
        fields, text = model(case, mark, query, size)
        base = i*width
        actual = unpack_from("<16q", result, base)
        assert actual == fields, (arch, flags, i, case[0], query, fields, actual)
        assert result[base+HEADER:base+HEADER+size] == text.ljust(size, b"\0"), (i, "display or tail")
        history += result[base+HEADER+size:base+width]
    e.replay(history, arch, flags)


def examples(tmp, targets):
    guide = Path(__file__).with_name("README.md").read_text()
    composition = guide.split("## Input method composition", 1)[1].split("```metal\n", 1)[1]
    header = composition.split('  include "rune/edit/history.kn"', 1)[0]
    display = guide.split("## Display pending input", 1)[1].split("```metal\n")
    setup = header + display[1].split("```", 1)[0]
    main = display[2].split("```", 1)[0]
    src = tmp/"example.kn"
    src.write_text(setup + main + "}\n")
    for arch, prefix, flags in targets:
        compose.check_example(src, arch, prefix, flags, "a日本baxb".encode())
    # Keep the snapshot alive across a document change. Even the
    # decoration floors must use the visible bytes of the old frame.
    checks = """
    edit_text[0]=194;
    edit_text[1]=162;
    if view_range(0,1)!=1 || view_pieces[1]!=1 { return 9; }
    if view_range(2,3)!=1 || view_pieces[0]!=7 { return 10; }
    if ime_display(n,0)!=-1 || history_count!=0 || ime_size!=0 { return 11; }
    if view_range(0,n)!=-1 || view_offset(0,0)!=-1 { return 12; }
    edit_ranges[0]=2;
    edit_ranges[1]=2;
    if history_ime(9,n,0,1,-1,-1,0,0,0,3,0,17)!=3 { return 13; }
    if history_ime(0,n,m,1,5,1,0,0,0,3,0,17)!=3 { return 14; }
    if ime_display(n,0)!=9 { return 15; }
    edit_ranges[0]=1;
    if ime_display(n,0)!=-1 || ime_size!=m { return 16; }
    edit_ranges[0]=2;
    if ime_display(n,0)!=9 { return 17; }
    if ime_display(n,1)!=-1 || ime_size!=0 || history_count!=0 { return 18; }
    if view_ready!=0 || view_size!=0 || view_cursor!=-1 || view_focus!=-1 { return 19; }
    var i=0;
    while i<len(ime_view) {
      if ime_view[i]!=0 { return 20; }
      i+=1;
    }
    return 0;
  }
}
"""
    src.write_text(setup + main.split("    write(1,", 1)[0] + checks)
    for arch, prefix, flags in targets:
        compose.check_example(src, arch, prefix, flags, b"")


def negative_controls(tmp):
    # Use the same parser and replay checks as the full stream. Require
    # the particular wrong field or tail, not just a nonzero exit code.
    e = compose.Composition(160)
    e.event(9, document="axb", selection=[(2, 1)])
    e.event(0, "日本", (5, 1))
    e.event(6)
    e.event(2, cursor=(3, 3))
    e.event(0, "x")
    samples = [(4, 0, 3)]*4 + [(512, 0, 3)]
    source = Path(__file__).with_name("display.kn").read_text()
    src = tmp/"control.kn"
    image = tmp/"control"
    for old, new, frame, index in (
        ("p-view_left>=edge-p", "p-view_left>edge-p", 1, 9),
        ("view_pieces[1]=b", "view_pieces[1]=end", 1, 13),
        ("ime_view[i]=0", "ime_view[i]=1", 2, None),
        ("if mode==1 || mode==3", "if mode==0 || mode==1 || mode==3", 4, 5),
    ):
        assert source.count(old) == 1
        src.write_text(driver(160, 8).replace('  include "rune/edit/display.kn"', source.replace(old, new)))
        run([ROOT/"kern-cross", "build", src, "--target", "x86_64", "--io", "--include", ROOT,
             "-o", image], check=True, timeout=30)
        try:
            replay(image, "x86_64", (), [], 8, e, samples)
        except AssertionError as error:
            detail, = error.args
            if index is None:
                assert detail == (frame, "display or tail"), detail
            else:
                assert detail[2] == frame and detail[-2][index] != detail[-1][index], detail
        else:
            raise AssertionError(("undetected display change", new))
    print("four incorrect display implementations rejected")


def main():
    if not __debug__:
        raise SystemExit("checks require assertions")
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--oracle", type=Path)
    parser.add_argument("--wasm", action="store_true")
    args = parser.parse_args()
    e = compose.paired(args.oracle)
    paired = [(e, list(queries(e))), exhaustive()]
    digest = sha256()
    for edit, samples in paired:
        upstream(edit, samples, args.oracle, digest)
    assert digest.hexdigest() == PIN
    print(sum(len(x) for _, x in paired), "live Rune displays" if args.oracle else "frozen Rune displays")
    targets = [(a, p, f) for a, p in TARGETS for f in ([], ["--opt"])]
    if args.wasm:
        targets.append(("wasm32", (), ["--stream"]))
    with TemporaryDirectory() as tmp:
        examples(Path(tmp), targets)
        negative_controls(Path(tmp))
        src = Path(tmp)/"display.kn"
        for size, capacity in ((8, 160), (504, 160), (504, 8192)):
            local = compose.corpus(capacity)
            sets = [(local, list(queries(local)))]
            sets += paired if capacity == 8192 else [boundaries()]
            src.write_text(driver(capacity, size))
            for arch, prefix, flags in targets:
                image = src.with_suffix("."+arch)
                run([ROOT/"kern-cross", "build", src, "--target", arch, "--io", *flags,
                     "--include", ROOT, "-o", image], check=True, timeout=30)
                for edit, samples in sets:
                    replay(image, arch, prefix, flags, size, edit, samples)
                print(arch, *flags, size, capacity, sum(len(x) for _, x in sets), "display snapshots")


if __name__ == "__main__":
    main()
