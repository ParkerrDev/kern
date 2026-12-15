"""Compare checked path selection with an independent JSON decoder on both targets."""
from pathlib import Path
import json
import random
import struct
import subprocess
import tempfile

from call_registers import replay_model

ROOT = Path(__file__).resolve().parents[1]
TASK = """task {
  buf data[8192];
  buf keys[2048];
  words spans[32];
  buf output[1024];
  proc parse(){
    let size=bitcast_i64(load64(data,0));
    let start=bitcast_i64(load64(data,8));
    let width=bitcast_i64(load64(data,16));
    copybytes(keys,0,data,24,2048);
    try let count=json(spans,keys,size,data,start,width) else {
      return 0-errno();
    }
    var i=0;
    while i<count*2 {
      store64(output,8+i*8,bitcast_u64(spans[i]));
      i=i+1;
    }
    return count;
  }
  proc main(){
    var n=0;
    while true {
      let got=read(0,data,n,len(data)-n);
      if got==0 { return n; }
      n=n+got;
      if n==len(data){
        let count=parse();
        store64(output,0,bitcast_u64(count));
        var m=8;
        if count>0 {m=m+16*count;}
        write(1,output,0,m);
        n=0;
      }
    }
    return 0;
  }
}"""


def valid():
    keys = "id\nuser.name\nuser.id\npath\n.\nuser\nid\nα\nb.c.d".encode()
    for example in (
        b'{"id":123,"user":{"id":-10,"name":"\\u00e9"},"path":null}',
        b'{"user":{"name":"decoy"},"user":{"id":21},"id":-0}',
        b'{"user":{"name":"decoy"},"u\\u0073er":null,"id":1.00e+2}',
        b'{"user":{"name":"old","na\\u006de":"new"},"\\u03b1":"ok"}',
        b'{"z":[{"id":20}],"id":{"child":false},"path":"\\uD800\\uDC00"}',
        b'{"id": [true,false,null],"user":{"id":null},"b":{"c":{"d":0}}}',
        b'{"' + b'a'*256 + b'":0,"id":1}', b'{"user":[]}', b'{}', b'null',
        b'['*127 + b'0' + b']'*127, b'2.3e-999', b'"abc"', b'123',
    ):
        yield keys, b' \t' + example + b'\r '
    for n in range(128):
        yield b'k\n.user.name', b'{"k":"' + b'x'*n + b'\\u0000","user":{"name":"x"}}'
        yield b'id', b'{"id":-1,"' + b'y'*n + b'":1}'
    yield b"\n".join([b"id"]*16), b'{"id":1}'
    yield b".".join([b"z"]*16), b'{"z":'*16 + b'true' + b'}'*16
    yield b"", b'{"id":1}'
    yield b"x"*255, b'{"' + b"x"*255 + b'":0}'
    rng = random.Random(211)
    for i in range(900):
        def value(d):
            sample = [None, True, False, i, -i, 1.25, "\0\\\t😌é", "a,b\""]
            if d:
                sample += [[value(d-1)], {"id": value(d-1)}]
            return rng.choice(sample)
        pairs = [("id", value(2)), ("user", {"id": value(1), "name": value(2)}),
                 ("α", value(2)), ("path", value(2)), ("extra", value(1))]
        rng.shuffle(pairs)
        yield keys, json.dumps(dict(pairs), ensure_ascii=i%2 == 0,
                               separators=rng.choice([(",", ":"), (", ", ": ")] )).encode()


def invalid():
    for bad in (b'', b'{', b'{} []', b'{"abc":}', b'[1,]', b'{"id":10,}',b'["x" 2]',
                b'{"id":2,"irrelevant":1.}', b'falsee', b'["a":0]', b'01', b'+3',
                b'1e-', b'1.0e', b'--2', b'-.1', b'['*128 + b']'*128, b'null\x00'):
        yield b"id", bad, 22
    for n in range(35):
        for suffix, code in ((b'\\uD900',22),(b'\\uDEAD',22),(b'\\x',22),(b'\t',22),
                             (b'\x7f\x80',84),(b'\xc1\x81',84),(b'\xed\xa0\x80',84)):
            yield b'id', b'{"id":2,"unused":"' + b'a'*n + suffix + b'"}', code
    for num in (b"1e309", b"-1.8e308", b"9"*310):
        yield b"id", b'{"id":3,"other":' + num + b'}', 34
    yield b"\x80", b'{}', 84
    for key in (b"\n", b"a.", b"..", b"a..b", b"\na", b".a\n", b"x"*256,
                b".".join([b"x"]*17), b"\n".join([b"x"]*17)):
        yield key, b'{}', 22


