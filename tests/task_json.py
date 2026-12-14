#!/usr/bin/env python3
"""Check json, jsonmap and jsonwrite.

A model in this file states the decoder and encoder rules from
native/task/json.md and predicts every record byte, arena byte, cursor,
row count and error number. Python's json module checks the model on
the same inputs: validity, decoded strings and integers, raw values and
the encoder's output. Compiler diagnostics are checked last.
"""

import json
import os
import pathlib
import random
import struct
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
KERN = ROOT / "kern"
BUILD = ROOT / "build" / "json"
SEED = int(os.environ.get("KERN_JSON_SEED", "20261214"))

SCALARS = {"u8": (0, 1), "i8": (1, 1), "u16": (2, 2), "i16": (3, 2),
           "u32": (4, 4), "i32": (5, 4), "u64": (6, 8), "i64": (7, 8)}
LAYOUTS = {
    "Text": [("start", "i64"), ("length", "i64")],
    "Value": [("start", "i64"), ("length", "i64"), ("kind", "u8")],
    "Plain": [("x", "i32"), ("y", "Text")],
    "Point": [("x", "i64"), ("y", "i64")],
    "Span": [("length", "i64"), ("start", "i64")],
    "Inner": [("a", "u8"), ("b", "i8"), ("name", "Text"),
              ("present", "u64")],
    "Row": [("key", "Text"), ("u8f", "u8"), ("i8f", "i8"), ("u16f", "u16"),
            ("i16f", "i16"), ("u32f", "u32"), ("i32f", "i32"),
            ("u64f", "u64"), ("i64f", "i64"), ("name", "Text"),
            ("data", "Value"), ("inner", "Inner"), ("plain", "Plain"),
            ("point", "Point"), ("span", "Span"),
            ("present", "u64")],
}
SOURCE = "\n".join(
    "layout %s { %s }" % (name, ", ".join(f"{f}: {t}" for f, t in fields))
    for name, fields in LAYOUTS.items())
TEXT, RAW, RECORD, PRESENT = 8, 9, 10, 11
SYNTAX, SPACE, RANGE, KIND, SEQUENCE = 22, 28, 34, 74, 84
LIMIT = 2**1024 - 2**970
DEPTH = 127


def shape(name):
    """Size, alignment and (name, kind, offset, type) of each field."""
    end, align, out = 0, 1, []
    for field, typ in LAYOUTS[name]:
        if typ in SCALARS:
            kind, size = SCALARS[typ]
            fal = size
            if field == "present" and typ == "u64":
                kind = PRESENT
        else:
            size, fal, _ = shape(typ)
            kind = {(("start", "i64"), ("length", "i64")): TEXT,
                    (("start", "i64"), ("length", "i64"), ("kind", "u8")): RAW,
                    }.get(tuple(LAYOUTS[typ]), RECORD)
        end = (end + fal - 1) // fal * fal
        out.append((field, kind, end, typ))
        end += size
        align = max(align, fal)
    return (end + align - 1) // align * align, align, out


