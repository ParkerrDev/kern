"""Differential tests for streaming JSON selection and checked reductions."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile

from call_registers import replay_model


def compact(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode()


def grouped_cases():
    # Lists of original row numbers supply an oracle for every operation.
    keys = [None, False, True, -2**63, -1, 0, 1, 2**63-1,
            "", "\0", "\n", '"', "\\", "a", "aa", "é", "東京", "💛"]
    for values, count in [(keys, 1831), (list(range(-17, 7)), 4319),
                          ([2**63-2, 2**63-1], 53), ([-2**63, -2**63+1], 47),
                          (["z"*4000+str(i) for i in range(5)], 39), ([0], 3001)]:
        groups = [[] for _ in values]
        lines = []
        for i in range(count):
            index = (i*17) % len(values)
            row = {"i": i, "user": {"key": values[index]}, "v": [i, False]}
            if values[index] is None and i % 2:
                del row["user"]["key"]
            groups[index].append(row)
            lines.append(json.dumps(row, ensure_ascii=i%3 == 0).encode())
        data = b"\r\n".join(lines)
        assert all(groups)
        for op, expected in (("group", groups), ("order", [r for g in groups for r in g]),
                             ("unique", [g[0] for g in groups]),
                             ("histogram", [dict(key=k, count=len(g)) for k, g in zip(values, groups)])):
            yield [op, "user.key"], data, compact(expected)+b"\n"
    yield ["group", "."], b'2\n1\n2', b'[[1],[2,2]]\n'
    yield ["histogram", "."], b'-0\n0\n1\n', b'[{"key":-0,"count":2},{"key":1,"count":1}]\n'
    yield ["unique", "k"], b'{"k":"\\u0061","id":1}\n{"k":"a","id":2}', b'[{"k":"a","id":1}]\n'
    yield ["order", "a.k"], b'{"a":{"k":4}}\n{"a":{"k":9},"a":{}}', b'[{"a":{}},{"a":{"k":4}}]\n'
    yield ["group", "k"], b'{"k":1,"\\u006b":2}\n{"k":1}', b'[[{"k":1}],[{"k":2}]]\n'
    yield ["order", "."], b'3\n"aa"\nfalse\nnull\n1\ntrue', b'[null,false,true,1,3,"aa"]\n'
    yield ["unique", "."], b'1\n2\n2\n3\n', b'[1,2,3]\n'
    yield ["histogram", "."], b'0\n'*262152, b'[{"key":0,"count":262152}]\n'
    yield ["unique", "."], b'0\n'*262153, None
    key = b'a'*131073+b'\\n'
    yield ["histogram", "."], b'"'+key+b'"\n"b"\n"'+key+b'"', (
        b'[{"key":"'+key+b'","count":2},{"key":"b","count":1}]\n')
    yield ["order", "."], b'1\n2\n2\n3\n', b'[1,2,2,3]\n'
    yield ["histogram", "."], b'1\n0\n'*32767+b'65535\n0', b'[{"key":0,"count":32768},{"key":1,"count":32767},{"key":65535,"count":1}]\n'
    yield ["group", "."], b'2\n65536\n0', b'[[0],[2],[65536]]\n'
    yield ["unique", "."], b' '*((32 << 20)-1)+b'1', b'[1]\n'
    yield ["order", "."], b' '*(32 << 20)+b'1', None
    for op in ("order", "group", "unique", "histogram"):
        yield [op, "k"], b'', b'[]\n'
        for args in ([op], [op, "k", "k"], [op, "a..b"]):
            yield args, b'', None
        for key in (b"[]", b"{}", b"1.0", b"9e2", b"-9223372036854775809", b"9223372036854775808",
                    b'"\\udfff"', b'"bad\xff"', b''):
            yield [op, "k"], b'{"k":3}\n{"k":'+key+b'}\n', None
        yield [op, "."], b'1\n\n2', None


def compound_cases():
    from itertools import groupby
    import random

    # The indices give the expected typed order, independently of how
    # the utility represents the key. Mix ties, wide ranges, constant
    # columns, odd and even numbers of passes and a presorted batch.
    rng = random.Random(795624)
    signed = [-2**63, -2**63+1, -19, 0, 1, 2**63-2, 2**63-1]
    mixed = [None, False, True, *signed, "", "a", "a\0", "a\n", "ab", "é", "東京", "💛"]
    narrow = [-3, -2, -1, 0, 1]
    for columns in ([mixed, mixed], [mixed, narrow, mixed], [signed, narrow],
                    [narrow, signed], [narrow, narrow], [narrow]*3, [narrow, [3], narrow],
                    [[-2**63, -2**63+2], [2**63-3, 2**63-1]], [narrow]*15):
        fields = [f"k{i}" for i in range(len(columns))]
        entries = []
        for i in range(131):
            key = tuple(rng.randrange(len(c)) for c in columns)
            values = [c[j] for c,j in zip(columns,key)]
            row = {"id": i}
            row.update({name:v for name,v in zip(fields,values) if v is not None or i%2})
            entries.append((key, values, row))
        ordered = sorted(entries, key=lambda e:e[0])
        blocks, counts = [], []
        for _, matches in groupby(ordered, key=lambda e:e[0]):
            group = list(matches)
            blocks.append([e[2] for e in group])
            counts.append({"key":group[0][1], "count":len(group)})
        results = {"order":[e[2] for e in ordered], "group":blocks,
                   "unique":[block[0] for block in blocks], "histogram":counts}
        for stream in (entries, ordered):
            payload = b"\r\n".join(json.dumps(r, ensure_ascii=i%2==1).encode()
                                   for i,(_,_,r) in enumerate(stream))
            for op, expected in results.items():
                yield [op, *fields], payload, compact(expected)+b"\n"
    yield ["group", "a.k", ".b"], b'{"a":{"k":4},"b":1}\n{"b":1}\n{"b":1,"a":{"k":4}}', (
        b'[[{"b":1}],[{"a":{"k":4},"b":1},{"b":1,"a":{"k":4}}]]\n')
    yield ["histogram", "x", "y"], b'{"x":-0,"y":"\\u0061"}\n{"y":"a","x":0}', (
        b'[{"key":[-0,"a"],"count":2}]\n')
    yield ["unique", "x", "z"], b'{"x":1,"z":2,"\\u007a":1}\n{"x":1,"z":1,"n":2}', (
        b'[{"x":1,"z":1}]\n')
    yield ["order", ".", "other"], b'3\n2\n1\n', b'[1,2,3]\n'
    for n in (2, 3, 15):
        fields = [f"k{i}" for i in range(n)]
        rows = 524304//(n+1)
        last = compact({fields[-1]:"tail"})
        payload = b'{}\n'*(rows-1)+last
        yield ["unique", *fields], payload, b'[{},'+last+b']\n'
        yield ["order", *fields], payload+b'\n{}', None
    key = "💛"*34000
    yield ["histogram", "a", "b"], compact({"a":key,"b":key}), (
        compact([{"key":[key,key],"count":1}])+b"\n")
    for op in ("order", "group", "unique", "histogram"):
        yield [op, "x", "y"], b'', b'[]\n'
        for suffix in ([".x"], ["y", "x"], ["a..b"], [f"k{i}" for i in range(15)]):
            yield [op, "x", *suffix], b'', None
        for key in (b"[]", b"{}", b"-1.5", b"9223372036854775808", b'"\\udfff"'):
            yield [op, "x", "y"], b'{"x":-3}\n{"x":2,"y":'+key+b'}\n', None


def update_cases():
    rows = b'null\n{}\n{"a":null}\n{"a":{}}\n{"a":{"k":null}}\n'
    for op in ("set", "default", "add"):
        yield [op, ".a.k", "12"], rows, b'{"a":{"k":12}}\n'*5
    yield ["del", "a.k"], rows, rows.replace(b'"k":null', b'')
    yield ["default", ".", "true"], b'null\nfalse\n0\n""\n[]\n{}', b'true\ntrue\n0\n""\n[]\n{}\n'
    yield ["set", ".", ' { "a":1,"a":2 } '], b'false\n{"a":3}', b'{"a":2}\n'*2
    yield ["del", "."], b'false\n{}\n[1]\n1\nnull', b'null\n'*5
    yield ["add", ".", '"\\t\\u00e9"'], b'"a\\""\n""\nnull', compact('a"\té')+b'\n'+(compact('\té')+b'\n')*2
    yield ["add", ".", "[1,2]"], b'[]\n[3]\nnull', b'[1,2]\n[3,1,2]\n[1,2]\n'
    yield ["add", "x", "[]"], b'{"x":[null]}\n{}', b'{"x":[null]}\n{"x":[]}\n'
    yield ["mul", "x", "-2"], b'{"x":4611686018427387904}', b'{"x":-9223372036854775808}\n'
    yield ["sub", ".", "-9223372036854775808"], b'-1', b'9223372036854775807\n'
    yield ["set", "a.k", "1e2"], b'{"a":{"x":1},"a":{},"b":-0}', b'{"a":{"k":1e2},"b":-0}\n'
    yield ["del", "k"], b'{"k":1,"b":3,"\\u006b":4}', b'{"b":3}\n'
    for k in ('x', 'a"\\b', '控制\t\\', '💛\x01', 'q'*255):
        for offset in range(4):
            pairs = [(str(i), [i]) for i in range(3)]
            pairs.insert(offset, (k, "old"))
            obj = {"x": dict(pairs), "b": None}
            data = json.dumps(obj).encode()
            del obj["x"][k]
            yield ["del", "x."+k], data, compact(obj)+b'\n'
            obj["x"][k] = 3
            yield ["set", "x."+k, "3"], compact({"x":{"0":[0],"1":[1],"2":[2]},"b":None}), compact(obj)+b'\n'
    yield ["del", "a.\x7f"], b'{"a":{"\\u007f":0}}', b'{"a":{}}\n'
    value = 5
    for _ in range(16):
        value = {"a": value}
    yield ["add", "."+".".join(["a"]*16), "5"], b'{}\n{"a":{"a":null}}', (compact(value)+b'\n')*2
    for width in (65528, 65535, 65536, 131073, 16777180):
        data = b'{"k":-12,"v":"' + b'x'*width + b'"}'
        yield ["add", "k", "19"], data+b'\r\n{}', data.replace(b'-12', b'7')+b'\n{"k":19}\n'
    yield ["set", "x", '"'+'v'*2048 +'"'], b'{}\n'*18000, (b'{"x":"'+b'v'*2048+b'"}\n')*18000
    for args in (["del"], ["del", "a", "1"], ["add", "k"], ["set", "a..k", "1"],
                 ["set", "x", "["], ["default", ".", "1 2"], ["set", ".", ""],
                 ["set", "a.b", "["*127+"0"+"]"*127], ["mul", ".", "null"],
                 ["sub", ".", "[1]"], ["add", ".", "true"], ["add", ".", "1.0"],
                 ["add", ".", "9223372036854775808"], ["add", ".", "{}"]):
        yield args, b"", None
    for args, data in ((["add", ".", "1"], b'9223372036854775807'),
                       (["sub", ".", "1"], b'-9223372036854775808'),
                       (["mul", ".", "-1"], b'-9223372036854775808'),
                       (["sub", "a", "2"], b'{}'), (["mul", ".", "1"], b'null'),
                       (["add", ".", "1"], b'1.0'), (["add", ".", "[]"], b'""'),
                       (["add", ".", '""'], b'[]'), (["del", "x.y"], b'{"x":true}'),
                       (["default", "a", "1"], b'[1]'), (["set", "a", "1"], b'{"a":0}\n{')):
        yield args, data, None


def column_cases():
    from itertools import product

    def cells(values, mode):
        result = []
        for item in values:
            if item is None:
                result.append(b'')
            elif not isinstance(item, str):
                result.append(compact(item))
            elif mode == 'csv':
                result.append(b'"'+item.encode().replace(b'"', b'""')+b'"')
            else:
                result.append(item.translate({9:r'\t', 10:r'\n', 13:r'\r', 92:r'\\'}).encode())
        return (b',' if mode == 'csv' else b'\t').join(result)+b'\n'

    alphabet = ['"', ',', '\t', '\n', '\r', '\\', 't', '\0', '🦀']
    texts = [''.join(chars) for chars in product(alphabet, repeat=3)]
    texts += [''.join(map(chr, range(128))), 'a\b\f/א東京💛', '', None, False, True, 2**63-1]
    payload = b'\r\n'.join(json.dumps(dict(x=s), ensure_ascii=i%2==0).encode()
                          for i, s in enumerate(texts))
    for mode in ('csv', 'tsv'):
        yield [mode, 'x', 'absent', '.x'], payload, b''.join(cells([s, None, s], mode) for s in texts)
        yield [mode, 'a.b', 'id'], b'{"a":{"b":"x"},"id":true,"\\u0061":{}}', cells([None, True], mode)
        yield [mode, '.'], b'', b''
        yield [mode, '.'], b'null\nfalse\n-0\n1.25e-03\n18446744073709551616', (
            b'\nfalse\n-0\n1.25e-03\n18446744073709551616\n')
        # Escapes can introduce quotes, backslashes or delimiters after scanning.
        encoded = b'"'+b''.join(b'\\u%04x' % i for i in range(128))+b'\\ud83e\\udd80"'
        yield [mode, '.'], encoded, cells([''.join(map(chr, range(128)))+'🦀'], mode)
        # Sixteen root paths, 32,768 complete records per full read.
        yield [mode, *['.']*16], b'0\n'*32769, cells([0]*16, mode)*32769
        for n in (65530, 65536, 131069, 131070, 131071, 131072, 262147):
            s = 'v'*n+'\\\t"\r\n'
            yield [mode, 's', 'y'], compact(dict(s=s, y=7)), cells([s, 7], mode)
        for invalid in ([], [''], ['.']*17, ['a..b'], ['a\nb']):
            yield [mode, *invalid], b'', None
        for invalid in (b'{}', b'[]', b'"\\ud800"', b'"\xff"', b'1\n\n', b'1 trailing'):
            yield [mode, '.'], invalid, None
        yield [mode, 'x', 'y'], compact(dict(x='n'*150000, y=[])), None
        yield [mode, 'x'], b'{"x":1,"skip":"\\udfff"}', None


def check_max_strings(command):
    """Check full-size expansion without buffering a 96 MiB answer."""
    import base64
    from hashlib import sha256
    from threading import Timer

    n = (16 << 20) - 2  # One JSON string including its two quotes, no LF.
    cases = [("uri", b"%27", n, b""), ("html", b"&apos;", n, b""),
             ("base64", base64.b64encode(b"'''"), n//3, base64.b64encode(b"'"*(n%3)))]
    with tempfile.TemporaryFile() as source:
        source.write(b'"')
        for _ in range(n//65536):
            source.write(b"'"*65536)
        source.write(b"'"*(n%65536)+b'"')
        for mode, unit, repeats, tail in cases:
            expected = sha256()
            block = unit*8192
            for _ in range(repeats//8192):
                expected.update(block)
            expected.update(unit*(repeats%8192)+tail+b"\n")
            source.seek(0)
            with subprocess.Popen([*command, mode, "."], stdin=source, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE) as child:
                deadline = Timer(24, child.kill)
                deadline.start()
                try:
                    actual = sha256()
                    while chunk := child.stdout.read(65536):
                        actual.update(chunk)
                    diagnostics = child.stderr.read()
                    if child.wait() or diagnostics or actual.digest() != expected.digest():
                        raise AssertionError((mode, "maximum string", diagnostics[:140]))
                finally:
                    deadline.cancel()
                    deadline.join()
        source.seek(-1, 2)
        source.write(b"'\"")
        for mode, *_ in cases:
            source.seek(0)
            p = subprocess.run([*command, mode, "."], stdin=source, capture_output=True, timeout=24)
            if p.returncode != 2 or not p.stderr or p.stdout:
                raise AssertionError((mode, "oversized string", p.returncode))
    return 2*len(cases)


def encoding_cases():
    import base64
    import html
    from urllib.parse import quote_from_bytes

    def encode(mode, text):
        data = text.encode()
        if mode == "base64":
            return base64.b64encode(data)
        if mode == "uri":
            return quote_from_bytes(data, safe="").encode()
        return html.escape(text).replace("&#x27;", "&apos;").encode()

    values = ["", "f", "fo", "foo", "foob", "fooba", "foobar", "a%2Fb?x=1&y=2",
              "&amp;<>\"'", "".join(map(chr, range(128))), "α☀青🌍\0\r\n",
              "\u007f\u0080\u07ff\u0800\ud7ff\ue000\uffff\U00010000\U0010ffff"]
    # Exercise all 64 sextets at different offsets, with escaped and literal UTF-8.
    values += ["x"*n + "".join(map(chr, range(32, 512))) for n in range(3)]
    for mode in ("uri", "html", "base64"):
        yield [mode, "."], b"", b""
        for escape in (False, True):
            records = [json.dumps({"a": {"b": v}}, ensure_ascii=escape).encode() for v in values]
            yield [mode, ".a.b"], b"\r\n".join(records), b"".join(encode(mode, v)+b"\n" for v in values)
        yield [mode, "k"], br'{"k":42,"\u006b":"\/\u0026\u0027"}', encode(mode, "/&'")+b"\n"
        yield [mode, "."], b'""\n'*131073, b"\n"*131073
        # Split a surrogate pair across input slabs and cross several output blocks.
        text = "x"*65530+"🌍"+"'"*131073
        yield [mode, "."], json.dumps(text).encode(), encode(mode, text)+b"\n"
        # Every ASCII character can be the first hit of a long scan.
        # Vary the unescaped prefix across scalar and vector scan tails.
        rows = ["a"*(i % 35)+chr(i)+"b"*160 for i in range(128)]
        rows += ["🌍"*40+"é"+"a"*150, "a"*129+"&"+"'"*128+"<", "A"*131071+"="]
        yield [mode, "."], b"\n".join(map(compact, rows)), b"".join(encode(mode, v)+b"\n" for v in rows)
        # An empty record following a long one must never expose scratch
        # bytes. End the next store, direct copy, or LF at the block edge.
        for k in range(131063, 131073):
            size = k if mode != "base64" else 3*(k//4)+k%3
            rows = ["a"*size, "", "''<&>"*200, "x", "xy", "xyz"]
            yield [mode, "."], b"\n".join(map(compact, rows)), b"".join(encode(mode, v)+b"\n" for v in rows)
        # Leave room for exactly four worst-case six-byte entities,
        # plus zero to five bytes. Vary the final partial group too.
        if mode != "base64":
            special = "'" if mode == "html" else "%"
            for spare in range(6):
                row = "a"*(131070-24-spare)+special*(4+spare)
                yield [mode, "."], compact(row), encode(mode, row)+b"\n"
        # Cover both 12-bit lookup halves with valid UTF-8 triples.
        if mode == "base64":
            rows = [chr(i)+chr(j)+chr(k) for i in range(128) for j in (0, 15, 16, 127)
                    for k in (0, 63, 64, 127)]
            rows += [chr(i) for i in range(0x800, 0xD800, 13)]
            yield [mode, "."], b"\n".join(map(compact, rows)), b"".join(encode(mode, v)+b"\n" for v in rows)
        for args in ([], ["x", "y"], ["a..b"]):
            yield [mode, *args], b"", None
        for bad in (b'{}', b'{"x":null}', b'{"x":false}', b'{"x":1}', b'{"x":[]}', b'{"x":{}}',
                    br'{"x":"\ud800"}', b'{"x":"\x80"}', br'{"x":"ok","other":"\udfff"}'):
            yield [mode, "x"], bad, None


def decoding_cases():
    import base64

    # Every non-surrogate BMP scalar, with both cases of hex letters.
    points = [u for u in range(65536) if not 0xd800 <= u <= 0xdfff]
    expected = "".join(map(chr, points)).encode()
    for fmt in (b'\\u%04X', b'\\u%04x'):
        payload = b'"'+b''.join(fmt % u for u in points)+b'"'
        yield ["raw", "."], payload, expected+b"\n"
        yield ["base64", "."], payload, base64.b64encode(expected)+b"\n"

    # Exercise every high and low surrogate, including both extremes.
    pairs = [(i, j) for i in range(1024) for j in (0, i, 1023)]
    payload = b''.join(b'\\u%04X\\u%04x' % (0xd800+i, 0xdc00+j) for i, j in pairs)
    expected = "".join(chr(65536+i*1024+j) for i, j in pairs).encode()
    yield ["raw", "."], b'"'+payload+b'"', expected+b"\n"

    # A flush can precede any UTF-8 width at the end of a block.
    for suffix in ("é", "京", "🌍"):
        for space in range(10):
            s = "x"*(131072-space)+suffix+'\n\t\\"'+suffix
            yield ["raw", "."], json.dumps(s).encode(), s.encode()+b"\n"
    # Leave exactly one word of space. A short copy can put the
    # following four-byte scalar on either side of the flush boundary.
    for width in range(1, 9):
        row = "x"*(131072-9)+"\n"+"z"*width+"🌍"
        yield ["raw", "."], json.dumps(row).encode(), row.encode()+b"\n"
    rows = ["x"*n+tail for n in range(18) for tail in
            ('\t\n\r"\\', '💛\0é', 'a\nb\tc"def', '\n', '')]
    payload = b"\n".join(json.dumps(s).encode() for s in rows)
    for op in ("raw", "raw-sorted"):
        yield [op, "."], payload, b"".join(s.encode()+b"\n" for s in rows)
    # A speculative copy must not contaminate the following group key.
    yield ["histogram", "."], payload, compact([dict(key=s, count=1) for s in sorted(rows)])+b"\n"
    for tail in (br"\u0", br"\uD800\uFFFF", br"\u004G", br"\q", br"\uDC00"):
        yield ["base64", "."], br'"abc\n\u00FF'+tail+b'"', None


def tests():
    yield from decoding_cases()
    yield from encoding_cases()
    yield from column_cases()
    yield from update_cases()
    yield from grouped_cases()
    yield from compound_cases()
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
    if "--emulate" not in sys.argv:
        with tempfile.TemporaryDirectory() as tmp:
            replay_model(Path(tmp), "JsonEncoding", {
                "propext": "logical_prefix",
                "propext, Classical.choice, Quot.sound": (
                    "sextets recover padding advance percent block halves little_endian "
                    "scan_space batch_progress word_space triple_space finish_line "
                    "spellings four_digits surrogate_pair two_bytes three_bytes four_bytes "
                    "continuation short_run scalar_room escape_progress group_space"
                ),
                "propext, Quot.sound": "decoded_fits",
            })
            replay_model(Path(tmp), "JsonColumns", {
                "propext, Quot.sound": "csv_round_trip tsv_round_trip csv_size tsv_size span_bound",
            })
            replay_model(Path(tmp), "JsonUpdates", {
                "propext": "delete_only suffix trim append_member",
                "propext, Quot.sound": "splice delete_first delete_later",
            })
            replay_model(Path(tmp), "JsonGroups", {
                "propext, Quot.sound": "merge_order merge_perm scatter lastFirst",
                "propext": "tied unequal",
                "propext, Classical.choice, Quot.sound": "merge_stable run range_guard capacity cell",
            })
    exe=Path(sys.argv[1]).resolve()
    command=(["qemu-aarch64-static"] if "--emulate" in sys.argv else [])+[exe]
    for n,(args,payload,wanted) in enumerate(tests(),1):
        trial=subprocess.run([*command,*args],input=payload,capture_output=True,timeout=24)
        if wanted is None:
            ok=trial.returncode==2 and bool(trial.stderr)
            if args and args[0] in {"group", "order", "unique", "histogram", "csv", "tsv", "uri", "html", "base64"}:
                ok = ok and not trial.stdout
        else:
            ok=trial.returncode==0 and trial.stdout==wanted and not trial.stderr
        if not ok:
            raise AssertionError((args,len(payload),trial.returncode,trial.stderr[:140],
                                  trial.stdout[:120],None if wanted is None else wanted[:120]))
    n += check_max_strings(command)
    print(n, "JSON streaming comparisons and rejections passed", exe.name)