def packet(key, body, start, size=None, n=None):
    header = struct.pack("<qqq", len(key) if size is None else size, start, len(body) if n is None else n)
    data = bytearray(b'x'*8192)
    data[:24] = header
    data[24:24+len(key)] = key
    if body:
        data[start:start+len(body)] = body
    return data


def verify(exe, runner):
    stream = bytearray()
    tests = []
    for i, (key, body) in enumerate(valid()):
        start = 8192-len(body) if i%2 else 2100+i%32
        stream.extend(packet(key, body, start))
        tests.append((key, body, start, 0))
    for key, body, error in invalid():
        start = 8192-len(body)
        stream.extend(packet(key, body, start))
        tests.append((key, body, start, error))
    for start, n, size in [(-1,0,1),(8193,0,1),(8192,1,1),(40,-1,1),(1,2**62,1),(0,2,-1),(1,2,2049)]:
        stream.extend(packet(b"x", b"", start, size, n))
        tests.append((b"", b"", start, 22))
    run = subprocess.run([*runner, exe], capture_output=True, input=stream, timeout=30, check=True)
    pos = 0
    for key, body, start, error in tests:
        count, = struct.unpack_from("<q", run.stdout, pos)
        pos += 8
        if error:
            assert count == -error, (key,body[:100],count,error)
            continue
        obj = json.loads(body)
        keys = key.decode().splitlines()
        assert count == len(keys), (key, body[:100], count)
        for name in keys:
            loc, length = struct.unpack_from("<qq", run.stdout, pos)
            pos += 16
            value = obj
            if name != ".":
                for part in name.removeprefix(".").split("."):
                    if not isinstance(value, dict) or part not in value:
                        value = ...
                        break
                    value = value[part]
            if value is ...:
                assert (loc,length)==(0,0), (name,body,loc,length)
                continue
            assert start <= loc < loc+length <= start+len(body)
            token = body[loc-start:loc-start+length]
            assert token.strip()==token and json.loads(token)==value, (name,body,token)
    assert pos==len(run.stdout) and not run.stderr
    print(len(tests), "path queries and errors checked", runner, flush=True)


def verify_lines(exe, runner):
    cases = [(b"", 0), (b"null", 1), (b"1\n2\n", 2), (b"1\n"*16, 16), (b"1\n"*17, -28)]
    for separator in (b"\n", b"\r\n"):
        for record in (b"{}", b"\t[1.20e3, null] ", b' {"z": "x\\n"}', b'"\\u0000"'):
            cases.append(((record+separator)*12,12))
    for bad in (b'{"k":\n1}', b'[\n1]', b'[1,\n2]', b'{"x":1\n}', b'{}{}', b'  ',
                b'null false', b'1\n\n2', b'"x\ny"', b'{}\n{"id":+1}', b'1\n[0,]'):
        cases.append((bad, -22))
    stream=bytearray()
    wanted=bytearray()
    for payload,count in cases:
        start=8192-len(payload)
        stream.extend(packet(b".", payload, start))
        wanted.extend(struct.pack("<q",count))
        if count<0:
            continue
        for line in payload.splitlines(keepends=True):
            value=line.strip()
            wanted.extend(struct.pack("<qq",start+line.index(value),len(value)))
            start+=len(line)
    actual=subprocess.run([*runner,exe],input=stream,timeout=15,capture_output=True,check=True)
    assert actual.stdout==wanted and not actual.stderr
    print(len(cases), "JSON Lines boundary cases passed", runner)


def replay(path):
    replay_model(path, "JsonSpans", {
        "propext": "appendOne selection",
        "propext, Quot.sound": "cleared slot batch block",
        "propext, Classical.choice, Quot.sound": "pending capture",
    })


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as folder:
        path=Path(folder)
        src=path/"pick.kn"
        replay(path)
        for arm in (False,True):
            compiler=ROOT/("slop-cross" if arm else "slop")
            flags=["--target","aarch64"] if arm else []
            for opt in ([],["--opt"]):
                src.write_text(TASK)
                exe=path/"run"
                subprocess.run([compiler,"build",src,"--io","--no-solver",*flags,*opt,"-o",exe],check=True)
                runner=["qemu-aarch64-static"] if arm else []
                verify(exe,runner)
                src.write_text(TASK.replace("count=json(", "count=jsonmap("))
                subprocess.run([compiler,"build",src,"--io","--no-solver",*flags,*opt,"-o",exe],check=True)
                verify_lines(exe,runner)
