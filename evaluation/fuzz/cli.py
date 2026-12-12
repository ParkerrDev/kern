"""Deterministic public BS-FUZZ-0003/4/5 controls for trusted development binaries.

Only a seed, target and index select input. The receiver reconstructs the
entire fixture and checks its digest before touching the private work tree.
Every HTTP endpoint is an ephemeral IPv4 loopback listener owned by this run.
No hidden cases, network services, user files, timing gates or scoring.
"""

from dataclasses import asdict, dataclass
from hashlib import sha256, shake_256
import json
import os
from pathlib import Path
import socket
import subprocess
from time import monotonic

CLI = "cli_argument_parsers"
HTTP = "http_framing"
PATHS = "filesystem_path_processing"
MAX_BYTES = 1048576
TIMEOUT = 5

# Ordered strata give each target a full rotation even in a short pilot.
CATEGORIES = {
    CLI: (
        "lgrep.patterns", "lls.option-order", "lfind.expression", "lfetch.headers",
        "lgrep.unknown", "lls.unknown", "lfind.bad-expression", "lfetch.bad-header",
        "lgrep.pattern-file", "lls.operands", "lfind.depth-size", "lfetch.post",
        "lgrep.missing", "lls.bad-operand", "lfind.bad-size", "lfetch.bad-number",
    ),
    HTTP: tuple("lfetch." + name for name in (
        "length", "short-length", "chunked", "bad-chunk-size", "close", "conflicting-length",
        "head", "te-and-length", "interim", "short-chunk", "no-content", "bad-chunk-end",
        "extensions", "forbidden-trailer", "exact-cap", "body-limit", "bad-field",
        "length-overflow", "interim-only", "line-limit", "aggregate-limit", "http-fail",
        "missing-zero", "close-empty",
    )),
    PATHS: (
        "lls.bytes", "lfind.repeat-root", "lgrep.filenames", "lls.escaped",
        "lfind.follow-alias", "lls.long-component", "lfind.cycle", "lfetch.output",
        "lls.symlink-slash", "lfind.root-link", "lls.max-path", "lfind.missing",
        "lfind.glob", "lls.recursive", "lfind.over-limit", "lfetch.keep-old",
    ),
}


@dataclass(frozen=True)
class Exchange:
    path: bytes
    wire: bytes
    method: bytes = b"GET"
    upload: bytes = b""
    header: bytes = b""
    connect: bool = True
    cuts: tuple = ()


@dataclass(frozen=True)
class Fixture:
    args: tuple
    stdout: bytes = b""
    status: int = 0
    stdin: bytes = b""
    files: tuple = ()
    dirs: tuple = ()
    links: tuple = ()
    unordered: bool = False
    exchange: Exchange | None = None
    published: tuple = ()


class Draw:
    """Fixed byte stream independent of Python's random module and hash seed."""

    def __init__(self, target, seed, index):
        self.key = f"kern.cli.1/{target}/{seed}/{index}/".encode()
        self.serial = 0

    def data(self, size):
        self.serial += 1
        return shake_256(self.key + self.serial.to_bytes(4, "little")).digest(size)

    def below(self, limit):
        return int.from_bytes(self.data(4), "little") % limit

    def one(self, values):
        return values[self.below(len(values))]

    def token(self):
        return self.data(2 + self.below(10)).hex().encode()


def number(value):
    return str(value).encode("ascii")


def escaped(name):
    return b"".join(bytes([x]) if 32 <= x < 127 and x != 92 else b"\\x%02x" % x for x in name)


def nul(values):
    return b"".join(x + b"\0" for x in values)


def listing(names, raw):
    names = sorted(names)
    return nul(names) if raw else b"".join(escaped(x) + b"\n" for x in names)


