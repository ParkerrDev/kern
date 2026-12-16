"""Differential tests of the native KTB1 reader and KTL1 merge and encoder."""
from binascii import crc32
from pathlib import Path
from random import Random
import struct
import subprocess
import tempfile

from forms.log import MAGIC, Delete, Put, apply, read, record
from forms.storage import decode, encode
from forms.table import Table

ROOT = Path(__file__).resolve().parents[1]
LO, HI = -(1 << 63), (1 << 63) - 1


def build(source, target):
    subprocess.run([ROOT / "kern", "build", source, "--io", "--include", ROOT,
                    "--no-solver", "-o", target], check=True, timeout=10)


def exercise(work):
    path = work / "sample.ktb"
    tool = work / "rows"
    build(ROOT / "forms/native/rows.kn", tool)

    def check(data, log=b"", keys=1, refuse=False):
        path.write_bytes(data)
        actual = subprocess.run([tool, path, "items", str(keys)], input=log,
                                capture_output=True, timeout=10)
        if refuse:
            assert actual.returncode == 2 and not actual.stdout, actual
            return
        base = decode(data)
        rows = apply({"items": base}, read(log).transactions, {"items": keys})["items"].rows
        expected = record(Put("items", keys, row) for row in rows) if rows else b""
        assert (actual.returncode, actual.stdout, actual.stderr) == (0, expected, b""), actual

    rng = Random(29)
    for count in (0, 1, 2, 8, 9, 127, 128, 16384):
        data = encode(Table(("id", "label"), tuple((i, "x") for i in range(count))))
        check(data)
    for _ in range(100):
        def row(i):
            return (i, rng.choice([LO, HI, -1, 0, None, rng.randrange(1 << 62)]),
                    rng.choice(["🐈", "blue", "", None, "line\n", "blue"]),
                    rng.choice([b"\0\xff", b"", None]), rng.choice([0.5, -0., None, float("inf")]))
        data = encode(Table(("id", "num", "name", "data", "area"),
                            tuple(row(i) for i in range(rng.randrange(24)))))
        check(data)
        log = MAGIC
        for i in range(3):
            key = rng.randrange(-8, 20)
            log += record([Put("items", 1, row(key)), Delete("items", (key + 1,)),
                           Put("items", 1, row(key))])
        check(data, log)
    data = encode(Table(("place", "slot", "stock"), (("a", b"x", 7), ("b", b"y", 9))))
    log = MAGIC + record([Delete("items", ("a", b"x"))]) + record([Put("items", 2, ("a", b"", LO))])
    for end in range(len(log) + 1):
        check(data, log[:end], 2)
    check(data, log[:16] + b"\0" + log[17:], 2, True)
    check(data, log, 1, True)
    check(encode(Table(("key",), ((2,), (1,)))), refuse=True)
    check(encode(Table(("key",), ((1.0,),))), refuse=True)
    check(data[:-1] + bytes([data[-1] ^ 1]), refuse=True)
    for bad in (b"\1\x80\0", b"\2\2\xff", b"\2\2\0", b"\2\1", b"\x81\xff", b"\3\0",
                b"\4\0", b"\5\0", b"\6\1", b"\7\0", b"\x08", b"\0\0"):
        body = b"KTB1\1\1\1x" + bad
        broken = body + struct.pack("<I", crc32(body))
        try:
            decode(broken)
        except ValueError:
            check(broken, refuse=True)
        else:
            raise AssertionError(bad)


def encoding(work):
    source = work / "encode.kn"
    source.write_text("""task {
  include "forms/native/log.kn"
  include "forms/native/pack.kn"
  include "forms/native/encode.kn"
  proc main() {
    crc_init();
    let t=load(arg(1,path));
    let start=arena_used;
    let size=read(0,arena,start,len(arena)-start);
    arena_used=start+size;
    if log_check(start,size,1)!=size { return 1; }
    replay(t,put(want,0,"items"),1);
    let at=encode_table(t);
    write(1,arena,at,arena_used-at);
    return 0;
  }
}
""")
    tool = work / "encode"
    build(source, tool)
    path = work / "input.ktb"

    def check(table, changes=()):
        path.write_bytes(encode(table))
        data = MAGIC + record(changes) if changes else MAGIC
        expected = apply({"items": table}, read(data).transactions, {"items": 1})
        actual = subprocess.check_output([tool, path], input=data, timeout=5)
        assert actual == encode(expected["items"]), table.columns

    rng = Random(872)
    columns = ("id", "span", "label", "raw", "value", "empty")
    for count in (0, 1, 7, 8, 9, 127, 128, 129, 16385):
        check(Table(("id", "step"), tuple((i, (i % 13) + HI - 13) for i in range(count))))
    for values in ((LO, HI), (HI, LO), (LO, -1, HI), (HI, 0, LO),
                   (10000, 10002, None, 10003), (1, 1, 1, 1, 0, 0, 0, 0)):
        check(Table(("id", "number"), tuple(enumerate(values))))
    for _ in range(100):
        def row(i):
            return (i, rng.choice([LO, HI, -1, 0, None, rng.randrange(1 << 62)]),
                    rng.choice(["", "🌻", None, "x" * 128, "red", "blue"]),
                    rng.choice([None, b"", b"\0\xff"]), rng.choice([None, -0., 0.5, float("inf")]), None)
        base = Table(columns, tuple(row(i) for i in range(rng.randrange(40))))
        check(base, [Put("items", 1, row(-3)), Delete("items", (1,)), Put("items", 1, row(0))])
    check(Table(("id",), ((1,),)), [Delete("items", (1,))])
    # Past the text forms' row and cell limits both readers still agree.
    for count, width in ((65537, 2), (70001, 5)):
        rows = tuple((i, f"r{i % 97}", None if i % 5 else b"\0", i * 3 - 7, -0.5)[:width] for i in range(count))
        check(Table(("id", "label", "raw", "number", "value")[:width], rows),
              [Put("items", 1, rows[3][:1] + rows[4][1:]), Delete("items", (count - 1,)),
               Put("items", 1, (count + 5,) + rows[0][1:])])


def lookup(work):
    source = work / "select.kn"
    source.write_text('''task {
  include "forms/native/write.kn"
  include "forms/native/keys.kn"
  include "forms/native/row.kn"
  proc main() {
    crc_init();
    let t=load(arg(1,path));
    let valid=log_check(0,0,1);
    if valid!=0 { return 1; }
    replay(t,put(want,0,"items"),1);
    let k=need_int(t,put(want,0,"id"));
    keyed(t,k);
    let r=find_key(t,k,5);
    if r<0 { return 1; }
    let a=col_cells[need_text(t,put(want,0,"color"))]+r;
    tx_begin();
    tx_row(put(want,0,"colors"),2,5);
    tx_text(cv[a],cl[a]);
    let start=tx_finish();
    tx_frame(start,arena_used-start,0);
    write(1,arena,start-12,arena_used-start+12);
    return 0;
  }
}
''')
    tool = work / "select"
    build(source, tool)
    path = work / "colors.ktb"
    path.write_bytes(encode(Table(("id", "color"), ((1, "red"), (5, "green")))))
    assert subprocess.check_output([tool, path], timeout=5) == record([Put("colors", 1, (5, "green"))])


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        exercise(Path(folder))
        lookup(Path(folder))
        encoding(Path(folder))
    print("native forms: KTB1, KTL1, lookup, truncations and malformed input passed")
