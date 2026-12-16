"""Replay bounded composition against character edits, snapshots and marked text."""
from argparse import ArgumentParser
from hashlib import sha256
from itertools import product
from pathlib import Path
from random import Random
from struct import pack, unpack_from
from subprocess import PIPE, run
from tempfile import TemporaryDirectory

from rune.edit.test_budget import Bounded, MAX
from rune.edit.test_history import DRIVER, check_example
from rune.edit.test_multi import LOADER
from rune.harness import ROOT, TARGETS

REPLY = 832+32+248


def driver(capacity):
    # Keep the editor protocol and append cursor, length settings and
    # the entire marked buffer. Only open and stale probes set the text.
    start = DRIVER.index("      var status=")
    end = DRIVER.index("      store64(reply,0", start)
    src = DRIVER[:start] + """
      let status=history_ime(op,n,m,count,
        bitcast_i64(load64(request,832)),bitcast_i64(load64(request,840)),
        single,readonly,secure,bitcast_i64(load64(request,848)),
        bitcast_i64(load64(request,856)),bitcast_i64(load64(request,864)));
""" + DRIVER[end:]
    src = src.replace("CAPACITY", str(capacity)).replace("request[832]", "request[872]")
    src = src.replace("edit_stops[19]", "edit_stops[35]")
    src = src.replace('  include "rune/edit/history.kn"', """
  buf gb_text[240];
  buf ime_mark[248];
  var ime_size;
  var ime_start;
  var ime_end;
  var ime_effect;
  include "rune/edit/history.kn"
  include "rune/grapheme/boundary.kn"
  include "rune/edit/budget.kn"
  include "rune/edit/compose.kn"
""")
    src = src.replace("      write(1,edit_clip,0,len(edit_clip));", """
      write(1,edit_clip,0,len(edit_clip));
      store64(reply,0,bitcast_u64(ime_size));
      store64(reply,8,bitcast_u64(ime_start));
      store64(reply,16,bitcast_u64(ime_end));
      store64(reply,24,bitcast_u64(ime_effect));
      write(1,reply,0,32);
      write(1,ime_mark,0,len(ime_mark));""")
    return 'include "rune/grapheme/properties.kn"\n' + src


def floor(data, n):
    return len(data[:n].decode(errors="ignore").encode())