def grep(draw, kind):
    first = draw.one([b"-", b"A", b".[", b"\xff"]) + draw.token()
    second = draw.one([b"", b"\xff", b"X", draw.token()])
    rows = [draw.data(draw.below(80)).replace(b"\n", b"\r") for _ in range(3 + draw.below(14))]
    rows[0] += b"\0" + first
    rows[1] = first.swapcase()
    rows[2] = b""
    data = b"\n".join(rows) + draw.one([b"\n", b""])
    flags = draw.one([b"Fn", b"i", b"ivn", b"nc", b"icq", b"v", b"Fniv"])
    files = ()
    if kind == "patterns":
        patterns = [first, second, first]
        args = (b"-" + flags + b"e" + first, b"-e", second, b"-e", first, b"--", b"-")
    else:
        patterns = draw.one([[], [first, b"\0"], [b"", second], [b"\xff", first, second]])
        files = ((b"patterns", b"".join(x + b"\n" for x in patterns)),)
        args = (b"-" + flags, b"-f", b"patterns")
    fold = bytes.lower if b"i" in flags else bytes
    lines = data.split(b"\n")
    if lines[-1] == b"":
        lines.pop()
    selected = [(n, row) for n, row in enumerate(lines, 1)
                if any(fold(p) in fold(row) for p in patterns) != (b"v" in flags)]
    out = b"".join((number(n) + b":" if b"n" in flags else b"") + row + b"\n"
                   for n, row in selected)
    if b"c" in flags:
        out = number(len(selected)) + b"\n"
    if b"q" in flags:
        out = b""
    return Fixture(args, out, int(not selected), data, files)


def arguments(draw, tool, kind):
    tag = draw.token()
    if kind == "unknown":
        prefix = draw.one([b"F", b"i", b"n"]) if tool == "lgrep" else draw.one([b"1", b"A", b"R"])
        return Fixture((b"-" + prefix + b"Z" + tag,), status=2)
    if kind == "missing":
        return Fixture((draw.one([b"-F", b"-ni", b"-v"]), draw.one([b"-e", b"-f"])), status=2)
    if kind == "bad-operand":
        return Fixture((b"--zero", b"--", b"missing-" + tag), status=2)
    if kind == "bad-expression":
        bad = draw.one([(b"-type", b"q" + tag), (b"-name", b"[" + tag), (b"-path", tag + b"\\"),
                        (b"(", b"-name", tag, b"-o", b")"), (b"-name", tag, b"-a")])
        return Fixture((b".", *bad), status=2)
    if kind == "bad-size":
        invalid = draw.one([b"++" + number(draw.below(50)), number(2**63 + draw.below(1000)),
                            number(draw.below(555)) + b"k", b"-" + tag + b"q"])
        return Fixture((b".", b"-size", invalid), status=2)
    if tool == "lgrep":
        return grep(draw, kind)
    if tool == "lls":
        names = (b"-" + tag, b"." + tag, b" " + tag, tag + b"\xff")
        files = tuple((name, b"") for name in names)
        raw = draw.one([True, False])
        opt = (b"--zero",) if raw else ()
        if kind == "operands":
            operands = (names[2], names[0], names[1], names[0])
            return Fixture((*opt, b"--", *operands), listing(operands, raw), files=files)
        flags = draw.one([b"-1aA", b"-1Aa", b"-a1", b"-A1", b"-1"])
        visible = [x for x in names if x[:1] != b"." or b"a" in flags or b"A" in flags]
        if flags.rfind(b"a") > flags.rfind(b"A"):
            visible += [b".", b".."]
        members = tuple((b"t/" + name, data) for name, data in files)
        return Fixture((flags, *opt, b"--", b"t"), listing(visible, raw), dirs=(b"t",), files=members)
    if tool == "lfind":
        n = draw.below(14)
        files = tuple((b"t/" + prefix + tag, draw.data(size)) for prefix, size in
                      ((b"keep-", 0), (b"take-", n + 1), (b"skip-", n + 2), (b"sub/leaf-", n)))
        if kind == "expression":
            args = (b"t", b"(", b"-name", b"keep-*", b"-o", b"!", b"-name", b"skip-*",
                    b"-a", b"-type", b"f", b"-size", b"+" + number(n) + b"c", b")", b"-print0")
            selected = [path for path, content in files
                        if b"keep-" in path or (b"skip-" not in path and len(content) > n)]
        else:
            depth = draw.one([1, 2])
            args = (b"t", b"-mindepth", b"1", b"-maxdepth", number(depth), b"-type", b"f",
                    b"-size", b"-" + number(n + 1), b"-print0")
            selected = [p for p, content in files if p.count(b"/") <= depth and len(content) <= n]
        return Fixture(args, nul(selected), files=files, dirs=(b"t", b"t/sub"), unordered=True)
    path = b"/" + tag
    if kind in ("bad-header", "bad-number"):
        bad = draw.one([b"X-Name : " + tag, b"X: " + tag + b"\r\nX: y", b"Host: 127.0.0.1"])
        args = ((b"-H", bad) if kind == "bad-header" else
                (b"--max-redirs", number(101 + draw.below(10000))))
        return Fixture(args, status=2, exchange=Exchange(path, b"", connect=False))
    data = draw.data(1 + draw.below(90))
    wire = reply(length(data), data)
    if kind == "post":
        args = (draw.one([b"--data-binary", b"-d"]), tag, b"-X", b"POST")
        return Fixture(args, data, exchange=Exchange(path, wire, b"POST", tag))
    header = draw.one([(b"-H", b"X-Public: " + tag), (b"-HX-Public: " + tag,)])
    args = (*header, b"-XGET", b"--max-filesize=" + number(len(data)),
            b"--expect-digest", b"sha256:" + sha256(data).hexdigest().encode())
    return Fixture(args, data, exchange=Exchange(path, wire, header=tag))



