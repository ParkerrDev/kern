"""Replay Rune history against an independent plain-text snapshot stack."""
from argparse import ArgumentParser
from pathlib import Path
from random import Random
from struct import pack, unpack_from
from subprocess import PIPE, run
from tempfile import TemporaryDirectory

from rune.edit.test_multi import LOADER, normalize, reference
from rune.harness import ROOT, TARGETS

DRIVER = """
task {
  buf edit_text[256];
  buf edit_result[512];
  buf edit_clip[256];
  buf edit_clean[256];
  words edit_ranges[32];
  words edit_work[48];
  words edit_stops[19];
  buf history_shadow[256];
  buf history_data[CAPACITY];
  buf request[832];
  buf reply[320];
  include "rune/edit/history.kn"

  proc main() {
    while 1==1 {
      var got=0;
      while got<len(request) {
        let k=read(0,request,got,len(request)-got);
        if k==0 { return got; }
        got+=k;
      }
      let op=bitcast_i64(load64(request,0));
      let n=bitcast_i64(load64(request,8));
      let m=bitcast_i64(load64(request,16));
      let count=bitcast_i64(load64(request,24));
      let single=bitcast_i64(load64(request,32));
      let readonly=bitcast_i64(load64(request,40));
      let secure=bitcast_i64(load64(request,48));
      let replace=load32(request,56);
      if replace==2 { copybytes(edit_text,0,request,64,256); }
      copybytes(edit_clip,0,request,320,256);
      var i=0;
      if replace!=0 {
        while i<32 {
          edit_ranges[i]=bitcast_i64(load64(request,576+8*i));
          i+=1;
        }
      }
      var status=0;
      if op==4 { status=history_open(n,count,secure); }
      else { if op==5 || op==6 { status=history_move(op-5,n,readonly,secure); }
      else { if op==7 { status=history_break(); }
      else { if op==8 { status=history_clear(); }
      else { status=history_edit(op,n,m,count,single,readonly,secure); } } } }
      store64(reply,0,bitcast_u64(status));
      store64(reply,8,bitcast_u64(history_size));
      store64(reply,16,bitcast_u64(history_count));
      store64(reply,24,bitcast_u64(history_cursor));
      store64(reply,32,bitcast_u64(history_depth-history_cursor));
      store64(reply,40,bitcast_u64(history_run));
      store64(reply,48,bitcast_u64(history_offsets[history_depth]));
      var residual=0;
      if history_count==0 {
        i=0;
        while residual<len(history_data) && history_data[residual]==0 { residual+=1; }
        if residual==len(history_data) { residual=0; } else { residual=1; }
        while i<len(history_shadow) {
          if history_shadow[i]!=0 { residual=1; }
          i+=1;
        }
      }
      store64(reply,56,bitcast_u64(residual));
      i=0;
      while i<32 {
        store64(reply,64+8*i,bitcast_u64(edit_ranges[i]));
        i+=1;
      }
      write(1,reply,0,len(reply));
      write(1,edit_text,0,len(edit_text));
      write(1,edit_clip,0,len(edit_clip));
    }
    return 0;
  }
}
"""


def width(previous, current):
    # Count the common prefix and suffix in Unicode characters. The
    # implementation compares bytes then retreats to scalar boundaries.
    a, before = previous
    b, after = current
    while a and b and a[0] == b[0]:
        a, b = a[1:], b[1:]
    while a and b and a[-1] == b[-1]:
        a, b = a[:-1], b[:-1]
    per_stop = 8 if any(x != y for x, y in after) else 4
    return 20 + len(a.encode()) + len(b.encode()) + 8*len(before) + per_stop*len(after)