class Composition(Bounded):
    def __init__(self, capacity):
        super().__init__(capacity)
        self.marks = []
        self.discard()

    def discard(self):
        self.mark = b""
        self.cursor = (-1, -1)

    def apply(self, event, raw, a, b, single):
        size = len(self.text.encode())
        if event == 9:
            self.reset()
            self.discard()
        elif event == 0:
            self.mark = raw
            self.cursor = (-1, -1)
            if raw and a >= 0:
                self.cursor = tuple(sorted((floor(raw, a), floor(raw, b))))
        elif event == 1 or (event == 5 and self.mark):
            incoming = raw if event == 1 else self.mark
            text = incoming.decode()
            if single:
                text = "".join(c for c in text if c not in "\r\n\u2028\u2029")
            if text:
                size, _ = self.edit(3, incoming, single)
                if size < 0:
                    return -1, 0
            self.discard()
            return size, 1 if event == 1 else 2
        elif event == 2 and not self.mark:
            data = self.text.encode()
            self.carets = [(floor(data, a), floor(data, b))]
            self.run = 0
            return size, 3
        elif event == 6:
            self.discard()
        elif event in (7, 8):
            self.run = 0
            if self.mark:
                self.discard()
            else:
                src, dst = (self.undo, self.redo) if event == 7 else (self.redo, self.undo)
                if not src:
                    return -1, 0
                step = src.pop()
                dst.append(step)
                self.text, self.carets = step[event-7]
                size = len(self.text.encode())
        return size, 0

    def event(self, event, text="", cursor=(-1, -1), *, document=None, selection=None,
              single=0, readonly=0, secure=0, limit=MAX, unit=1, version=17,
              reject=False, clusters=None, m=None):
        if document is not None:
            self.text = document
            self.carets = selection
        raw = text.encode() if isinstance(text, str) else text
        a, b = cursor
        change = 2 if document is not None else 0
        inputs = (event, len(self.text.encode()), len(raw) if m is None else m,
                  len(self.carets), single, readonly, secure, change)
        clip = raw.ljust(256, b"~")
        self.requests += pack("<8q", *inputs) + self.text.encode().ljust(256, b"\0") + clip
        self.requests += b"".join(pack("<qq", *p) for p in self.carets).ljust(256, b"\0")
        self.requests += pack("<5q", a, b, limit, unit, version)
        self.limit, self.unit, self.user, self.clusters = limit, unit, 1, clusters
        closed = event == 10 or secure == 1 or (change == 2 and event != 9)
        if closed:
            self.reset()
            self.discard()
            result, effect = (0 if event == 10 else -1), 0
        elif reject:
            result, effect = -1, 0
        else:
            result, effect = self.apply(event, raw, a, b, single)
        stored = sum(step[2] for step in self.undo+self.redo)
        state = (result, 0 if closed else len(self.text.encode()), 0 if closed else len(self.carets),
                 len(self.undo), len(self.redo), self.run, stored, 0)
        self.cases.append((inputs, state, self.text.encode(), self.carets, clip))
        self.marks.append(((len(self.mark), *self.cursor, effect), self.mark.ljust(248, b"\0")))
        return result

    def replay(self, output, arch, flags):
        width = REPLY
        assert len(output) == width*len(self.cases)
        history = bytearray()
        for i, (expected, mark) in enumerate(self.marks):
            base = i*width
            history += output[base:base+832]
            actual = unpack_from("<4q", output, base+832)
            assert actual == expected, (arch, flags, i, self.cases[i][0], expected, actual)
            assert output[base+864:base+width] == mark, (arch, flags, i, "mark or tail")
        self.verify(history, arch, flags)


def examples(e):
    send = e.event
    # Rune max_len_tests.rs and budget_tests.rs. Preedit is unrestricted.
    send(9, document="ab", selection=[(2, 2)])
    send(0, "かな", (5, 1), limit=3, unit=0)
    send(1, "かな", limit=3, unit=0)
    assert e.text == "abか"
    for commit in (True, False):
        send(9, document="ab", selection=[(2, 2)])
        send(0, "🦀🦀🦀" if commit else "🦀x", limit=4)
        send(3)
        send(4)
        send(2, cursor=(0, 1))
        assert e.mark and e.carets == [(2, 2)]
        if commit:
            send(1, "🦀🦀", limit=4)
        else:
            send(5, limit=4)
        send(5)
        assert e.text == "ab🦀" and not e.mark
    # A reconversion selects one range when idle and ends the run.
    send(9, document="ab\ncd", selection=[(1, 2), (4, 5)])
    send(1, "Z")
    assert e.text == "aZ\ncZ"
    send(1, "語")
    send(2, cursor=(MAX, 3))
    send(0, "に")
    send(0, "にほん")
    send(1, "日本")
    assert e.text == "aZ日本" and len(e.undo) == 2
    send(7)
    send(0, "x")
    send(8)
    assert len(e.redo) == 1 and not e.mark
    send(8)
    send(0, "x")
    send(7)
    send(7)
    send(7)
    assert e.text == "ab\ncd" and len(e.carets) == 2
    # Rejection consumes the mark but leaves the history run open.
    send(9, document="ab", selection=[(0, 0), (2, 2)])
    send(1, "🦀", limit=5)
    send(0, "z")
    send(1, "🇮🇳", clusters=["🇮🇳"], limit=5)
    send(1, "x", limit=5)
    send(1, "z", limit=5)
    assert e.text == "🦀xab" and len(e.undo) == 1
    send(7)
    send(8)
    # Keep both endpoints when only one replacement fits.
    send(9, document="abxy", selection=[(4, 3), (0, 2)])
    send(0, "🦀")
    send(5, limit=4)
    assert e.carets == [(5, 6), (4, 4)]
    send(7)
    send(8)
    send(0, "\r\n\u2028\u2029")
    send(5, single=1)
    send(1, "")
    assert e.carets == [(5, 6), (4, 4)]
    send(0, "e\u0301x")
    send(5, clusters=["e\u0301", "x"], limit=4)
    send(6)