def length(data):
    return b"Content-Length: " + number(len(data))


def reply(fields, body=b"", status=b"200 OK"):
    return b"HTTP/1.1 " + status + b"\r\n" + fields + b"\r\n\r\n" + body


def framing(draw, kind):
    path = b"/probe/" + draw.token()
    data = draw.data(2 + draw.below(1023))
    fields = length(data)
    size = b"%X" % len(data)
    chunked = b"Transfer-Encoding: Chunked"
    interim = b"HTTP/1.1 103 Early Hints\r\nX-Phase: " + draw.token() + b"\r\n\r\n"
    method, args, expected, status = b"GET", (), b"", 0
    if kind in ("length", "exact-cap", "body-limit"):
        wire = reply(draw.one([fields, b"cOnTeNt-LeNgTh:\t" + number(len(data)) + b" "]), data)
        if kind == "body-limit":
            args, status = (b"--max-filesize", number(draw.below(len(data)))), 63
        else:
            expected = data
            if kind == "exact-cap":
                args = (b"--max-filesize", number(len(data)))
    elif kind in ("chunked", "extensions"):
        n = 1 + draw.below(len(data) - 1)
        ext = b';tag="' + draw.token() + b'"' if kind == "extensions" else b""
        chunks = b"".join(b"%x" % len(part) + ext + b"\r\n" + part + b"\r\n"
                          for part in (data[:n], data[n:]))
        wire, expected = reply(chunked, chunks + b"0\r\nX-End: " + draw.token() + b"\r\n\r\n"), data
    elif kind in ("close", "close-empty"):
        expected = data if kind == "close" else b""
        wire = reply(b"Connection: close", expected)
    elif kind == "head":
        args, method, wire = (b"-I",), b"HEAD", reply(fields)
        expected = wire
    elif kind == "no-content":
        wire = reply(b"X-Tag: " + draw.token(), status=b"204 No Content")
    elif kind == "interim":
        wire, expected = interim + reply(fields, data), data
    elif kind == "interim-only":
        wire, status = interim, 18
    elif kind in ("short-length", "short-chunk"):
        expected, status = data[:draw.below(len(data))], 18
        wire = (reply(fields, expected) if kind == "short-length" else
                reply(chunked, size + b"\r\n" + expected))
    elif kind == "bad-chunk-size":
        bad = draw.one([b"+" + size, size + b";", b"g" + size, b"0x" + size, b'1;foo="'])
        wire, status = reply(chunked, bad + b"\r\n"), 8
    elif kind in ("missing-zero", "bad-chunk-end", "forbidden-trailer"):
        ending = {"missing-zero": b"\r\n", "bad-chunk-end": b"!",
                  "forbidden-trailer": b"\r\n0\r\nContent-Length: 0\r\n\r\n"}[kind]
        wire = reply(chunked, size + b"\r\n" + data + ending)
        status, expected = (18 if kind == "missing-zero" else 8), data
    elif kind == "conflicting-length":
        wrong = b"content-length: " + number(len(data) + draw.below(99) + 1)
        wire, status = reply(fields + b"\r\n" + wrong, data), 8
    elif kind == "te-and-length":
        pair = draw.one([(fields, chunked), (chunked, fields)])
        wire, status = reply(b"\r\n".join(pair), data), 8
    elif kind == "bad-field":
        bad = draw.one([b"X-Test : ", b"X\x00Name: ", b"X: ok\r\n ", b"X: x\nY: "])
        wire, status = reply(bad + draw.token() + b"\r\n" + fields, data), 8
    elif kind == "length-overflow":
        wire, status = reply(b"Content-Length: " + number(2**64 + len(data))), 8
    elif kind == "http-fail":
        wire, status, args = reply(fields, data, b"404 Not Found"), 22, (b"--fail",)
    elif kind in ("line-limit", "aggregate-limit"):
        n = 8193 + draw.below(50) if kind == "line-limit" else 7500 + draw.below(300)
        field = b"X-Data: " + b"x" * n
        wire, status = reply(b"\r\n".join([field] * (1 if kind == "line-limit" else 9))), 63
    else:
        raise ValueError(kind)
    # TCP may coalesce sends. These are application write boundaries only.
    cuts = tuple(sorted({1 + draw.below(len(wire) - 1) for _ in range(draw.below(5))}))
    return Fixture(args, expected, status, exchange=Exchange(path, wire, method, cuts=cuts))


