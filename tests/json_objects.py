"""Independent oracle for compact JSON, sorted output and array selection."""
from pathlib import Path
import json
import random
import struct
import subprocess
import tempfile

from call_registers import replay_model
from json_spans import ROOT, TASK, invalid, packet, valid

WRITER = """task {
  buf data[8192];
  buf out[8209];
  words work[2048];
  buf header[8];
  proc parse(){
    let at=bitcast_i64(load64(data,0));
    let start=bitcast_i64(load64(data,8));
    let n=bitcast_i64(load64(data,16));
    try let end=jsonwrite(out,at,work,data,start,nMODE) else { return 0-errno(); }
    return end-at;
  }
  proc main(){
    var n=0;
    while true {
      let got=read(0,data,n,len(data)-n);
      if got==0 { return n; }
      n=n+got;
      if n==len(data) {
        let count=parse();
        store64(header,0,bitcast_u64(count));
        write(1,header,0,8);
        if count>0 { write(1,out,bitcast_i64(load64(data,0)),count); }
        n=0;
      }
    }
    return 0;
  }
}"""


def encode(value, ordered=False):
    return json.dumps(value, ensure_ascii=False, sort_keys=ordered, separators=(",", ":")).encode().replace(
        b'\x7f', b'\\u007f')


def compact(raw, ordered):
    # Keep the spelling of numbers by parsing them to a tagged tuple.
    def render(x):
        if isinstance(x, tuple):
            return x[0].encode()
        if isinstance(x, list):
            return b'[' + b','.join(map(render, x)) + b']'
        if isinstance(x, dict):
            keys = sorted(x) if ordered else x
            return b'{' + b','.join(encode(k) + b':' + render(x[k]) for k in keys) + b'}'
        return encode(x)

    def token(s):
        return (s,)

    return render(json.loads(raw, parse_int=token, parse_float=token))


def objects():
    yield from (payload for _, payload in valid())
    yield b'{"a":"zzz","b":[1,2],"c":true,"a":{},"b":7,"a":null,"c":"xyz"}'
    yield b'{"":0,"\\u0000":3,"\\u007f":2,"\\n":23,"\\t":17,"\\/":5,"/":1}'
    yield b'{"value":1.2000,"x":2.300e+004,"arr":[-0,-0.5,1.0000e-40]}'
    yield b'{"x":"a\\u0001\\t\\n\\r\\f\\b\\/\\u005c\\u0022\\u007f"}'
    yield b'{"a":' * 127 + b'42' + b'}' * 127
    for n in range(65):
        yield b'{"k":"' + b'a' * n + b'\x7f\\u0000\\u00f6zzzzzzzzzzzzzzzzzzzzzzzz"}'
    rng = random.Random(896)
    names = ["", "😀", 'a"', "\t", "a", "\x7f", "ϵ", "é", "e", "\r", "Z", "a\0", "\\", "aa", "a'"]
    names.extend(f'k{i:03d}z' for i in range(251))
    for n in (1, 2, 3, 7, 15, 16, 17, 18, 31, 32, 33, 63, 64, 65, 127, 128, 129, 170):
        for _ in range(6):
            keys = names[:n] + rng.choices(names[:n], k=min(24, 2*n))
            rng.shuffle(keys)
            pairs = []
            for i, key in enumerate(keys):
                k = json.dumps(key, ensure_ascii=rng.choice([True, False]))
                val = rng.choice([i, True, None, "γ" * (i % 7), {"b": [i], "a": "x"}])
                pairs.append(k + ": " + json.dumps(val, ensure_ascii=False))
            raw = ("{" + ",".join(pairs) + "}").encode()
            assert len(raw) < 8100
            yield raw
    wide = dict(reversed([(str(i), i) for i in range(42)]))
    yield json.dumps({**wide, "x": [wide, {"x": wide}], "end": 0}).encode()


def verify(exe, runner, rows, label):
    stream, expected = bytearray(), bytearray()
    for number, (pkt, value) in enumerate(rows, 1):
        stream.extend(pkt)
        if isinstance(value, int):
            expected.extend(struct.pack("<q", -value))
        else:
            expected.extend(struct.pack("<q", len(value)) + value)
    result = subprocess.run([*runner, exe], input=stream, timeout=20, capture_output=True, check=True)
    if result.stdout != expected or result.stderr:
        i = next((i for i, (a, b) in enumerate(zip(result.stdout, expected)) if a != b),
                 min(len(result.stdout), len(expected)))
        raise AssertionError((label, i, result.stdout[i:i+50], expected[i:i+50], result.stderr[:100]))
    print(number, label, "checked", runner, flush=True)


