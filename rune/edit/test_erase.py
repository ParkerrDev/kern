"""Multi-caret erasure against Rune's pinned key records and snapshot history."""
from argparse import ArgumentParser
from hashlib import sha256
from itertools import combinations
from pathlib import Path
from struct import unpack_from
from subprocess import PIPE, run
from tempfile import TemporaryDirectory

from rune.edit.test_history import DRIVER, Editor
from rune.edit.test_multi import LOADER, normalize, reference
from rune.grapheme.cases import FROZEN, TEXTS, boundaries, check_boundaries, encode, key_rows, requests
from rune.grapheme.test_grapheme import build, replay
from rune.harness import ROOT, TARGETS


# Replay the task implementation independently of the native scalar
# helpers, including the complete property edge and break corpus.
PROBE = """
include "rune/grapheme/properties.kn"
task {
  buf row[76];
  buf gb_text[64];
  buf reply[12];
  include "rune/grapheme/task.kn"
  proc main() {
    while 1==1 {
      var got=0;
      while got<len(row) {
        let used=read(0,row,got,len(row)-got);
        if used==0 { return got; }
        got+=used;
      }
      let n=load32(row,0);
      let pos=load32(row,4);
      let version=load32(row,8);
      if n>len(gb_text) || pos>n || (version!=17 && version!=18) { return 1; }
      copybytes(gb_text,0,row,12,n);
      if utf8(gb_text,0,n)!=n { return 2; }
      if pos<n && bit(gb_text[pos],192)==128 { return 3; }
      let start=gb_scan(0,pos,version,0);
      store32(reply,0,start);
      store32(reply,4,gb_scan(pos,n,version,1));
      store32(reply,8,gb_delete(start,pos,version));
      write(1,reply,0,12);
    }
    return 0;
  }
}
"""


def driver():
    includes = """
include "rune/grapheme/properties.kn"
"""
    erase = """
  buf gb_text[240];
  include "rune/edit/history.kn"
  include "rune/grapheme/task.kn"
  include "rune/edit/erase.kn"
"""
    original = "status=history_edit(op,n,m,count,single,readonly,secure);"
    dispatch = "status=history_erase(n,count,op-10,single,readonly,secure);"
    history = '  include "rune/edit/history.kn"'
    assert DRIVER.count(original) == DRIVER.count(history) == 1
    return includes + DRIVER.replace(history, erase).replace(
        original, "if op>=10 { "+dispatch+" } else { "+original+" }")


def frozen_keys(tmp):
    cmd = build(tmp, "x86_64", (), "keys")
    stops = {}
    for version in (17, 18):
        keys = key_rows()
        raw = replay(cmd, b"".join(encode(s, p, version) for s, p in keys))
        assert len(raw) == len(keys)*72 and sha256(raw).hexdigest() == FROZEN[version][2]
        for i, (text, pos) in enumerate(keys):
            for direction in (0, 1):
                at, focus, length = unpack_from("<iii", raw, 72*i+48+12*direction)
                assert at == focus and at <= pos <= at+length
                stops[text, pos, version, direction] = at, at+length
    return stops


class Erase(Editor):
    def edit(self, op, payload, single):
        if op < 10:
            return super().edit(op, payload, single)
        raw = self.text.encode()
        ranges = []
        for a, b, main in normalize(self.text, self.carets):
            lo, hi = len(self.text[:a].encode()), len(self.text[:b].encode())
            if lo == hi:
                if raw.isascii() and b"\r" not in raw:
                    lo, hi = (max(0, lo-1), hi) if op == 10 else (lo, min(len(raw), hi+1))
                else:
                    lo, hi = self.stops[raw, lo, single, op-10]
            ranges.insert(0 if main else len(ranges), (lo, hi))
        if all(a == b for a, b in ranges):
            return len(raw), payload
        result, primary, positions = reference(self.text, "", ranges, False)
        return self.record(result, primary, positions, 2), payload