def paths(draw, kind):
    tail = b"x" + draw.data(1 + draw.below(20)).replace(b"\0", b"_").replace(b"/", b"!")
    names = tuple(x + tail for x in (b"-", b".", b"\n", b"\xff", b"\t\\", b" ", b"\x01\x7f"))
    names += (b"x" * (255 - len(tail)) + tail,)
    if kind in ("output", "keep-old"):
        name, data = names[2], draw.data(17 + draw.below(64))
        success = kind == "output"
        wire = reply(length(data), data if success else data[:-1])
        return Fixture((b"--atomic-output", b"-o", name), status=0 if success else 18,
                       files=((name, b"old"),), published=(name, data if success else b"old"),
                       exchange=Exchange(b"/" + draw.token(), wire))
    if kind == "filenames":
        files = tuple((name, b"zero\nhit\n") for name in names)
        operands = (names[2], names[0], names[-1], names[2], names[3])
        return Fixture((b"-Hn", b"-e", b"hit", b"--", *operands),
                       b"".join(p + b":2:hit\n" for p in operands), files=files)
    if kind == "long-component":
        return Fixture((b"--zero", b"--", b"y" * 255 + tail), status=2)
    if kind in ("max-path", "over-limit"):
        # Multiple slashes change the operand spelling while keeping it local.
        size = 4095 if kind == "max-path" else 4096
        leaf = names[3]
        operand = b"t" + b"/" * (size - len(leaf) - 1) + leaf
        setup = dict(dirs=(b"t",), files=((b"t/" + leaf, b""),))
        if kind == "max-path":
            return Fixture((b"--zero", operand), operand + b"\0", **setup)
        return Fixture((operand, b"-print0"), status=1, **setup)
    if kind == "missing":
        return Fixture((b"-P", b"missing-" + tail, b"-print0"), status=1)
    if kind in ("bytes", "escaped", "repeat-root", "glob"):
        paths = tuple(b"t/" + name for name in names)
        setup = dict(dirs=(b"t",), files=tuple((p, b"") for p in paths))
        if kind in ("bytes", "escaped"):
            args = (b"-A", b"--zero", b"t") if kind == "bytes" else (b"-1A", b"t")
            return Fixture(args, listing(names, kind == "bytes"), **setup)
        if kind == "repeat-root":
            return Fixture((b"t", b"t", b"-print0"), nul((b"t", *paths) * 2), unordered=True, **setup)
        selected = [p for p in paths if p[2] >= 128]
        return Fixture((b"t", b"-name", b"[\x80-\xff]*", b"-print0"), nul(selected),
                       unordered=True, **setup)

    leaf = names[3]
    dirs = (b"t", b"t/d")
    links = ((b"t/link", b"." if kind == "cycle" else b"d"),)
    files = ((b"t/d/" + leaf, b""),)
    setup = dict(dirs=dirs, files=files, links=links)
    if kind == "recursive":
        return Fixture((b"-RA", b"--zero", b"t"), nul([b"t/d", b"t/link", files[0][0]]), **setup)
    if kind == "symlink-slash":
        return Fixture((b"t/link" + b"/" * (1 + draw.below(6)),), status=2, **setup)
    if kind == "root-link":
        root = b"t/link" + b"/" * (1 + draw.below(6))
        return Fixture((b"-P", root, b"-type", b"l", b"-print0"), nul([root]), **setup)
    if kind in ("cycle", "follow-alias"):
        paths = [*dirs, files[0][0]]
        if kind == "follow-alias":
            paths += [b"t/link", b"t/link/" + leaf]
        return Fixture((b"-L", b"t", b"-print0"), nul(paths), int(kind == "cycle"),
                       unordered=True, **setup)
    raise ValueError(kind)