class Fail(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def utf8_length(s, i):
    """Length of the well-formed UTF-8 sequence at s[i], or 0."""
    c = s[i]
    avail = len(s) - i
    cont = lambda k: avail > k and 0x80 <= s[i + k] <= 0xBF
    if 0xC2 <= c <= 0xDF:
        return 2 if cont(1) else 0
    if 0xE0 <= c <= 0xEF:
        lo = 0xA0 if c == 0xE0 else 0x80
        hi = 0x9F if c == 0xED else 0xBF
        ok = avail >= 3 and lo <= s[i + 1] <= hi and cont(2)
        return 3 if ok else 0
    if 0xF0 <= c <= 0xF4:
        lo = 0x90 if c == 0xF0 else 0x80
        hi = 0x8F if c == 0xF4 else 0xBF
        ok = avail >= 4 and lo <= s[i + 1] <= hi and cont(2) and cont(3)
        return 4 if ok else 0
    return 0


class Model:
    """The decoder rules, one pass over the bytes like the routine."""

    def __init__(self, src, cap):
        self.s, self.i, self.cap = src, 0, cap
        self.arena = bytearray()

    def peek(self):
        return self.s[self.i] if self.i < len(self.s) else -1

    def ws(self):
        while self.peek() in (32, 9, 10, 13):
            self.i += 1

    def expect(self, ok):
        if not ok:
            raise Fail(SYNTAX)

    def hex4(self):
        self.expect(len(self.s) - self.i >= 4)
        digits = self.s[self.i:self.i + 4]
        self.expect(all(chr(d) in "0123456789abcdefABCDEF" for d in digits))
        self.i += 4
        return int(digits, 16)

    def string(self, room=None):
        """Decode a string. room limits the bytes kept, as for the arena."""
        out = bytearray()
        self.i += 1
        while True:
            self.expect(self.i < len(self.s))
            c = self.s[self.i]
            if c == 34:
                self.i += 1
                return bytes(out)
            self.expect(c >= 0x20)
            if c == 92:
                self.expect(len(self.s) - self.i >= 2)
                e = self.s[self.i + 1]
                self.i += 2
                simple = {34: 34, 92: 92, 47: 47, 98: 8, 102: 12, 110: 10,
                          114: 13, 116: 9}
                if e in simple:
                    piece = bytes([simple[e]])
                else:
                    self.expect(e == 117)
                    cp = self.hex4()
                    self.expect(not 0xDC00 <= cp <= 0xDFFF)
                    if 0xD800 <= cp <= 0xDBFF:
                        self.expect(self.s[self.i:self.i + 2] == b"\\u")
                        self.i += 2
                        lo = self.hex4()
                        self.expect(0xDC00 <= lo <= 0xDFFF)
                        cp = 0x10000 + ((cp - 0xD800) << 10) + lo - 0xDC00
                    piece = chr(cp).encode()
            elif c < 0x80:
                piece = bytes([c])
                self.i += 1
            else:
                m = utf8_length(self.s, self.i)
                if not m:
                    raise Fail(SEQUENCE)
                piece = self.s[self.i:self.i + m]
                self.i += m
            if room is not None and len(out) + len(piece) > room:
                raise Fail(SPACE)
            out += piece

    def number(self):
        start = self.i
        neg = self.peek() == 45
        if neg:
            self.i += 1
        c = self.peek()
        if c == 48:
            self.i += 1
        else:
            self.expect(49 <= c <= 57)
            while 48 <= self.peek() <= 57:
                self.i += 1
        integral = True
        if self.peek() == 46:
            integral = False
            self.i += 1
            self.expect(48 <= self.peek() <= 57)
            while 48 <= self.peek() <= 57:
                self.i += 1
        if self.peek() in (101, 69):
            integral = False
            self.i += 1
            if self.peek() in (43, 45):
                self.i += 1
            self.expect(48 <= self.peek() <= 57)
            while 48 <= self.peek() <= 57:
                self.i += 1
        text = self.s[start:self.i]
        if integral:
            value = int(text)
            if -2**63 <= value <= 2**64 - 1 and text != b"-0":
                return value
        if too_large(text.decode()):
            raise Fail(RANGE)
        return None

    def literal(self, word):
        self.expect(self.s[self.i:self.i + len(word)] == word)
        self.i += len(word)

    def skip(self, depth):
        self.ws()
        c = self.peek()
        if c in (123, 91):
            close = 125 if c == 123 else 93
            self.expect(depth < DEPTH)
            self.i += 1
            self.ws()
            if self.peek() == close:
                self.i += 1
                return
            while True:
                if c == 123:
                    self.ws()
                    self.expect(self.peek() == 34)
                    self.string()
                    self.ws()
                    self.expect(self.peek() == 58)
                    self.i += 1
                self.skip(depth + 1)
                self.ws()
                d = self.peek()
                self.i += 1
                if d == close:
                    return
                self.expect(d == 44)
        elif c == 34:
            self.string()
        elif c == 45 or 48 <= c <= 57:
            self.number()
        elif c == 116:
            self.literal(b"true")
        elif c == 102:
            self.literal(b"false")
        elif c == 110:
            self.literal(b"null")
        else:
            raise Fail(SYNTAX)

    def append(self, data):
        if len(data) > self.cap - len(self.arena):
            raise Fail(SPACE)
        at = len(self.arena)
        self.arena += data
        return at


def too_large(text):
    """Whether a valid JSON number rounds to infinity as binary64."""
    mant, _, exp = text.lstrip("-").lower().partition("e")
    whole, _, frac = mant.partition(".")
    digits = whole + frac
    if not digits.strip("0"):
        return False
    e = int(exp or 0) - len(frac)
    if e > 400:
        return True
    if e < -(len(digits) + 400):
        return False
    n = int(digits)
    return n * 10**e >= LIMIT if e >= 0 else n >= LIMIT * 10**-e


def init(name, rec, base):
    for _, kind, off, typ in shape(name)[2]:
        if kind in (TEXT, RAW):
            struct.pack_into("<q", rec, base + off + 8, -1)
        elif kind == RECORD:
            init(typ, rec, base + off)


def fits(typ, value):
    kind, size = SCALARS[typ]
    if kind & 1:
        return -(1 << (8 * size - 1)) <= value < 1 << (8 * size - 1)
    return 0 <= value < 1 << (8 * size)


def store(typ, rec, at, value):
    size = SCALARS[typ][1]
    rec[at:at + size] = (value % (1 << (8 * size))).to_bytes(size, "little")


def member(m, depth, field, rec, base):
    """Decode one member into its field. True when a value was stored."""
    _, kind, off, typ = field
    at = base + off
    m.ws()
    c = m.peek()
    start = m.i
    if kind < 8:
        store(typ, rec, at, 0)
        if c == 45 or 48 <= c <= 57:
            value = m.number()
            if value is not None and fits(typ, value):
                store(typ, rec, at, value)
                return True
            return False
        m.skip(depth)
        return False
    if kind == RECORD:
        size = shape(typ)[0]
        rec[at:at + size] = bytes(size)
        init(typ, rec, at)
        if c != 123:
            m.skip(depth)
            return False
        obj(m, depth, typ, rec, at)
        return True
    struct.pack_into("<qq", rec, at, 0, -1)
    if kind == RAW:
        rec[at + 16] = 0
    if c == 34:
        room = m.cap - len(m.arena)
        text = m.string(room)
        struct.pack_into("<qq", rec, at, m.append(text), len(text))
        if kind == RAW:
            rec[at + 16] = 1
        return True
    m.skip(depth)
    if kind != RAW:
        return False
    if c == 110:
        return True
    data = m.s[start:m.i]
    struct.pack_into("<qq", rec, at, m.append(data), len(data))
    rec[at + 16] = {116: 3, 102: 4, 123: 5, 91: 6}.get(c, 2)
    return True


def obj(m, depth, name, rec, base, first=0):
    fields = shape(name)[2]
    mask = 0
    m.expect(depth < DEPTH)
    m.i += 1
    m.ws()
    if m.peek() == 125:
        m.i += 1
    else:
        while True:
            m.ws()
            m.expect(m.peek() == 34)
            key = m.string()
            m.ws()
            m.expect(m.peek() == 58)
            m.i += 1
            hit = [j for j, f in enumerate(fields)
                   if f[0].encode() == key and f[1] != PRESENT
                   and j >= first]
            if hit:
                j = hit[0]
                if member(m, depth + 1, fields[j], rec, base):
                    mask |= 1 << j
                else:
                    mask &= ~(1 << j)
            else:
                m.skip(depth + 1)
            m.ws()
            d = m.peek()
            m.i += 1
            if d == 125:
                break
            m.expect(d == 44)
    for j, f in enumerate(fields):
        if f[1] == PRESENT:
            struct.pack_into("<Q", rec, base + f[2], mask)
    return mask


def decode(src, cap, rows, members):
    """Return (rows, record bytes, arena) or the error number."""
    size = shape("Row")[0]
    fields = shape("Row")[2]
    out = bytearray()
    m = Model(src, cap)
    try:
        m.ws()
        c = m.peek()
        count = 0
        if not members and c == 123:
            if rows < 1:
                m.skip(0)
            else:
                rec = bytearray(size)
                init("Row", rec, 0)
                obj(m, 0, "Row", rec, 0)
                out += rec
            count = 1
        elif (not members and c == 91) or (members and c == 123):
            close = 93 if c == 91 else 125
            m.i += 1
            m.ws()
            if m.peek() == close:
                m.i += 1
            else:
                while True:
                    count += 1
                    if count > rows:
                        m.ws()
                        if members:
                            m.expect(m.peek() == 34)
                            m.string()
                            m.ws()
                            m.expect(m.peek() == 58)
                            m.i += 1
                        m.skip(1)
                        m.ws()
                        d = m.peek()
                        m.i += 1
                        if d == close:
                            break
                        m.expect(d == 44)
                        continue
                    rec = bytearray(size)
                    init("Row", rec, 0)
                    m.ws()
                    keymask = 0
                    if members:
                        m.expect(m.peek() == 34)
                        text = m.string(cap - len(m.arena))
                        struct.pack_into("<qq", rec, 0, m.append(text), len(text))
                        m.ws()
                        m.expect(m.peek() == 58)
                        m.i += 1
                        m.ws()
                        keymask = 1
                    if m.peek() == 123:
                        mask = obj(m, 1, "Row", rec, 0, keymask) | keymask
                    else:
                        m.skip(1)
                        mask = keymask
                    struct.pack_into("<Q", rec, fields[-1][2], mask)
                    out += rec
                    m.ws()
                    d = m.peek()
                    m.i += 1
                    if d == close:
                        break
                    m.expect(d == 44)
        else:
            m.skip(0)
            m.ws()
            return KIND if m.i == len(src) else SYNTAX
        m.ws()
        m.expect(m.i == len(src))
    except Fail as e:
        return e.code
    return count, bytes(out), bytes(m.arena)


def quote(data):
    """Quote text as serde_json::to_string does, or fail on bad UTF-8."""
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise Fail(SEQUENCE)
    return json.dumps(text, ensure_ascii=False).encode()


def raw_ok(data, kind):
    first = data[:1]
    want = {2: b"-0123456789", 5: b"{", 6: b"["}[kind]
    if not first or first not in [bytes([b]) for b in want]:
        return False
    m = Model(data, 0)
    try:
        m.skip(0)
    except Fail:
        return False
    return m.i == len(data)


def encode(name, rec, base, arena):
    fields = shape(name)[2]
    present = [f for f in fields if f[1] == PRESENT]
    mask = (struct.unpack_from("<Q", rec, base + present[0][2])[0]
            if present else (1 << 64) - 1)
    parts = []
    for j, (field, kind, off, typ) in enumerate(fields):
        if kind == PRESENT or not mask >> j & 1:
            continue
        at = base + off
        key = b'"' + field.encode() + b'":'
        if kind < 8:
            size = SCALARS[typ][1]
            value = int.from_bytes(rec[at:at + size], "little",
                                   signed=bool(kind & 1))
            parts.append(key + str(value).encode())
            continue
        if kind == RECORD:
            parts.append(key + encode(typ, rec, at, arena))
            continue
        start, length = struct.unpack_from("<qq", rec, at)
        rk = rec[at + 16] if kind == RAW else 1
        if length == -1 or rk == 0:
            parts.append(key + b"null")
            continue
        if rk in (3, 4):
            parts.append(key + (b"true" if rk == 3 else b"false"))
            continue
        if start < 0 or length < 0 or start + length > len(arena):
            raise Fail(SYNTAX)
        data = arena[start:start + length]
        if rk == 1:
            parts.append(key + quote(data))
        elif rk in (2, 5, 6):
            if not raw_ok(data, rk):
                raise Fail(SYNTAX)
            parts.append(key + data)
        else:
            raise Fail(SYNTAX)
    return b"{" + b",".join(parts) + b"}"


def write(rec, row, arena, cap):
    size = shape("Row")[0]
    try:
        out = encode("Row", rec, row * size, arena)
    except Fail as e:
        return -e.code
    return out if len(out) <= cap else -SPACE


DECODER = SOURCE + """
task {
  buf data[%(data)d];
  buf text[%(text)d];
  buf out[%(out)d];
  words cursor[1];
  buf rows: Row[%(rows)d];

  proc decode(at, n) {
    try let k = %(op)s(rows, text, cursor, data, at, n) else { return 0 - errno(); }
    return k;
  }
  proc encode(r) {
    try let e = jsonwrite(out, 0, rows, r, text) else { return 0 - errno(); }
    return e;
  }
  proc main() {
    var filled = 0;
    var n = read(0, data, 0, len(data));
    while n > 0 {
      filled = filled + n;
      n = read(0, data, filled, len(data) - filled);
    }
    var at = 0;
    while at < filled {
      let end = findbyte(data, at, filled - at, 10);
      cursor[0] = 0;
      let k = decode(at, end - at);
      byte(1, 82);
      number(1, k);
      byte(1, 10);
      if k >= 0 {
        var kept = k;
        if kept > len(rows) {
          kept = len(rows);
        }
        number(1, cursor[0]);
        byte(1, 10);
        write(1, rows, 0, kept * Row.size);
        write(1, text, 0, cursor[0]);
        var r = 0;
        while r < kept {
          let e = encode(r);
          number(1, e);
          byte(1, 10);
          if e > 0 {
            write(1, out, 0, e);
          }
          r = r + 1;
        }
      }
      at = end + 1;
    }
    return 0;
  }
}
"""

ENCODER = SOURCE + """
task {
  buf rec: Row[1];
  buf text[%(text)d];
  buf out[%(out)d];
  proc encode() {
    try let e = jsonwrite(out, 0, rec, 0, text) else { return 0 - errno(); }
    return e;
  }
  proc main() {
    var got = 0;
    var n = read(0, rec, 0, Row.size);
    while n > 0 {
      got = got + n;
      n = read(0, rec, got, Row.size - got);
    }
    var t = 0;
    n = read(0, text, 0, len(text));
    while n > 0 {
      t = t + n;
      n = read(0, text, t, len(text) - t);
    }
    let e = encode();
    number(1, e);
    byte(1, 10);
    if e > 0 {
      write(1, out, 0, e);
    }
    return 0;
  }
}
"""


def build(name, source):
    BUILD.mkdir(parents=True, exist_ok=True)
    path = BUILD / f"{name}.kn"
    path.write_text(source)
    exe = BUILD / name
    subprocess.run([str(KERN), "build", str(path), "--io", "-o", str(exe)],
                   check=True)
    return exe


INTS = [0, 1, -1, 7, 127, 128, -128, -129, 255, 256, 32767, 32768, -32768,
        -32769, 65535, 65536, 2**31 - 1, 2**31, -2**31, -2**31 - 1,
        2**32 - 1, 2**32, 2**63 - 1, 2**63, -2**63, -2**63 - 1, 2**64 - 1,
        2**64, 10**30, -10**30]
FLOATS = ["-0", "0.0", "1.5", "1e2", "1E+2", "-2e-3", "0e0", "-0.0",
          "12345678901234567890.5"]
KEYS = [f for f, _ in LAYOUTS["Row"] if f != "present"]
WORDS = ["", "a", "plain text", "caf\u00e9", "\u65e5\u672c", "\U0001f600",
         "quote \" and \\ slash /", "tab\tline\nfeed\r", "\x00\x01\x1f\x7f",
         "\u2028\u2029", "\ufeff", "\U0010ffff"]


def text_token(rng, word):
    """Spell a string with a random mix of escapes."""
    out = ['"']
    for ch in word:
        cp = ord(ch)
        pick = rng.random()
        if ch in '"\\' or cp < 0x20:
            short = {'"': '\\"', "\\": "\\\\", "\b": "\\b", "\f": "\\f",
                     "\n": "\\n", "\r": "\\r", "\t": "\\t"}
            out.append(short.get(ch) if ch in short and pick < 0.5
                       else "\\u%04x" % cp)
        elif pick < 0.2 and cp < 0x10000:
            out.append("\\u%04X" % cp)
        elif pick < 0.3 and cp >= 0x10000:
            v = cp - 0x10000
            out.append("\\u%04x\\u%04x" % (0xD800 + (v >> 10),
                                           0xDC00 + (v & 0x3FF)))
        elif pick < 0.35 and ch == "/":
            out.append("\\/")
        else:
            out.append(ch)
    out.append('"')
    return "".join(out)


def space(rng):
    return rng.choice(["", "", "", " ", "\t", "\r", "  "])


def value(rng, depth=0):
    pick = rng.random()
    if pick < 0.3:
        return str(rng.choice(INTS))
    if pick < 0.4:
        return rng.choice(FLOATS)
    if pick < 0.6:
        word = rng.choice(WORDS) + rng.choice(WORDS)
        return text_token(rng, word)
    if pick < 0.7:
        return rng.choice(["true", "false", "null"])
    if depth > 3:
        return "0"
    if pick < 0.85:
        items = [value(rng, depth + 1) for _ in range(rng.randrange(4))]
        sep = space(rng) + "," + space(rng)
        return "[" + space(rng) + sep.join(items) + space(rng) + "]"
    return obj_text(rng, depth + 1)


def key_token(rng, key):
    if rng.random() < 0.15 and key:
        return text_token(rng, key) if rng.random() < 0.5 else (
            '"' + key[:-1] + "\\u%04x" % ord(key[-1]) + '"')
    return '"' + key + '"'


def obj_text(rng, depth=0):
    count = rng.randrange(7)
    members = []
    for _ in range(count):
        key = rng.choice(KEYS + ["zz", "present", "Name", "a", "b", "x", "y"])
        if key in ("inner", "plain", "point", "span") and rng.random() < 0.7:
            inner = {"inner": ["a", "b", "name", "zz"],
                     "plain": ["x", "y", "zz"], "point": ["x", "y", "zz"],
                     "span": ["start", "length", "zz"]}[key]
            parts = [key_token(rng, k) + ":" + value(rng, depth + 1)
                     for k in rng.sample(inner, rng.randrange(len(inner)))]
            val = "{" + ",".join(parts) + "}"
        else:
            val = value(rng, depth + 1)
        members.append(space(rng) + key_token(rng, key) + space(rng) + ":"
                       + space(rng) + val + space(rng))
    return "{" + ",".join(members) + "}"


def document(rng, members):
    pick = rng.random()
    if members:
        if pick < 0.8:
            parts = [key_token(rng, rng.choice(KEYS + ["k", "\u00e9"]))
                     + ":" + (obj_text(rng) if rng.random() < 0.8
                              else value(rng))
                     for _ in range(rng.randrange(4))]
            return "{" + ",".join(parts) + "}"
        return value(rng)
    if pick < 0.6:
        return obj_text(rng)
    if pick < 0.85:
        items = [obj_text(rng) if rng.random() < 0.85 else value(rng)
                 for _ in range(rng.randrange(5))]
        return space(rng) + "[" + ",".join(items) + "]" + space(rng)
    return value(rng)


def mutate(rng, line):
    data = bytearray(line)
    for _ in range(rng.randrange(1, 4)):
        alphabet = b'{}[]:,"\\u0123456789abcdefE.-+ \t\xc3\xa9\xff\x80\xed\xa0\x01'
        where = rng.randrange(len(data) + 1)
        pick = rng.random()
        if pick < 0.4 and data:
            del data[min(where, len(data) - 1)]
        elif pick < 0.8:
            data.insert(where, rng.choice(alphabet))
        elif data:
            data[min(where, len(data) - 1)] = rng.choice(alphabet)
    return bytes(data).replace(b"\n", b" ")


FIXED = [
    b"", b" ", b"{}", b"[]", b"[{}]", b"{} ", b" {}\r\n", b"{}x", b"{},",
    b"null", b"0", b'"s"', b"true", b"[1]", b"[{},1,{}]", b"{\"u8f\":1,}",
    b"{\"u8f\" 1}", b"{u8f:1}", b"{'u8f':1}", b"{\"u8f\":01}",
    b"{\"u8f\":1.}", b"{\"u8f\":.5}", b"{\"u8f\":-}", b"{\"u8f\":+1}",
    b"{\"u8f\":1e}", b"{\"u8f\":NaN}", b"{\"u8f\":Infinity}",
    b"{\"name\":\"\\ud800\"}", b"{\"name\":\"\\udc00\"}",
    b"{\"name\":\"\\ud800\\u0041\"}", b"{\"name\":\"\\ud83d\\ude00\"}",
    b"{\"name\":\"\\x\"}", b"{\"name\":\"\\u12\"}", b"{\"name\":\"\t\"}",
    b"{\"name\":\"\xc3\"}", b"{\"name\":\"\xe0\x80\x80\"}",
    b"{\"name\":\"\xed\xa0\x80\"}", b"{\"name\":\"\xf4\x90\x80\x80\"}",
    b"{\"name\":\"\xc0\xaf\"}", b"{\"name\":\"\xff\"}", b"{\xff:1}",
    b"{\"zz\":\"\xff\"}", b"\xef\xbb\xbf{}", b"{\"name\":\"a\"",
    b"{\"u8f\":1,\"u8f\":\"x\"}", b"{\"name\":\"a\",\"name\":\"bc\"}",
    b"{\"inner\":{\"a\":1},\"inner\":null}", b"{\"data\":null}",
    b"{\"data\":[1, 2 ,{\"a\" : null}]}", b"{\"data\":-0.5e+3}",
    b"{\"data\":true}", b"{\"data\":false}", b"{\"data\":\"\\u00e9\"}",
    b"{\"present\":7}", b"{\"u64f\":18446744073709551615}",
    b"{\"u64f\":18446744073709551616}", b"{\"i64f\":-9223372036854775808}",
    b"{\"i64f\":-9223372036854775809}", b"{\"i64f\":-0}",
    b"{\"i8f\":-128,\"u8f\":255,\"i16f\":-32768,\"u16f\":65535}",
    b"{\"i32f\":2147483648,\"u32f\":-1}",
    b"[" * 127 + b"]" * 127, b"[" * 128 + b"]" * 128,
    b"{\"data\":" + b"[" * 126 + b"]" * 126 + b"}",
    b"{\"data\":" + b"[" * 127 + b"]" * 127 + b"}",
    b"{\"zz\":" + b"{\"a\":" * 126 + b"1" + b"}" * 126 + b"}",
    b"{\"zz\":" + b"{\"a\":" * 127 + b"1" + b"}" * 127 + b"}",
    b"{\"data\":1e309}", b"{\"data\":-1e309}", b"{\"data\":1e308}",
    b"{\"data\":1e-400}", b"{\"data\":0.0001e312}", b"{\"zz\":[2e308]}",
    b"{\"data\":1.7976931348623157e308}", b"{\"data\":1.7976931348623158e308}",
    b"{\"data\":1.7976931348623159e308}", b"{\"u64f\":1e99999999999999999999}",
    b"{\"data\":0.00e999}", b"{\"data\":" + str(LIMIT).encode() + b"}",
    b"{\"data\":" + str(LIMIT - 1).encode() + b".99}",
    b"{\"data\":-" + str(LIMIT).encode() + b".0}",
    b"{\"data\":0." + str(LIMIT).encode() + b"e309}",
    b"{\"data\":0.0" + str(LIMIT).encode() + b"1e310}",
    b"{\"data\":" + b"9" * 400 + b"}",
]


def cases(members):
    rng = random.Random(SEED + members)
    out = list(FIXED)
    for _ in range(1500):
        out.append(document(rng, members).encode())
    for _ in range(1500):
        out.append(mutate(rng, document(rng, members).encode()))
    return [c for c in out if b"\n" not in c]


class Obj(list):
    """A JSON object as Python's parser saw it: members in order."""


class Num(int):
    """A JSON integer that keeps its spelling, since -0 is not integral."""

    def __new__(cls, text):
        self = super().__new__(cls, int(text))
        self.text = text
        return self


BAD = object()


def constant(name):
    raise ValueError(name)


def real(text):
    value = float(text)
    if value in (float("inf"), float("-inf")):
        raise ValueError(text)
    return value


def whole(text):
    """serde_json reads integers beyond u64 and i64 as floats."""
    return Num(text) if -2**63 <= int(text) < 2**64 else real(text)


def load(text):
    return json.loads(text, parse_constant=constant, parse_int=whole,
                      parse_float=real, object_pairs_hook=Obj)


def python_view(line):
    """json.loads with RFC rules, or BAD when Python rejects the line."""
    try:
        result = load(line.decode("utf-8"))
        for piece in strings(result):
            piece.encode("utf-8")
    except (ValueError, UnicodeError, RecursionError):
        return BAD
    return result


def strings(v):
    """Every key and string, including those a later duplicate replaces."""
    if isinstance(v, Obj):
        for k, x in v:
            yield k
            yield from strings(x)
    elif isinstance(v, list):
        for x in v:
            yield from strings(x)
    elif isinstance(v, str):
        yield v


def plain(v):
    if isinstance(v, Obj):
        return {k: plain(x) for k, x in v}
    if isinstance(v, list):
        return [plain(x) for x in v]
    if type(v) is Num:
        return int(v)
    return v


def depth_of(v):
    if isinstance(v, Obj):
        return 1 + max([depth_of(x) for _, x in v], default=0)
    if isinstance(v, list):
        return 1 + max([depth_of(x) for x in v], default=0)
    return 0


def expect_field(kind, typ, v):
    """(stored, meaning) for one member by the decoder's rules."""
    if kind < 8:
        ok = type(v) is Num and v.text != "-0" and fits(typ, int(v))
        return (True, int(v)) if ok else (False, None)
    if kind == TEXT:
        return (True, v) if isinstance(v, str) else (False, None)
    if kind == RAW:
        return True, plain(v)
    if isinstance(v, Obj):
        return True, expect_record(typ, v)
    return False, None


def expect_record(name, pairs, key=None):
    fields = shape(name)[2]
    masked = any(f[1] == PRESENT for f in fields)
    got = {}
    for k, v in pairs:
        hit = [f for f in fields if f[0] == k and f[1] != PRESENT
               and (key is None or f is not fields[0])]
        if hit:
            _, kind, _, typ = hit[0]
            stored, meaning = expect_field(kind, typ, v)
            if stored:
                got[k] = meaning
            else:
                got.pop(k, None)
    if key is not None:
        got[fields[0][0]] = key
    if masked:
        return got
    full = {}
    for field, kind, _, typ in fields:
        if field in got:
            full[field] = got[field]
        elif kind < 8:
            full[field] = 0
        elif kind == RECORD:
            full[field] = expect_record(typ, [])
        else:
            full[field] = None
    return full


def meaning(name, rec, base, arena):
    """What a decoded record says, read back from its bytes."""
    fields = shape(name)[2]
    present = [f for f in fields if f[1] == PRESENT]
    mask = (struct.unpack_from("<Q", rec, base + present[0][2])[0]
            if present else (1 << 64) - 1)
    out = {}
    for j, (field, kind, off, typ) in enumerate(fields):
        if kind == PRESENT or not mask >> j & 1:
            continue
        at = base + off
        if kind < 8:
            size = SCALARS[typ][1]
            out[field] = int.from_bytes(rec[at:at + size], "little",
                                        signed=bool(kind & 1))
        elif kind == RECORD:
            out[field] = meaning(typ, rec, at, arena)
        else:
            start, length = struct.unpack_from("<qq", rec, at)
            rk = rec[at + 16] if kind == RAW else 1
            data = arena[start:start + length]
            if length == -1 or rk == 0:
                out[field] = None
            elif rk == 1:
                out[field] = data.decode("utf-8")
            elif rk in (3, 4):
                out[field] = rk == 3
            else:
                out[field] = plain(load(data))
    return out


FAILURES = []


def check(name, got, want):
    if got != want:
        FAILURES.append(name)
        if len(FAILURES) <= 12:
            print(f"FAIL {name}\n  got  {got!r:.400}\n  want {want!r:.400}")


def run_decoder(exe, lines, rows):
    size = shape("Row")[0]
    data = b"".join(line + b"\n" for line in lines)
    out = subprocess.run([str(exe)], input=data, capture_output=True,
                         check=True).stdout
    pos = 0

    def take(n=None):
        nonlocal pos
        end = out.index(b"\n", pos) if n is None else pos + n
        piece = out[pos:end]
        pos = end + (1 if n is None else 0)
        return piece

    results = []
    for _ in lines:
        head = take()
        assert head[:1] == b"R", head
        k = int(head[1:])
        if k < 0:
            results.append(-k)
            continue
        cursor = int(take())
        kept = min(k, rows)
        recs = take(kept * size)
        arena = take(cursor)
        writes = []
        for _ in range(kept):
            e = int(take())
            writes.append(take(e) if e > 0 else e)
        results.append((k, recs, arena, writes))
    assert pos == len(out), (pos, len(out))
    return results


def cross(line, want, members, capacity):
    """Hold the model to Python's reading of the same line."""
    view = python_view(line)
    if isinstance(want, int):
        if want == KIND:
            whole = isinstance(view, Obj) or (
                not members and isinstance(view, list))
            check(f"kind {line[:60]!r}", view is not BAD and not whole, True)
        elif want != SPACE:
            check(f"invalid {line[:60]!r}",
                  view is BAD or depth_of(view) > DEPTH, True)
        return
    check(f"valid {line[:60]!r}", view is not BAD, True)
    if view is BAD:
        return
    k, recs, arena = want
    if members:
        rows = [expect_record("Row", v if isinstance(v, Obj) else [], key)
                for key, v in view]
    elif isinstance(view, Obj):
        rows = [expect_record("Row", view)]
    else:
        rows = [expect_record("Row", v if isinstance(v, Obj) else [])
                for v in view]
    size = shape("Row")[0]
    kept = len(recs) // size
    check(f"count {line[:60]!r}", k, len(rows))
    got = [meaning("Row", recs, r * size, arena) for r in range(kept)]
    check(f"meaning {line[:60]!r}", got,
          [plain_rows(r) for r in rows[:capacity]])
    for r in range(kept):
        text = write(recs, r, arena, 1 << 20)
        check(f"encoded {line[:60]!r}", plain(load(text)), got[r])


def plain_rows(row):
    return {k: plain(v) if not isinstance(v, dict) else plain_rows(v)
            for k, v in row.items()}


def decoder_cases(name, op, rows, cap, out, members, lines, compare):
    exe = build(name, DECODER % {"data": 1 << 22, "text": cap, "out": out,
                                 "rows": rows, "op": op})
    results = run_decoder(exe, lines, rows)
    counts = {}
    for line, got in zip(lines, results):
        want = decode(line, cap, rows, members)
        if isinstance(want, int):
            counts[want] = counts.get(want, 0) + 1
            check(f"{name} {line[:60]!r}", got, want)
        else:
            counts[0] = counts.get(0, 0) + 1
            k, recs, arena = want
            kept = len(recs) // shape("Row")[0]
            writes = [write(recs, r, arena, out) for r in range(kept)]
            check(f"{name} {line[:60]!r}", got, (k, recs, arena, writes))
        if compare:
            cross(line, want, members, rows)
    return counts


def random_record(rng, cap):
    """A record with random fields and spans into a random arena."""
    size, _, fields = shape("Row")
    rec = bytearray(rng.randbytes(size))
    pieces = [b"", b"plain", "café 日".encode(), b"\x00\x1f\"\\\x7f",
              b"\xff", b"\xc3", b"\xed\xa0\x80", b"12", b"-0.5e3", b"01",
              b"[1,{\"a\":[]}]", b"{\"k\":true}", b"[", b"{}x", b"\xf0\x9f\x98\x80"]
    arena = bytearray()
    spans = []
    for piece in pieces:
        spans.append((len(arena), len(piece)))
        arena += piece
    arena += bytes(cap - len(arena))

    def fill(name, base):
        for field, kind, off, typ in shape(name)[2]:
            at = base + off
            if kind == RECORD:
                fill(typ, at)
            elif kind in (TEXT, RAW):
                pick = rng.random()
                start, length = rng.choice(spans)
                if pick < 0.1:
                    start, length = 0, -1
                elif pick < 0.13:
                    start, length = rng.choice([(-1, 0), (cap, 1), (0, cap + 1),
                                                (2**62, 2**62)])
                struct.pack_into("<qq", rec, at, start, length)
                if kind == RAW:
                    rec[at + 16] = rng.choice([0, 1, 1, 2, 2, 3, 4, 5, 6, 7])
            elif kind == PRESENT:
                struct.pack_into("<Q", rec, at, rng.getrandbits(64)
                                 & rng.choice([0, (1 << 64) - 1,
                                               rng.getrandbits(64)]))
    fill("Row", 0)
    return bytes(rec), bytes(arena)


def encoder_cases(count):
    cap = 256
    exe = build("encode", ENCODER % {"text": cap, "out": 1 << 16})
    rng = random.Random(SEED + 7)
    codes = {}
    for i in range(count):
        rec, arena = random_record(rng, cap)
        got = subprocess.run([str(exe)], input=rec + arena,
                             capture_output=True, check=True).stdout
        head, _, rest = got.partition(b"\n")
        e = int(head)
        result = rest if e > 0 else e
        want = write(rec, 0, arena, 1 << 16)
        codes[want if isinstance(want, int) else 0] = codes.get(
            want if isinstance(want, int) else 0, 0) + 1
        check(f"encode {i}", result, want)
        if not isinstance(want, int):
            check(f"encode parses {i}", json.loads(want) is not None, True)
    return codes


def diagnostic(name, body, code, *flags, cross=False):
    BUILD.mkdir(parents=True, exist_ok=True)
    path = BUILD / f"{name}.kn"
    path.write_text(SOURCE + "\n" + body)
    compiler = ROOT / ("kern-cross" if cross else "kern")
    if cross and not compiler.exists():
        print(f"skip {name}: build kern-cross first")
        return
    command = [str(compiler), "--json", "build", str(path), "--io", *flags,
               "-o", str(BUILD / name)]
    r = subprocess.run(command, capture_output=True, text=True)
    found = f'"code":"{code}"' in r.stderr if code else r.returncode == 0
    check(f"diagnostic {name}", (found, r.stderr[:300] if not found else ""),
          (True, ""))


WRAP = """task {
  buf a[64];
  buf b[64];
  words w[1];
  buf r: Row[1];
  buf p: Plain[1];
  proc main() {
    number(1, len(p) + len(w));
    %s
    return 0;
  }
}
"""


def keyword_fields():
    source = """layout Metric { bytes: u32, in: u32, read: u32 }
task {
  buf line[128];
  buf arena[128];
  words cursor[1];
  buf rows: Metric[1];
  proc main() {
    let n = read(0, line, 0, len(line));
    try let k = json(rows, arena, cursor, line, 0, n) else { return 1; }
    rows[0].bytes = rows[0].bytes + rows[0].in + rows[0].read;
    try let e = jsonwrite(line, 0, rows, 0, arena) else { return 2; }
    write(1, line, 0, e);
    return k - 1;
  }
}
"""
    exe = build("keywords", source)
    got = subprocess.run([str(exe)], input=b'{"in":2,"read":4,"bytes":1}',
                         capture_output=True, check=True)
    check("keyword fields", got.stdout, b'{"bytes":7,"in":2,"read":4}')
    diagnostic("duplicate keyword", source.replace("in:", "bytes:"), "E15")
    diagnostic("operator field", source.replace("in:", "==:"), "E03")


def diagnostics():
    ok = "try let k = json(r, a, w, b, 0, 2) else { return 1; } number(1, k);"
    diagnostic("plain", WRAP % ok, None)
    diagnostic("rows bytes", WRAP % ok.replace("json(r,", "json(a,"), "E74")
    diagnostic("same text", WRAP % ok.replace("b, 0", "a, 0"), "E74")
    write_same = ("try let e = jsonwrite(a, 0, r, 0, a) else { return 1; }"
                  " number(1, e);")
    diagnostic("same output", WRAP % write_same, "E74")
    members = ok.replace("json(r,", "jsonmap(p,")
    diagnostic("map key", WRAP % members, "E26")
    diagnostic("map row", WRAP % ok.replace("json(", "jsonmap("), None)
    diagnostic("outside try", WRAP % "let k = json(r, a, w, b, 0, 2); number(1, k);",
               "E71")
    diagnostic("no binding", WRAP % "try json(r, a, w, b, 0, 2) else { return 1; }",
               "E78")
    diagnostic("arm", WRAP % ok, "E09", "--target", "aarch64", cross=True)


def example():
    exe = BUILD / "jsonl"
    subprocess.run([str(KERN), "build", str(ROOT / "examples" / "jsonl.kn"),
                    "--io", "-o", str(exe)], check=True)
    lines = (b'{"kind":"usage","model":"m1","tokens":12,"id":7}\n'
             b'{"kind":"text","model":"m1"}\n{"tokens":5,"kind":"usage"}\n'
             b'{"kind":"usage","tokens":-1}')
    r = subprocess.run([str(exe)], input=lines, capture_output=True)
    check("example", (r.returncode, r.stdout),
          (0, b'{"kind":"usage","model":"m1","tokens":12}\n'
              b'{"kind":"usage","tokens":5}\n{"kind":"usage"}\n'))
    for data, err in [(b'{"kind":"usage"}\n{"kind":\n', b"2 22\n"),
                      (b"[]\n7", b"2 74\n")]:
        r = subprocess.run([str(exe)], input=data, capture_output=True)
        check("example error", (r.returncode, r.stderr), (1, err))


def main():
    subprocess.run(["make", "-s", "kern"], cwd=ROOT, check=True)
    for members in (False, True):
        op = "jsonmap" if members else "json"
        lines = cases(members)
        wide = decoder_cases(op, op, 4, 1 << 16, 1 << 16, members, lines, True)
        tight = decoder_cases(op + "-tight", op, 2, 40, 48, members, lines,
                              True)
        print(f"{op}: {len(lines)} lines, results {sorted(wide.items())}, "
              f"tight {sorted(tight.items())}")
    print(f"jsonwrite: results {sorted(encoder_cases(400).items())}")
    keyword_fields()
    diagnostics()
    example()
    if FAILURES:
        sys.exit(f"{len(FAILURES)} JSON checks failed")
    print("JSON operations passed")


if __name__ == "__main__":
    main()