class Editor:
    def __init__(self, capacity):
        self.capacity = capacity
        self.requests = bytearray()
        self.cases = []

    def reset(self):
        self.undo, self.redo, self.run = [], [], 0

    def send(self, op, payload=b"", selection=None, document=None, single=0, readonly=0,
             secure=0, reject=False, m=None, count=None, n=None):
        if document is not None:
            self.text = document
        if selection is not None:
            self.carets = selection
        text, pairs = self.text, self.carets
        size = len(text.encode())
        change = 2 if document is not None else int(selection is not None)
        fields = op, size if n is None else n, len(payload) if m is None else m, (
            len(pairs) if count is None else count), single, readonly, secure, change
        self.requests += pack("<8q", *fields) + text.encode().ljust(256, b"\0") + payload.ljust(256, b"\0")
        self.requests += b"".join(pack("<qq", *pair) for pair in pairs).ljust(256, b"\0")
        status, output = -1, payload
        if reject:
            pass
        elif op == 4:
            self.reset()
            status = size
        elif op == 7:
            self.run = 0
            status = 0
        elif op == 8 or document is not None:
            self.reset()
            status = 0 if op == 8 else -1
        elif op in (5, 6):
            self.run = 0
            src, dst = (self.undo, self.redo) if op == 5 else (self.redo, self.undo)
            if src:
                change = src.pop()
                dst.append(change)
                self.text, self.carets = change[op-5]
                status = len(self.text.encode())
        else:
            status, output = self.edit(op, payload, single)
        storage = sum(change[2] for change in self.undo + self.redo)
        empty = op == 8 or (op != 4 and document is not None)
        if empty:
            self.published = 0
        elif status >= 0 and op not in (1, 7):
            self.published = len(self.carets)
        state = (status, 0 if empty else len(self.text.encode()), self.published,
                 len(self.undo), len(self.redo), self.run, storage, 0)
        self.cases.append((fields, state, self.text.encode(), self.carets, output.ljust(256, b"\0")))
        return status

    def edit(self, op, payload, single):
        text, pairs = self.text, self.carets
        copied = b"\n".join(text[a:b].encode() for a, b, _ in normalize(text, pairs) if a != b)
        clip = payload
        if op in (1, 2):
            if len(copied) > 256:
                return -1, payload
            clip = copied + payload[len(copied):]
            if op == 1:
                return len(copied), clip
        insert = "" if op == 2 else payload.decode()
        result, primary, positions = reference(text, insert, pairs, single, route=op == 0)
        if len(result) > 256:
            return -1, payload
        status = self.record(result, primary, positions, int(op == 3))
        if status < 0:
            return -1, payload
        return (len(copied) if op == 2 else status), clip

    def record(self, result, primary, positions, kind):
        positions.insert(0, positions.pop(primary))
        return self.record_state((result.decode(), [(p, p) for p in positions]), kind)

    def record_state(self, after, kind):
        prior = self.text, self.carets
        if self.text != after[0]:
            join = (self.run, kind) in ((1, 1), (2, 1), (2, 2)) and self.undo[-1][1] == prior
            before = self.undo[-1][0] if join else prior
            span = width(before, after)
            if span > self.capacity:
                return -1
            if join:
                self.undo.pop()
            self.redo.clear()
            self.undo.append((before, after, span))
            while len(self.undo) > 128 or sum(step[2] for step in self.undo) > self.capacity:
                self.undo.pop(0)
            self.run = kind
        elif not kind:
            self.run = 0
        self.text, self.carets = after
        return len(self.text.encode())

    def verify(self, output, arch, flags):
        assert len(output) == len(self.cases)*832, (arch, flags, len(output))
        for i, (fields, state, raw, pairs, clip) in enumerate(self.cases):
            row = output[832*i:832*(i+1)]
            actual = (unpack_from("<8q", row), row[320:320+len(raw)],
                      [unpack_from("<qq", row, 64+16*k) for k in range(len(pairs))], row[576:])
            if actual != (state, raw, pairs, clip):
                raise AssertionError((arch, flags, i, fields, state, actual[0], raw, actual[1],
                                      pairs, actual[2], clip.rstrip(b"\0"), actual[3].rstrip(b"\0")))