def _generate(target, seed, index):
    if target not in CATEGORIES or type(seed) is not int or type(index) is not int or index < 0:
        raise ValueError("invalid public recipe coordinates")
    category = CATEGORIES[target][index % len(CATEGORIES[target])]
    tool, kind = category.split(".", 1)
    draw = Draw(target, seed, index)
    if target == CLI:
        fixture = arguments(draw, tool, kind)
    elif target == PATHS:
        fixture = paths(draw, kind)
    else:
        fixture = framing(draw, kind)
    # Bind the concrete input and oracle. The actual ephemeral port is the
    # only dynamic value and is checked against the listener at execution.
    encoded = json.dumps(asdict(fixture), default=bytes.hex, sort_keys=True, separators=(",", ":"))
    recipe = dict(version=1, target=target, seed=seed, index=index, tool=tool, category=category,
                  fixture_sha256=sha256(encoded.encode()).hexdigest())
    return recipe, fixture


def case(target: str, seed: int, index: int) -> dict:
    return _generate(target, seed, index)[0]


def _local(root, name):
    if not name or any(x in (b"", b".", b"..") for x in name.split(b"/")) or b"\0" in name:
        raise ValueError("bad work tree component")
    return os.path.join(os.fsencode(root), name)


def _prepare(work, f):
    if work.is_symlink() or not work.is_dir() or any(work.iterdir()):
        raise ValueError("expected exclusive empty fixture directory")
    for d in f.dirs:
        os.mkdir(_local(work, d))
    for name, data in f.files:
        with open(_local(work, name), "xb") as output:
            output.write(data)
    for name, dest in f.links:
        if dest != b".":
            _local(work, dest)
        os.symlink(dest, _local(work, name))


def _arguments(f, port):
    if not f.exchange:
        return f.args
    url = b"http://127.0.0.1:" + number(port) + f.exchange.path
    return (*f.args, url)


def _inputs(f, argv):
    # Charge argument terminators and each raw path once per creation.
    parts = [nul(argv), f.stdin, nul(f.dirs)]
    for path, contents in f.files:
        parts.extend((path + b"\0", contents))
    for path, dest in f.links:
        parts.append(nul((path, dest)))
    if f.exchange:
        parts.append(f.exchange.wire)
    size = sum(map(len, parts))
    if size > MAX_BYTES:
        raise ValueError("case exceeds catalog cap")
    return size


def _remaining(deadline):
    left = deadline - monotonic()
    if left <= 0:
        raise TimeoutError("loopback fixture deadline")
    return left


def _request(conn, port, exchange, deadline):
    buf = bytearray()
    while b"\r\n\r\n" not in buf:
        conn.settimeout(_remaining(deadline))
        data = conn.recv(4096)
        if not data or len(buf) + len(data) > 65536:
            return "incomplete-or-large"
        buf.extend(data)
    header, body = bytes(buf).split(b"\r\n\r\n", 1)
    line, *rows = header.split(b"\r\n")
    if line != exchange.method + b" " + exchange.path + b" HTTP/1.1":
        return "request-line"
    fields = {}
    for row in rows:
        key, colon, value = row.partition(b":")
        if not key or not colon or b"\r" in row or b"\n" in row:
            return "malformed-field"
        fields.setdefault(key.lower(), []).append(value.strip(b" \t"))
    if fields.get(b"host") != [b"127.0.0.1:" + number(port)]:
        return "authority"
    if fields.get(b"accept-encoding") != [b"identity"] or b"transfer-encoding" in fields:
        return "encoding"
    if fields.get(b"content-length", [b"0"]) != [number(len(exchange.upload))]:
        return "request-length"
    if exchange.header and fields.get(b"x-public") != [exchange.header]:
        return "custom-header"
    while len(body) < len(exchange.upload):
        conn.settimeout(_remaining(deadline))
        data = conn.recv(4096)
        if not data:
            break
        body += data
    return "valid" if body == exchange.upload else "upload"


