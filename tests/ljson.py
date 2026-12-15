"""Differential tests for streaming JSON selection and checked reductions."""
from pathlib import Path
import json
import subprocess
import sys


def compact(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode()


def tests():
    names = ['quoted"test', 'row\n2', None, '💛\0', 'a\t\b\f\r\\/ç', 'א', '東京', 'x'*739]
    rows = []
    for i in range(4131):
        d = dict(id=i+1, user=dict(id=i%11), status=i%501, ms=i%93-46, path=f"/api/{i}")
        if i%11:
            d["user"]["name"] = names[i%len(names)]
        if i%2:
            d = dict(reversed(d.items()))
        rows.append(d)
    logs = b"\r\n".join(json.dumps(row, ensure_ascii=i%3==0).encode() for i,row in enumerate(rows))
    yield ["count"], logs, b"4131\n"
    yield ["count","status","400"], logs, compact(sum(r["status"]>=400 for r in rows))+b"\n"
    yield ["sum","ms"], logs, compact(sum(r["ms"] for r in rows))+b"\n"
    yield ["first","id"], logs, b"1\n"
    yield ["last","id"], logs, b"4131\n"
    names = [r["user"].get("name") for r in rows]
    yield ["raw","user.name"], logs, b"".join((s.encode() if s is not None else b"null")+b"\n" for s in names)
    yield ["pick","status","400","user.id","path","ms"], logs, b"".join(
        compact(dict(id=d["user"]["id"], path=d["path"], ms=d["ms"]))+b"\n"
        for d in rows if d["status"]>=400)
    yield ["raw","x"], b'{"x":11,"x":22}\n{"x":"\\u0063\\/"}\n{}', b"22\nc/\nnull\n"
    yield ["raw","."], b'"a"\nfalse\n42\n-1.2e+8\n[1, 3]\nnull\n', b'a\nfalse\n42\n-1.2e+8\n[1, 3]\nnull\n'
    yield ["first","."], b'  [false, null, 3]\r\n{}', b'[false, null, 3]\n'
    yield ["last","user.name"], b'{"user":{"name":"a"}}\n{}', b"null\n"
    yield ["count","k","1"], b'{}\n{"k":null}\n{"k":2}', b'1\n'
    yield ["count"], b"", b"0\n"
    yield ["sum","k"], b"", b"0\n"
    yield ["last","x"], b"", b"null\n"
    yield ["first","x"], b"", b"null\n"
    yield ["sum","k"], b'{"k":-9223372036854775808}', b'-9223372036854775808\n'
    yield ["pick","n","0","a","b"], b'{"n":1,"b":false}', b'{"a":null,"b":false}\n'
    prefix = "." + ("x"*255 + ".")*15
    longest = [prefix + chr(97+i)*255 for i in range(16)]
    yield ["pick", longest[0], "0", *longest[1:]], b'{}', b''
    yield ["pick", longest[0], "0", *longest[1:], "k"], b'', None
    yield ["count"], b'0\n'*32768+b'1', b'32769\n'
    yield ["first","id"], b'{"id":42}\n'+b'{}\n'*30000+b'[]x', None
    yield ["compact"], logs, b"".join(compact(r) + b"\n" for r in rows)
    yield ["sorted"], logs, b"".join(json.dumps(r, ensure_ascii=False, sort_keys=True,
                                                separators=(",", ":")).encode()+b"\n" for r in rows)
    yield ["raw-sorted", "user.name"], logs, b"".join(
        (s.encode() if s is not None else b"null")+b"\n" for s in names)
    yield ["raw-sorted", "."], b'"z"\n{"b":2,"a":[{"z":0,"a":1}]}\n42', b'z\n{"a":[{"a":1,"z":0}],"b":2}\n42\n'
    yield ["compact"], b'{"a":0,"x":2,"\\u0061":"longer value"}', b'{"a":"longer value","x":2}\n'
    yield ["compact"], b"", b""
    yield ["entries"], b'[]', b'{}\n'
    yield ["entries"], b'[{"key":null,"Key":"k","value":false,"Value":3},{"Name":"x"}]', b'{"k":false,"x":null}\n'
    yield ["entries"], b'[{"key":false,"name":"a","Value":1},{"key":"b"},{"key":"\\u0061","value":2}]', b'{"a":2,"b":null}\n'
    yield ["entries"], b'[{"key":"\\u0000","value":null,"Value":2}]', b'{"\\u0000":null}\n'
    yield ["entries"], b' [\n {"key":"a","value": [1, {"k":"\\u00e9"}]}\n ]', '{"a":[1,{"k":"é"}]}\n'.encode()
    pairs = [dict(value=[i, i+2], key=f"field-{i%4973}") for i in range(5000)]
    yield ["entries"], json.dumps(pairs, indent=2).encode(), compact({p["key"]:p["value"] for p in pairs})+b"\n"
    for bad in (b'', b'null', b'[{}]', b'{}', b'[{"key":2}]', b'[0]', b'["x"]', b'[{"key":"a"},]', b'[] []'):
        yield ["entries"], bad, None
    for bad in (b'{"a":NaN}', b'["\\ud800"]', b'\n', b'{"k":\n"v"}', b'1\n\n'):
        yield ["compact"], bad, None
        yield ["sorted"], bad, None
    for args in (["entries", "x"], ["compact", "x"], ["sorted", "x"], ["raw-sorted"]):
        yield args, b'', None
    for n in (0,1,65528,65535,65536,131071,200004,16777208):
        val = b"x"*n
        src = b'{"x":"'+val+b'"}'
        yield ["raw","x"], src+b'\n{"x":42}', val+b"\n42\n"
        yield ["last","x"], b'{"x":22}\n'+src, b'"'+val+b'"\n'
    for args in ([],["test"],["count","x"],["raw",""],["raw","a\nb"],["last","a."],["raw","a..b"],
                 ["pick","p","1","foo.id","id"],["pick","p","1"],["sum","a","2"],["count","x","3x"]):
        yield args,b"",None
    for args, src in ((["first","id"],b'{"id":0}\n['),(["count"],b'\n'),
                      (["count","id","0"],b'{"id":true}'),(["sum","a"],b'{}'),(["sum","a"],b'{"a":null}'),
                      (["sum","."],b'9223372036854775807\n1'),(["sum","."],b'1e2'),
                      (["last","id"],b'{"id":0,"other":1.}'),(["count"],b'['+b' '*16777215+b']')):
        yield args,src,None


if __name__=="__main__":
    exe=Path(sys.argv[1]).resolve()
    command=(["qemu-aarch64-static"] if "--emulate" in sys.argv else [])+[exe]
    for n,(args,payload,wanted) in enumerate(tests(),1):
        trial=subprocess.run([*command,*args],input=payload,capture_output=True,timeout=24)
        if wanted is None:
            ok=trial.returncode==2 and bool(trial.stderr)
        else:
            ok=trial.returncode==0 and trial.stdout==wanted and not trial.stderr
        if not ok:
            raise AssertionError((args,len(payload),trial.returncode,trial.stderr[:140],
                                  trial.stdout[:120],None if wanted is None else wanted[:120]))
    print(n, "JSON streaming comparisons and rejections passed", exe.name)
