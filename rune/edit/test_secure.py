"""Test synthetic Rune secret fields only. The fixture protocol reads back model storage."""
from argparse import ArgumentParser
from bisect import bisect_right
from hashlib import sha256
from itertools import product
from pathlib import Path
from random import Random
from struct import pack, unpack_from
from subprocess import PIPE, run
from tempfile import TemporaryDirectory

from rune.edit.test_history import check_example
from rune.edit.test_multi import LOADER
from rune.harness import ROOT, TARGETS

BULLET = "•".encode()
MAX = 2**63-1
PIN = "c0bfeb5caa22445e5e2ef544ddb8136b167924dca6669cd66888775585591030"

DRIVER = """
task {
  buf secret_text[CAPACITY];
  buf secret_input[256];
  buf request[296];
  buf reply[128];
  buf visible[768];
  include "rune/edit/secure.kn"

  proc main() {
    while 1==1 {
      var got=0;
      while got<len(request) {
        let readn=read(0,request,got,len(request)-got);
        if readn==0 { return got; }
        got+=readn;
      }
      let op=bitcast_i64(load64(request,0));
      let n=bitcast_i64(load64(request,8));
      let a=bitcast_i64(load64(request,16));
      let b=bitcast_i64(load64(request,24));
      let p=bitcast_i64(load64(request,32));
      copybytes(secret_input,0,request,40,256);
      let status=secret_step(op,n,a,b);
      store64(reply,0,bitcast_u64(status));
      store64(reply,8,bitcast_u64(secret_live));
      store64(reply,16,bitcast_u64(secret_size));
      store64(reply,24,bitcast_u64(secret_anchor));
      store64(reply,32,bitcast_u64(secret_focus));
      store64(reply,40,bitcast_u64(secret_offset(p,0)));
      store64(reply,48,bitcast_u64(secret_offset(p,1)));
      store64(reply,56,bitcast_u64(secret_selection(0)));
      store64(reply,64,bitcast_u64(secret_selection(1)));
      store64(reply,72,bitcast_u64(secret_shown));
      store64(reply,80,bitcast_u64(secret_fresh));
      store64(reply,88,bitcast_u64(secret_mask));
      store64(reply,96,bitcast_u64(secret_single));
      store64(reply,104,bitcast_u64(secret_byte(p)));
      store64(reply,112,bitcast_u64(secret_byte(-1)));
      var i=0;
      var dirty=0;
      while i<len(secret_input) {
        if secret_input[i]!=0 { dirty=1; }
        i+=1;
      }
      store64(reply,120,bitcast_u64(dirty));
      if secret_selection(2)!=-1 || secret_offset(1,2)!=-1 { return 1; }
      i=0;
      while i<status { visible[i]=secret_byte(i); i+=1; }
      if status>=0 && secret_byte(status)!=-1 { return 2; }
      write(1,reply,0,len(reply));
      write(1,secret_text,0,len(secret_text));
      if status>0 { write(1,visible,0,status); }
    }
    return 0;
  }
}
"""


def positions(text):
    offsets = [0]
    for ch in text:
        offsets.append(offsets[-1]+len(ch.encode()))
    return offsets


def words(*values):
    return pack("<"+"I"*len(values), *values)


def string(data):
    return words(len(data))+data