def _serve(listener, process, exchange, deadline):
    # A parser rejection must not connect. A crash before connect must be
    # visible as a signal rather than misclassified as a server timeout.
    while True:
        finished = process.poll() is not None
        listener.settimeout(0 if finished else min(0.005, _remaining(deadline)))
        try:
            conn, _ = listener.accept()
            break
        except BlockingIOError:
            return "none"
        except TimeoutError:
            continue
    with conn:
        if not exchange.connect:
            return "unexpected"
        try:
            report = _request(conn, listener.getsockname()[1], exchange, deadline)
        except ConnectionResetError:
            return "reset-request"
        start = 0
        for stop in (*exchange.cuts, len(exchange.wire)):
            conn.settimeout(_remaining(deadline))
            try:
                conn.sendall(exchange.wire[start:stop])
            except (BrokenPipeError, ConnectionResetError):
                # An invalid response may be rejected before its last write.
                # A success still needs the complete body and correct exit.
                break
            start = stop
    return report


def _execute(binary, f, work):
    options = dict(cwd=work, env={"LC_ALL": "C"}, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if not f.exchange:
        result = subprocess.run([binary, *f.args], input=f.stdin, **options, timeout=TIMEOUT)
        return result, "none", f.args
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen(2)
        argv = _arguments(f, listener.getsockname()[1])
        deadline = monotonic() + TIMEOUT
        with subprocess.Popen([binary, *argv], stdin=subprocess.DEVNULL, **options) as proc:
            try:
                request = _serve(listener, proc, f.exchange, deadline)
                out, err = proc.communicate(timeout=_remaining(deadline))
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait()
            listener.setblocking(False)
            try:
                extra, _ = listener.accept()
            except BlockingIOError:
                pass
            else:
                extra.close()
                request = "extra-connection"
            return subprocess.CompletedProcess(proc.args, proc.returncode, out, err), request, argv


def _result(status, data, diagnostic, request, unordered):
    # Preserve multiplicity. An unterminated record can never equal a valid
    # NUL sequence, even when it would be last after sorting.
    if unordered and data.endswith(b"\0"):
        data = nul(sorted(data[:-1].split(b"\0")))
    return dict(exit=status, diagnostic=diagnostic, request=request, stdout_bytes=len(data),
                stdout_sha256=sha256(data).hexdigest())


def run(recipe: dict, binaries: dict[str, Path], work: Path) -> dict:
    canonical, f = _generate(recipe["target"], recipe["seed"], recipe["index"])
    if canonical != recipe:
        raise ValueError("stale or changed public recipe")
    binary = binaries[canonical["tool"]]
    if not binary.is_absolute():
        raise ValueError("only trusted absolute tool paths are supported")
    _inputs(f, _arguments(f, 65535))
    _prepare(work, f)
    result, request, argv = _execute(binary, f, work)
    expected_request = "valid" if f.exchange and f.exchange.connect else "none"
    expected = _result(f.status, f.stdout, f.status >= 2 or (f.status == 1 and canonical["tool"] != "lgrep"),
                       expected_request, f.unordered)
    observed = _result(result.returncode, result.stdout,
                       bool(result.stderr.strip()) if expected["diagnostic"] else bool(result.stderr),
                       request, f.unordered)
    if f.published:
        name, content = f.published
        path = _local(work, name)
        expected.update(publication=sha256(content).hexdigest(), only_output=True)
        observed["only_output"] = os.listdir(os.fsencode(work)) == [name]
        if os.path.islink(path) or not os.path.isfile(path):
            observed["publication"] = "missing-or-invalid"
        else:
            with open(path, "rb") as output:
                observed["publication"] = sha256(output.read(MAX_BYTES + 1)).hexdigest()
    return dict(matched=expected == observed, category=canonical["category"], expected=expected,
                observed=observed, input_bytes=_inputs(f, argv), signal=max(0, -result.returncode))