def writes(mode):
    for i, raw in enumerate(objects()):
        start = 8192 - len(raw) if i % 2 else 24 + i % 17
        end = compact(raw, bool(mode & 2)) + (b'\n' if mode & 1 else b'')
        yield packet(b'', raw, start, size=i % 17), end
    for key, raw, err in invalid():
        if key == b"id" and not (mode & 1 and raw == b''):
            yield packet(b'', raw, 8192-len(raw), size=3), err
    for at, value in ((-1, 22), (8210, 22), (8209, 28), (8208, 28), (8207, 28)):
        yield packet(b'', b'"x"', 8189, size=at), value
    for start, n in ((-1, 1), (24, -1), (8193, 0), (8192, 1), (64, 2**63-1)):
        yield packet(b'', b'', start, size=0, n=n), 22
    for raw in (b'"\\u0000"', b'"\x7f"', b'123', b'{"a":1}'):
        target = compact(raw, False) + (b'\n' if mode & 1 else b'')
        for d in (0, 1):
            yield packet(b'', raw, 8192-len(raw), size=8209-len(target)+d), 28 if d else target
    if mode & 1:
        for val in (b'', b'0\r\n2\n', b'false\ntrue', b'null\n{}', b' [2] \n 3 '):
            want = b''.join(compact(line, False)+b'\n' for line in val.splitlines())
            yield packet(b'', val, 64), want
        for val in (b'\n', b'false\n\n', b'[\n1]', b'{"x":\n0}', b'0\n{'):
            yield packet(b'', val, 64), 22
    else:
        yield packet(b'', b'[\n1]', 64), b'[1]'


def array_rows():
    for n in range(18):
        rows = [json.dumps({"v": i, "s": "a"}).encode() for i in range(n)]
        raw = b' [\n' + b', \n'.join(rows) + b'\n] '
        yield raw, rows if n <= 16 else 28
    for raw in (b'', b'{}', b'[1,]', b'1', b'[,0]', b'[0][1]', b'[]0', b'["x" 1]', b'['*128+b']'*128):
        yield raw, 22
    yield b'['*127+b']'*127, [b'['*126+b']'*126]


def arrays(exe, runner):
    stream, expected = bytearray(), bytearray()
    for index, (raw, rows) in enumerate(array_rows(), 1):
        start = 8192-len(raw)
        stream.extend(packet(b".", raw, start))
        if isinstance(rows, int):
            expected.extend(struct.pack("<q", -rows))
            continue
        expected.extend(struct.pack("<q", len(rows)))
        at = 1
        for row in rows:
            at = raw.index(row, at)
            expected.extend(struct.pack("<qq", start+at, len(row)))
            at += len(row)
    result = subprocess.run([*runner, exe], input=stream, timeout=10, capture_output=True, check=True)
    assert result.stdout == expected and not result.stderr
    print(index, "array selections checked", runner)


def limited():
    # Exactly two words per distinct key. There is no room to stage
    # the surviving fields or to use the sorting work area.
    rng = random.Random(637)
    for _ in range(160):
        pairs = [(str(i), str(i)) for i in range(8)]
        for j in range(40):
            i = rng.randrange(8)
            pairs.insert(rng.randrange(len(pairs)+1), (str(i), chr(65+i) * rng.randrange(120)))
        raw = b"{" + b",".join(encode(k)+b":"+encode(v) for k, v in pairs) + b"}"
        yield packet(b"", raw, 8192-len(raw), size=7), encode(dict(pairs))


def builds(folder, arm, opt):
    runner = ["qemu-aarch64-static"] if arm else []
    compiler = ROOT / ("slop-cross" if arm else "slop")
    flags = ["--target", "aarch64"] if arm else []
    src, exe = folder/"program.kn", folder/"run"

    def compile_task(task, ok=True):
        src.write_text(task)
        result = subprocess.run([compiler, "build", src, "--io", "--no-solver", *flags, *opt, "-o", exe],
                                timeout=10, capture_output=True)
        assert (result.returncode == 0) == ok, (result.stderr[:140], task[:130])
        if not ok:
            assert b"E" in result.stderr

    array = TASK.replace("count=json(", "count=jsonmap(").replace("data,start,width)", "data,start,width,1)")
    compile_task(array)
    arrays(exe, runner)
    for mode in (0, 1, 2, 3):
        compile_task(WRITER.replace("MODE", ","+str(mode) if mode else ""))
        verify(exe, runner, writes(mode), f"JSON write mode {mode}")
    short = WRITER.replace("MODE", "").replace("work[2048]", "work[2]")
    compile_task(short)
    verify(exe, runner, [(packet(b'', b'{"a":2}', 8100), b'{"a":2}'),
                         (packet(b'', b'{"a":1,"b":2}', 8100), 28)], "small workspace")
    compile_task(short.replace("work[2]", "work[16]"))
    verify(exe, runner, limited(), "in-place duplicate collections")
    for invalid_task in (WRITER.replace("MODE", ",4"), WRITER.replace("MODE", ",at"),
                         WRITER.replace("MODE", "").replace("out,at,work", "data,at,work"),
                         WRITER.replace("MODE", "").replace("at,work,data", "at,out,data"),
                         array.replace("start,width,1", "start,width,2")):
        compile_task(invalid_task, False)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as tmp:
        folder = Path(tmp)
        replay_model(folder, "JsonObjects", {
            "propext": "latest unrelated rotate keepLast",
            "propext, Quot.sound": "keyOrder slots copyRoom escapedByte",
            "propext, Classical.choice, Quot.sound": "moved metadata",
        })
        for arm in (False, True):
            for opt in ([], ["--opt"]):
                builds(folder, arm, opt)