def examples(e):
    # Upstream multi_caret_tests.rs, simultaneous typing and cut examples.
    send = e.send
    carets = [(2, 2), (8, 8), (13, 13)]
    send(4, document="alpha\nbeta\ngamma", selection=carets)
    send(3, b"X")
    send(3, b"Y")
    assert e.text == "alXYpha\nbeXYta\ngaXYmma" and len(e.undo) == 1
    send(5)
    assert e.carets == carets and e.text == "alpha\nbeta\ngamma"
    send(6)
    assert e.carets == [(4, 4), (12, 12), (19, 19)]
    send(4, document="foo bar foo baz foo", selection=[(0, 3), (8, 11), (16, 19)])
    send(0, b"one\ntwo\nthree")
    send(0, b"!")
    send(2, selection=[(0, 3), (9, 12)])
    assert e.text == "! bar ! baz three!"
    send(5)
    assert e.text == "one! bar two! baz three!"
    send(6)
    send(5)
    send(5)
    send(1, readonly=1)
    send(6)
    send(0, b"branch")
    assert send(6) == -1

    # Collapse adjacent removals, retain direction and a non-leftmost primary.
    send(4, document="aéb🙂cd", selection=[(8, 4), (0, 3), (3, 4), (8, 9)])
    send(2)
    assert e.carets == [(0, 0)]
    send(5)
    send(6)
    send(5)
    send(0, "é\nê\n𐐀\n🙂".encode())
    send(5)
    send(6)
    send(4, document="é", selection=[(2, 0)])
    send(0, "ê".encode())  # same leading byte
    send(0, "Ī".encode(), selection=[(0, 2)])  # same trailing byte
    send(5)
    send(5)
    send(0, "é".encode())  # only the selection changes, redo survives
    send(6)
    send(4, document="a|b", selection=[(2, 2), (0, 0)])
    send(3, b"\n")
    send(3, b"Z")
    send(7)
    send(3, b"!")
    send(5)
    send(5)
    send(6)
    send(6)
    send(3, b"?", selection=[(0, 0)])
    send(5)
    for kwargs in (dict(m=-1), dict(m=257), dict(readonly=1), dict(secure=1),
                   dict(single=2), dict(count=0), dict(count=17), dict(n=-1)):
        send(0, b"x", reject=True, **kwargs)
    send(0, b"\xff", reject=True)
    send(4, secure=1, reject=True)
    send(3, b"denied", readonly=1, reject=True)
    send(2, b"keep", secure=1, reject=True)
    send(9, reject=True)
    send(5, secure=1, reject=True)
    send(6, readonly=1, reject=True)
    send(6)
    send(4, document="éx", selection=[(2, 2)])
    send(0, b"a", selection=[(1, 1)], reject=True)
    send(0, b"a", selection=[(2, 2)])
    send(5, document="éay")  # replacement outside the last splice
    send(4, document="b"*256, selection=[(0, 0)])
    send(3, b"x")
    send(2, selection=[(0, 128), (128, 256)])
    send(8)


def corpus(capacity):
    e = Editor(capacity)
    examples(e)
    send = e.send
    if capacity >= 8192:
        send(4, document="", selection=[(0, 0)])
        for _ in range(140):
            send(0, b"x")
        for _ in range(129):
            send(5)
        assert e.text == "x"*12
        for _ in range(129):
            send(6)
    else:
        send(4, document="a"*150, selection=[(150, 0)])
        assert send(2, b"keep") == -1
        send(4, document="", selection=[(0, 0)])
        assert send(3, b"a"*(capacity-32)) >= 0
        assert send(3, b"b") == -1
        send(5)
        send(6)
        send(4, document="", selection=[(0, 0)])
        for _ in range(3):
            send(0, b"b"*14)
        send(3, b"ab")
        send(3, b"c"*36)
        send(5)
        send(6)

    random = Random(26855)
    for _ in range(42):
        send(4, document="é🙂ab\n京ş\0élan", selection=[(0, 0)])
        for _ in range(90):
            op = random.choice([0, 0, 1, 2, 3, 3, 3, 5, 5, 6, 7])
            pairs = None
            if op <= 3 and random.randrange(3) == 0:
                offsets = [len(e.text[:i].encode()) for i in range(len(e.text)+1)]
                pairs = [(random.choice(offsets), random.choice(offsets)) for _ in range(random.randint(1, 6))]
            payload = random.choice(["", "🙂", "x", "a\nb", "é", "\0", "\r\n", "b\u2029ç", "ê", "𐐀"])
            send(op, payload.encode(), selection=pairs, single=random.randrange(2))
        for op in (5, 6):
            for _ in range(len(e.undo if op == 5 else e.redo)):
                send(op)
    return e