def failures(e):
    send = e.event
    send(9, document="ab", selection=[(1, 1)])
    send(1, "a")
    send(0, "日本語", (5, 1))
    for ev in (0, 1):
        for data in (b"\x80", b"\xf0\x9f", b"\xed\xa0\x80", b"\xc0\x80"):
            send(ev, data, reject=True)
    for a, b in ((-1, 0), (0, -1), (-2, -2)):
        send(0, "y", (a, b), reject=True)
    for ev in (-1, 11, MAX):
        send(ev, reject=True)
    for bad in (dict(readonly=1), dict(limit=-1), dict(version=16), dict(unit=2),
                dict(single=2), dict(m=1), dict(secure=2)):
        send(5, reject=True, **bad)
    for m in (-1, 257):
        send(0, m=m, reject=True)
    send(0, b"x"*249, reject=True)
    send(1, b"x"*241, reject=True)
    assert e.mark == "日本語".encode()
    send(5)
    send(2, cursor=(-1, 0), reject=True)
    send(0, "v"*248)
    send(5, reject=True)
    send(6, readonly=1)
    send(0, "new")
    send(10)
    send(9, document="a", selection=[(1, 1)])
    send(1, "b")
    send(0, "new")
    send(1, "z", secure=1)
    send(9, document="a", selection=[(1, 1)])
    send(1, "b")
    send(0, "new")
    send(5, document="ac", selection=[(2, 2)])
    # An oversized log record is retryable after choosing a shorter prefix.
    send(9, document="", selection=[(0, 0)])
    send(1, "x")
    send(7)
    send(0, "a"*200, (MAX, 7))
    result = send(5)
    if e.capacity == 160:
        assert result == -1 and len(e.redo) == 1 and len(e.mark) == 200
        assert send(5, limit=4) == 4
    else:
        assert result == 200
    send(7)
    send(8)
    send(9, document="x"*245, selection=[(1, 1), (244, 244)])
    send(0, "abcde!")
    assert send(5) == -1
    send(0, "x")
    send(9, document="end", selection=[(0, 0)])
    send(5)


def corpus(capacity):
    e = Composition(capacity)
    examples(e)
    failures(e)
    send = e.event
    text = "Aé日🦀"
    offsets = [*range(len(text.encode())+1), MAX]
    send(9, document=text, selection=[(0, 0)])
    for a, b in product(offsets, repeat=2):
        send(0, text, (a, b))
        send(0, "")
        send(2, cursor=(a, b))
    # Every length in a family of combined characters. A first cluster
    # over budget must not expose the smaller suffix to that same caret.
    for cluster in ("e\u0301", "🇯🇵", "क्\u200dषि", "👩🏽\u200d💻", "👨\u200d👨\u200d👧"):
        for version, unit, limit, method in product((17, 18), (0, 1), range(17), (1, 5)):
            send(9, document="x|y", selection=[(3, 2), (0, 1)])
            send(0, cluster+"a", (1, MAX), limit=0)
            send(method, cluster+"a" if method == 1 else "", limit=limit, version=version,
                 unit=unit, clusters=[cluster, "a"])
            send(7)
            send(8)
    rng = Random(4672)
    for _ in range(60):
        send(9, document="a🦀\n漢字", selection=[(1, 5), (6, 9)])
        for _ in range(80):
            event = rng.choice((0, 0, 0, 1, 1, 1, 2, 3, 4, 5, 5, 6, 7, 8))
            raw = rng.choice(("", "x", "漢字", "🦀", "\x00", "a\r\nb", "\u2028", "\n")) if event < 2 else ""
            pos = (rng.randrange(26), rng.randrange(26)) if event in (0, 2) else (-1, -1)
            send(event, raw, pos, single=rng.randrange(2), limit=rng.randrange(24),
                 unit=rng.randrange(2), version=rng.choice((17, 18)))
        send(6)
        while e.undo:
            send(7)
        while e.redo:
            send(8)
    return e