def cases(stops):
    e = Erase(160)
    e.stops = stops
    # Manual byte targets for the two decomposed accents in the guide.
    for start in (0, 4):
        e.stops["á|b́".encode(), start+3, 18, 0] = start+1, start+3
        e.stops["á|b́".encode(), start, 18, 1] = start, start+3
    send = e.send
    for version in (17, 18):
        for text in TEXTS:
            offsets = list(boundaries(text))
            pairs = [(p, p) for p in offsets]
            for op in (10, 11):
                for a, b in [*pairs, *combinations(offsets, 2)]:
                    selection = [(b, b)] if a == b else [(b, b), (a, a)]
                    send(4, document=text, selection=selection)
                    send(op, b"keep", single=version)
                    send(5)
                    send(6)

    send(4, document="á|b́", selection=[(7, 7), (3, 3)])
    send(10, single=18)
    assert e.text == "a|b"
    send(5)
    send(11, single=18, selection=[(4, 4), (0, 0)])
    assert e.text == "|"
    send(5)
    send(4, document="abc|def", selection=[(6, 6), (2, 2)])
    send(10, single=18)
    send(11, single=18)
    assert e.text == "a|d" and len(e.undo) == 1
    send(3, b"X")
    assert e.text == "aX|dX" and len(e.undo) == 1
    send(10, single=18)
    assert len(e.undo) == 2
    send(5)
    send(5)
    assert e.text == "abc|def" and e.carets == [(6, 6), (2, 2)]
    send(6)
    send(10, single=17, selection=[(4, 2), (1, 1)])
    assert send(6) == -1
    send(5)
    send(10, single=18, readonly=1, reject=True)
    send(11, single=18, secure=1, reject=True)
    send(10, single=19, reject=True)
    send(12, single=17, reject=True)
    send(4, document="é", selection=[(2, 2)])
    send(10, selection=[(1, 1)], single=18, reject=True)
    send(4, document="a"*241, selection=[(1, 1)])
    send(10, single=17, reject=True)
    send(4, document="a"*150, selection=[(150, 0)])
    assert send(11, b"keep", single=18) == -1
    send(5)
    return e


def compile_driver(src, arch, prefix, flags, capacity):
    image = src.with_suffix("."+arch)
    run([ROOT/"kern-cross", "build", src, "--target", arch, "--io", *flags,
         "--include", ROOT, "-o", image], check=True, timeout=30)
    if arch == "wasm32":
        return ["node", "--input-type=module", "-e", LOADER, image, str(capacity)]
    return [*prefix, image]


def main():
    if not __debug__:
        raise SystemExit("checks require Python assertions")
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--wasm", action="store_true", help="also run the stream under Node")
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        e = cases(frozen_keys(tmp))
        src = Path(tmp)/"driver.kn"
        src.write_text(driver().replace("CAPACITY", str(e.capacity)))
        probe = Path(tmp)/"probe.kn"
        probe.write_text(PROBE)
        samples = {v: b"".join(encode(text, p, v).ljust(76, b" ") for text, p in requests(v))
                   for v in (17, 18)}
        targets = [(a, p, f) for a, p in TARGETS for f in ([], ["--opt"])]
        if args.wasm:
            targets.append(("wasm32", (), ["--stream"]))
        for arch, prefix, flags in targets:
            cmd = compile_driver(probe, arch, prefix, flags, 12*max(v[0] for v in FROZEN.values()))
            for version, raw in samples.items():
                out = replay(cmd, raw)
                count, digest, _ = FROZEN[version]
                assert len(out) == count*12 and sha256(out).hexdigest() == digest, (arch, version)
                check_boundaries(version, out)
            cmd = compile_driver(src, arch, prefix, flags, len(e.requests))
            out = run(cmd, cwd=ROOT, input=e.requests, stdout=PIPE, timeout=60, check=True).stdout
            e.verify(out, arch, flags)
            print(arch, *flags, sum(v[0] for v in FROZEN.values()), "positions,", len(e.cases), "erase checks")


if __name__ == "__main__":
    main()