def large_step(tmp, arch, prefix, flags):
    # A newest change can exceed the soft 1 MiB budget. A subsequent
    # smaller edit must evict it even when physical space remains.
    src = Path(tmp)/"large.kn"
    src.write_text("""
task {
  buf edit_text[1048577];
  buf edit_result[1048577];
  buf edit_clip[1];
  buf edit_clean[1];
  words edit_ranges[2];
  words edit_work[3];
  words edit_stops[4];
  buf history_shadow[1048577];
  buf history_data[1052672];
  include "rune/edit/history.kn"
  proc main() {
    if history_open(1048576,1,0)<0 { return 1; }
    edit_clip[0]=120;
    if history_edit(0,1048576,1,1,0,0,0)!=1048577 { return 2; }
    edit_ranges[0]=1048577;
    edit_ranges[1]=0;
    if history_edit(0,1048577,0,1,0,0,0)!=0 || history_cursor!=1 { return 3; }
    if history_move(0,0,0,0)!=1048577 || edit_text[0]!=120 { return 4; }
    if edit_ranges[0]!=1048577 || edit_ranges[1]!=0 { return 5; }
    if history_move(1,1048577,0,0)!=0 { return 6; }
    if history_edit(0,0,1,1,0,0,0)!=1 || history_cursor!=1 { return 7; }
    if history_move(0,1,0,0)!=0 || history_move(0,0,0,0)!=-1 { return 8; }
    return 0;
  }
}
""")
    check_example(src, arch, prefix, flags, b"")


def check_example(src, arch, prefix, flags, expected):
    image = src.with_suffix("."+arch)
    run([ROOT/"kern-cross", "build", src, "--target", arch, "--io", *flags,
         "--include", ROOT, "-o", image], check=True, timeout=30)
    cmd = [*prefix, image]
    if arch == "wasm32":
        cmd = ["node", "--input-type=module", "-e", LOADER, image, "128"]
    result = run(cmd, cwd=ROOT, input=b"", stdout=PIPE, check=True, timeout=30)
    assert result.stdout == expected, (arch, flags, result.stdout)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--wasm", action="store_true")
    args = parser.parse_args()
    targets = [(arch, prefix, flags) for arch, prefix in TARGETS for flags in ([], ["--opt"])]
    if args.wasm:
        targets.append(("wasm32", (), ["--stream"]))
    with TemporaryDirectory() as tmp:
        example = Path(tmp)/"example.kn"
        section = Path(__file__).with_name("README.md").read_text().split("## Undo and redo", 1)[1]
        example.write_text(section.split("```metal\n", 1)[1].split("```", 1)[0])
        for arch, prefix, flags in targets:
            check_example(example, arch, prefix, flags, b"aXY|bXY")
            large_step(tmp, arch, prefix, flags)
        src = Path(tmp)/"history.kn"
        for capacity in (160, 8192):
            e = corpus(capacity)
            src.write_text(DRIVER.replace("CAPACITY", str(capacity)))
            for arch, prefix, flags in targets:
                image = src.with_suffix("."+arch)
                run([ROOT/"kern-cross", "build", src, "--target", arch, "--io", *flags,
                     "--include", ROOT, "-o", image], check=True, timeout=30)
                cmd = [*prefix, image]
                if arch == "wasm32":
                    cmd = ["node", "--input-type=module", "-e", LOADER, image, str(len(e.requests))]
                out = run(cmd, cwd=ROOT, input=e.requests, stdout=PIPE, timeout=30, check=True).stdout
                e.verify(out, arch, flags)
                print(arch, *flags, capacity, "bytes", len(e.cases), "history checks")


if __name__ == "__main__":
    main()