class Field:
    def __init__(self, capacity=256):
        self.capacity = capacity
        self.requests = bytearray()
        self.events = []
        self.snapshots = []
        self.reset()

    def reset(self):
        self.text = ""
        self.single = self.shown = self.live = self.fresh = self.exit_width = 0
        self.anchor = self.focus = 0

    def mask_length(self):
        if self.live == 2:
            return self.exit_width
        return 3*len(self.text) if self.single else 36*bool(self.text)

    def apply(self, op, value, a, b):
        if op in (0, 8):
            self.reset()
        if op == 8:
            return
        if op == 0:
            self.text = value
            self.single = a
            self.live = 1
            self.fresh = int(bool(value))
            self.anchor = self.focus = len(value)
            return
        assert self.live == 1
        if op == 1:
            offsets = positions(self.text)
            self.anchor, self.focus = (bisect_right(offsets, j)-1 for j in (a, b))
        elif op == 2:
            self.shown = a
        elif op in (3, 4):
            start, stop = sorted((self.anchor, self.focus))
            if not self.single and not self.shown:
                start = 0 if start != stop or self.fresh else len(self.text)
                stop = len(self.text)
            if self.single:
                value = value.translate(dict.fromkeys(map(ord, "\r\n\u2028\u2029")))
            else:
                value = value.replace("\r\n", "\n").replace("\r", "\n")
            self.text = self.text[:start]+value+self.text[stop:]
            self.anchor = self.focus = start+len(value)
            self.fresh = 0
        elif op == 5:
            self.single = a
        elif op == 6:
            self.text = ""
            self.anchor = self.focus = self.shown = self.fresh = 0
        elif op == 7:
            width = self.mask_length()
            self.reset()
            self.live = 2
            self.exit_width = width
        else:
            assert op == 9
        assert len(self.text.encode()) <= self.capacity

    def send(self, op, value="", a=0, b=0, pos=0, *, reject=False, size=None):
        raw = value if isinstance(value, bytes) else value.encode()
        assert len(raw) <= 256
        args = (op, len(raw) if size is None else size, a, b, pos)
        self.requests += pack("<5q", *args)+raw.ljust(256, b"~")
        self.events.append((args, raw))
        if reject:
            if op in (0, 8):
                self.reset()
            self.shown = 0
        else:
            self.apply(op, value, a, b)
        offsets = positions(self.text)
        anchor, focus = offsets[self.anchor], offsets[self.focus]
        text = self.text.encode()
        mask = self.mask_length()
        shown = text if self.shown else BULLET*(mask//3)
        forward = reverse = left = right = -1
        if self.live == 1:
            if self.shown:
                forward = reverse = min(pos, len(text))
                left, right = anchor, focus
            elif self.single:
                forward = 3*(bisect_right(offsets, pos)-1)
                reverse = offsets[min(pos//3, len(self.text))]
                left, right = 3*self.anchor, 3*self.focus
            else:
                forward, reverse = mask, len(text)
                left, right = 0, mask if anchor != focus else 0
        if pos < 0:
            forward = reverse = -1
        sample = shown[pos] if 0 <= pos < len(shown) else -1
        status = -1 if reject else len(shown)
        fields = (status, self.live, len(text), anchor, focus, forward, reverse, left, right,
                  self.shown, self.fresh, mask, self.single, sample, -1, 0)
        self.snapshots.append((fields, text, b"" if reject else shown))

    def compare_rune(self, adapter):
        requests = bytearray(words(len(self.events)))
        expected = []
        for (args, raw), (fields, text, shown) in zip(self.events, self.snapshots, strict=True):
            op, _, a, b, pos = args
            requests += words(op, a, b)+string(raw)+words(pos)
            state = string(shown)
            if op != 7:
                state += words(*fields[3:11])+string(text)
            expected.append(state)
        if adapter:
            result = run([adapter], input=requests, stdout=PIPE, check=True, timeout=30).stdout
            off = 0
            for i, state in enumerate(expected):
                assert result[off:off+len(state)] == state, ("Rune", i, self.events[i][0])
                off += len(state)
            assert off == len(result)
        digest = sha256(b"".join(expected)).hexdigest()
        assert digest == PIN, digest
        print(len(expected), "live Rune states" if adapter else "frozen Rune states")

    def replay(self, image, arch, prefix, flags):
        command = [*prefix, image]
        if arch == "wasm32":
            size = sum(128+self.capacity+len(shown) for _, _, shown in self.snapshots)
            command = ["node", "--input-type=module", "-e", LOADER, image, str(size)]
        result = run(command, cwd=ROOT, input=self.requests, stdout=PIPE, check=True, timeout=40).stdout
        off = 0
        for i, (fields, text, shown) in enumerate(self.snapshots):
            meta = (arch, flags, self.capacity, i, self.events[i][0])
            actual = unpack_from("<16q", result, off)
            assert actual == fields, (meta, fields, actual)
            off += 128
            assert result[off:off+self.capacity] == text.ljust(self.capacity, b"\0"), (meta, "model or tail")
            off += self.capacity
            assert result[off:off+len(shown)] == shown, (meta, "display")
            off += len(shown)
        assert off == len(result)


def paired():
    field = Field()
    send = field.send
    # All anchor and focus bytes, including UTF-8 continuation bytes.
    # Cross the end of the bullet layout and the model in each direction.
    for single, shown in product((0, 1), repeat=2):
        sample = "aé日🦀"
        send(0, sample, single)
        send(2, a=shown)
        for a, b in product(range(12), repeat=2):
            for p in range(38):
                send(1, a=a, b=b, pos=p)
    for single, sample in product((0, 1), ("", "é", "e\u0301", "👩🏽\u200d💻", "h\0i", "🇨🇦",
                                         "a\rb\r\nc\n", "abc", "a"*64, "a"*65, "a"*256, "日"*85)):
        send(0, sample, single)
        for p in (0, 1, 2, 3, 35, 36, 37, 191, 192, 193, 767, 768, 2**32-1):
            send(1, a=p, b=0, pos=p)
        send(2, a=1)
        send(7)
    # Hidden multiline input replaces a pristine value. A subsequent
    # collapsed selection appends, even when the caret was set elsewhere.
    for single, shown, op, text in product((0, 1), (0, 1), (3, 4),
                                          ("x", "", "a\rb\r\nc\nd", "A\u2028B\u2029", "\0🦀")):
        send(0, "a日c", single)
        send(2, a=shown)
        send(1, a=1, b=1)
        send(op, text)
        send(1, a=0, b=0)
        send(op, "!")
        send(1, a=1, b=0)
        send(op, "z")
        send(9, "ignored")
        send(7)
    rng = Random(11531)
    for _ in range(90):
        send(0, "a🦀\n한字", rng.randrange(2))
        for _ in range(55):
            op = rng.choice((1, 1, 1, 2, 2, 3, 3, 4, 4, 5, 6, 9))
            pos = rng.randrange(50)
            if op == 1:
                send(op, a=rng.randrange(20), b=rng.randrange(20), pos=pos)
            elif op in (2, 5):
                send(op, a=rng.randrange(2), pos=pos)
            elif op in (3, 4, 9):
                send(op, rng.choice(("", "x", "\r", "\n", "\r\n", "\0\t", "a\u2028b",
                                     "日", "e\u0301", "🦀", "\u2029", "abc")), pos=pos)
            else:
                send(op, pos=pos)
        send(7)
    return field


def controls(capacity):
    field = Field(capacity)
    send = field.send
    send(1, reject=True)
    send(8)
    for single in (0, 1):
        for raw in (b"\xc0\x80", b"\xed\xa0\x80", b"\xf4\x90\x80\x80", b"x\xff", b"\xe3\x80"):
            send(0, "x", single)
            send(2, a=1)
            send(3, raw, reject=True)
            send(4, raw, reject=True)
            send(0, raw, single, reject=True)
            send(2, a=1, reject=True)
        for width in (0, 1, capacity-1, capacity):
            send(0, "x"*width, single, pos=MAX)
            send(2, a=1)
            send(1, a=MAX, b=1, pos=-1)
            send(4, "x")
            send(5, a=1-single)
            send(2, a=0)
            send(7)
            for op in range(1, 8):
                send(op, reject=True)
            send(8)
        send(0, "z"*capacity, single)
        send(2, a=1)
        send(3, "x", reject=True)
        send(2, a=1)
        send(1, a=3, b=1)
        send(4, "日", reject=True)
        send(2, a=1)
        send(4, "é")
        for op, a, b in ((1, -1, 0), (1, 0, -1), (2, 2, 0), (5, -1, 0), (-1, 0, 0), (10, 0, 0)):
            send(op, a=a, b=b, reject=True)
        for op in (1, 2, 5, 6, 7, 8):
            send(op, "bad", reject=True)
        for size in (-1, 257):
            send(0, "x", single, size=size, reject=True)
    for a, b, size in product(range(7), range(7), range(capacity+1)):
        send(0, "a日bc", 1)
        send(1, a=a, b=b)
        removed = abs(len(b"a\xe6\x97\xa5bc"[:a].decode(errors="ignore").encode()) -
                      len(b"a\xe6\x97\xa5bc"[:b].decode(errors="ignore").encode()))
        send(4, "s"*size, pos=size, reject=6-removed+size > capacity)
    if capacity < 256:
        send(0, "x"*(capacity+1), 1, reject=True)
        send(0, "x", 1)
        send(4, "\r"*256)
        send(5, a=0)
        send(4, "\r\n"*capacity, reject=True)
    send(8)
    return field


def compile_field(src, arch, flags, capacity, source=None):
    code = DRIVER.replace("CAPACITY", str(capacity))
    if source is not None:
        code = code.replace('  include "rune/edit/secure.kn"', source)
    src.write_text(code)
    image = src.with_suffix("."+arch)
    run([ROOT/"kern-cross", "build", src, "--target", arch, "--io", *flags,
         "--include", ROOT, "-o", image], check=True, timeout=30)
    return image


def negative_controls(src):
    field = Field(16)
    field.send(0, "éa", 1, pos=1)
    field.send(2, a=1)
    field.send(2, a=0)
    field.send(5, a=0)
    field.send(3, "z")
    field.send(7)
    source = Path(__file__).with_name("secure.kn").read_text()
    for original, replacement, frame, slot in (
        ("secret_input[i]=0;", "secret_input[i]=1;", 0, 15),
        ("secret_prefix(secret_floor(pos))", "secret_prefix(pos)", 0, 5),
        ("secret_mask=36;", "secret_mask=33;", 3, 11),
        ("a!=b || secret_fresh==1", "a!=b", 4, 2),
        ("secret_live=2;", "secret_live=1;", 5, 1),
    ):
        assert source.count(original) == 1
        image = compile_field(src, "x86_64", [], 16, source.replace(original, replacement))
        try:
            field.replay(image, "x86_64", (), [])
        except AssertionError as exc:
            meta, expected, actual = exc.args[0]
            assert meta[3] == frame and expected[slot] != actual[slot], (frame, slot)
        else:
            raise AssertionError(("undetected field change", replacement))
    print("five incorrect secret field implementations rejected")


def main():
    if not __debug__:
        raise SystemExit("checks require assertions")
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--wasm", action="store_true")
    parser.add_argument("--oracle", type=Path)
    args = parser.parse_args()
    reference = paired()
    reference.compare_rune(args.oracle)
    targets = [(a, p, f) for a, p in TARGETS for f in ([], ["--opt"])]
    if args.wasm:
        targets.append(("wasm32", (), ["--stream"]))
    with TemporaryDirectory() as tmp:
        src = Path(tmp)/"field.kn"
        guide = Path(__file__).with_name("README.md").read_text()
        section = guide.split("## Mask a secret field", 1)[1]
        src.write_text(section.split("```metal\n", 1)[1].split("```", 1)[0])
        for arch, prefix, flags in targets:
            check_example(src, arch, prefix, flags, BULLET*2)
        negative_controls(src)
        for capacity in (16, 256):
            cases = [controls(capacity)]
            if capacity == 256:
                cases.append(reference)
            for arch, prefix, flags in targets:
                image = compile_field(src, arch, flags, capacity)
                for field in cases:
                    field.replay(image, arch, prefix, flags)
                print(arch, *flags, capacity, sum(len(e.events) for e in cases), "synthetic field states")


if __name__ == "__main__":
    main()