def paired(oracle):
    # Version 17 uses the same segmentation data as the pinned Rune.
    # Each session starts with a fresh document. Serialize exactly the
    # observable editor state after every event, including cancellation.
    e = Composition(8192)
    events = bytearray()
    states = []

    def words(*values):
        return pack("<"+"I"*len(values), *values)

    def string(data):
        return words(len(data)) + data

    def send(event, text="", cursor=(0, 0), *, limit=24, unit=1, **options):
        events.extend(words(event, limit, unit, options.get("single", 0)))
        if event == 9:
            first, *others = options["selection"]
            events.extend(string(options["document"].encode()) + words(*first, len(others)))
            for pair in others:
                events.extend(words(*pair))
        if event in (0, 1):
            events.extend(string(text.encode()))
        if event in (0, 2):
            events.extend(words(257, 257) if cursor == (-1, -1) else words(*cursor))
        e.event(event, text, cursor, limit=limit, unit=unit, **options)
        state = string(e.text.encode()) + string(e.mark)
        cursor_out = e.cursor if e.cursor != (-1, -1) else (257, 257)
        state += words(*cursor_out, len(e.undo), len(e.redo), len(e.carets))
        states.append(state + b"".join(words(*pair) for pair in e.carets))

    for unit, limit, cluster in product((0, 1), range(12), ("🦀", "e\u0301", "🇨🇦", "👩🏽\u200d💻")):
        send(9, document="abxy", selection=[(4, 3), (0, 2)])
        send(0, cluster+"z", (4, 1), limit=0)
        send(2, cursor=(0, 1))
        send(5, limit=limit, unit=unit, clusters=[cluster, "z"])
        send(5)
        send(7)
        send(8)
    rng = Random(513)
    for _ in range(100):
        send(9, document="a🦀\n漢字", selection=[(1, 5), (6, 9)])
        for _ in range(60):
            event = rng.choice((0, 0, 1, 1, 1, 2, 3, 4, 5, 6, 7, 8))
            raw = rng.choice(("", "x", "漢字", "🦀", "\x00", "a\r\nb", "한", "\n")) if event < 2 else ""
            send(event, raw, (rng.randrange(26), rng.randrange(26)), limit=rng.randrange(24),
                 unit=rng.randrange(2))
    for limit, raw in product(range(8), ("\r", "\n", "\r\n", "\u2028\u2029", "か\r\n🦀", "a\u2029b")):
        send(9, document="abc", selection=[(2, 1)], single=1)
        send(0, raw, (-1, -1), single=1)
        send(4, single=1)
        send(5, single=1, limit=limit)
        send(7, single=1)
        send(8, single=1)
        send(1, raw, single=1, limit=limit)
    expected = b"".join(states)
    if oracle:
        reply = run([oracle], input=words(len(states))+events, stdout=PIPE, check=True, timeout=30).stdout
        offset = 0
        for i, state in enumerate(states):
            actual = reply[offset:offset+len(state)]
            assert state == actual, (i, e.cases[i][0], state, actual)
            offset += len(state)
        assert offset == len(reply)
    # Captured from rune-edit at 6310d14246e7dc3955f74990ef5604388c18e086.
    assert sha256(expected).hexdigest() == "fe876e1c7f2f04a1dbd5320c1b54370d60207751882757d75f9df551c50f9598"
    print(len(states), "live Rune snapshots" if oracle else "frozen Rune snapshots")
    return e


def mixed_history(example, arch, prefix, flags):
    # One history step can include Backspace, typing and an IME commit.
    # Undo during the next composition cancels it before moving the log.
    src = example.with_name("mixed.kn")
    header = example.read_text().split("  proc main()", 1)[0]
    header = header.replace("rune/grapheme/boundary.kn", "rune/grapheme/task.kn")
    src.write_text(header + """
  include "rune/edit/erase.kn"
  proc main() {
    edit_text[0]=97;
    edit_text[1]=98;
    edit_ranges[0]=2;
    edit_ranges[1]=2;
    if history_ime(9,2,0,1,-1,-1,0,0,0,3,0,17)!=2 { return 1; }
    if history_erase(2,1,0,17,0,0)!=1 { return 2; }
    edit_clip[0]=120;
    if history_budget(3,1,1,1,0,0,0,3,0,1,17)!=2 { return 3; }
    edit_clip[0]=121;
    if history_ime(1,2,1,1,-1,-1,0,0,0,3,0,17)!=3 { return 4; }
    if history_depth!=1 { return 5; }
    if history_ime(0,3,1,1,-1,-1,0,0,0,3,0,17)!=3 { return 6; }
    if history_ime(7,3,0,1,-1,-1,0,0,0,3,0,17)!=3 { return 7; }
    if ime_size!=0 || ime_start!=-1 || ime_end!=-1 || ime_effect!=0 || history_cursor!=1 { return 8; }
    write(1,edit_text,0,history_size);
    if history_ime(7,3,0,1,-1,-1,0,0,0,3,0,17)!=2 { return 9; }
    write(1,edit_text,0,history_size);
    if history_ime(8,2,0,1,-1,-1,0,0,0,3,0,17)!=3 { return 10; }
    write(1,edit_text,0,history_size);
    return 0;
  }
}
""")
    check_example(src, arch, prefix, flags, b"axyabaxy")


def main():
    if not __debug__:
        raise SystemExit("checks require assertions")
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--wasm", action="store_true")
    parser.add_argument("--oracle", type=Path, help="run the pinned Rune probe and verify every snapshot")
    args = parser.parse_args()
    targets = [(arch, prefix, flags) for arch, prefix in TARGETS for flags in ([], ["--opt"])]
    if args.wasm:
        targets.append(("wasm32", (), ["--stream"]))
    with TemporaryDirectory() as tmp:
        example = Path(tmp)/"example.kn"
        section = Path(__file__).with_name("README.md").read_text().split("## Input method composition", 1)[1]
        example.write_text(section.split("```metal\n", 1)[1].split("```", 1)[0])
        for arch, prefix, flags in targets:
            check_example(example, arch, prefix, flags, "かなabか".encode())
            mixed_history(example, arch, prefix, flags)
        src = Path(tmp)/"compose.kn"
        for capacity in (160, 8192):
            sets = [corpus(capacity)]
            if capacity == 8192:
                sets.append(paired(args.oracle))
            src.write_text(driver(capacity))
            for arch, prefix, flags in targets:
                image = src.with_suffix("."+arch)
                run([ROOT/"kern-cross", "build", src, "--target", arch, "--io", *flags,
                     "--include", ROOT, "-o", image], check=True, timeout=30)
                for e in sets:
                    cmd = [*prefix, image]
                    if arch == "wasm32":
                        cmd = ["node", "--input-type=module", "-e", LOADER, image, str(len(e.cases)*REPLY)]
                    output = run(cmd, cwd=ROOT, input=e.requests, stdout=PIPE, timeout=45, check=True).stdout
                    e.replay(output, arch, flags)
                    print(arch, *flags, capacity, "bytes", len(e.cases), "composition operations")


if __name__ == "__main__":
    main()
