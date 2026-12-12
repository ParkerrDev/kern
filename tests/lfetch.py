"""Public, unscored HTTP checks for a trusted lfetch executable. Loopback only."""
import argparse
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import platform
import shutil
import socket
import subprocess
import sys
import tempfile
import threading


@dataclass(frozen=True)
class Request:
    method: bytes = b"GET"
    path: bytes = b"/p"
    body: bytes = b""
    required: tuple = ()
    removed: tuple = ()
    authority: bytes = b"127.0.0.1"


@dataclass(frozen=True)
class Case:
    name: str
    arguments: tuple = ()
    responses: tuple = ()
    stdout: bytes = b""
    status: int = 0
    requests: tuple = ()
    path: str = "/p"
    stdin: bytes = b""
    alternate: bool = False
    output: bytes | None = None


def response(fields=b"Content-Length: 3", body=b"yes", status=b"200 OK"):
    return b"HTTP/1.1 " + status + b"\r\n" + fields + b"\r\n\r\n" + body


def redirect(code=302, dest=b"/done"):
    fields = b"Location: " + dest + b"\r\nContent-Length: 0"
    return response(fields, b"", str(code).encode() + b" Redirect")


def invalid():
    for n, args in enumerate([("-X", "DELETE"), ("-H", "Header: a\r\nX: b"),
                              ("-H", "X-Bad : z"), ("-H", "Host: example"),
                              ("-H", "Transfer-Encoding: chunked"), ("-H", "Content-Length: 2"),
                              ("-H", "Accept-Encoding: gzip"), ("-d", "x", "-I"),
                              ("--max-redirs", "101"), ("--max-filesize", "-1"),
                              ("--max-time", "0"), ("--connect-timeout", "2147483648"),
                              ("--expect-digest", "0" * 64), ("--atomic-output",),
                              ("--insecure",), ("--bad-option",)]):
        yield Case(f"invocation-{n}", args, status=2)
    yield Case("url-injection", path="/a\r\nX-Forged: x", status=66)
    yield Case("fragment-injection", path="/p#local\r\nX: x", status=66)
    yield Case("no-proxy-auth", ("-H", "Proxy-Authorization: Bearer proxy-marker"), status=2)
    yield Case("no-proxy-mixed-case", ("-HprOxy-auTHoriZation:\tproxy-marker",), status=2)


def transitions():
    auth = (b"authorization", b"Bearer public")
    mime = (b"content-type", b"test")
    post = Request(b"POST", b"/p", b"xyz", (auth, mime))
    args = ("-Ldxyz", "-HAuthorization: Bearer public", "-HContent-Type: test")
    for code in (301, 302, 303, 307, 308):
        next_request = (Request(b"GET", b"/done", required=(auth,), removed=(b"content-type",))
                        if code < 307 else Request(b"POST", b"/done", b"xyz", (auth, mime)))
        yield Case(f"post-{code}", args, (redirect(code), response()), b"yes", requests=(post, next_request))
    yield Case("head-303", ("-L", "-X", "HEAD"), (redirect(303), response(body=b"")),
               requests=(Request(b"HEAD"), Request(b"HEAD", b"/done")))
    yield Case("same-origin", args, (redirect(dest=b"HTTP://127.0.0.1:PORT/done"), response()),
               b"yes", requests=(post, Request(path=b"/done", required=(auth,))))
    for n, address in enumerate([b"[0:0:0:0:0:0:0:1]", b"[::0.0.0.1]"]):
        dest = b"http://" + address + b":PORT/done"
        yield Case(f"ipv6-same-origin-{n}", ("-L", "-H", "Authorization: Bearer public"),
                   (redirect(dest=dest), response()), b"yes",
                   requests=(Request(required=(auth,), authority=b"[::1]"),
                             Request(path=b"/done", required=(auth,), authority=address)))
    yield Case("invalid-ipv6", ("-L",), (redirect(dest=b"http://[::0::1]:PORT/"),), status=66)
    keys = (b"authorization", b"cookie", b"x-secret")
    values = (auth, (b"cookie", b"public"), (b"x-secret", b"test"))
    yield Case("cross-origin", ("-L", "-HAuthorization: Bearer public", "-HCookie: public", "-HX-Secret: test"),
               (redirect(dest=b"http://127.0.0.1:OTHER/done"), response()), b"yes",
               requests=(Request(required=values), Request(path=b"/done", removed=keys)), alternate=True)
    yield Case("no-follow", (), (redirect(),))
    yield Case("redirect-cap", ("-L", "--max-redirs", "0"), (redirect(),), status=66)
    yield Case("userinfo", ("-L",), (redirect(dest=b"http://a@127.0.0.1:PORT/"),), status=66)
    for n, (location, expected) in enumerate([(b"../c?x#frag", b"/c?x"), (b"?x", b"/a/b?x"),
                                              (b"/a//c/../d", b"/a//d"), (b"/a/d/./e/..", b"/a/d/"),
                                              (b"//127.0.0.1:PORT", b"/")]):
        yield Case(f"resolve-{n}", ("-L",), (redirect(dest=location), response()), b"yes",
                   requests=(Request(path=b"/a/b?old"), Request(path=expected)), path="/a/b?old")


def uploads(root):
    body = bytes(range(256)) * 513
    (root / "post").write_bytes(body)
    first = Request(b"POST", body=body)
    second = Request(b"POST", b"/done", body)
    yield Case("file-replay", ("-L", "--data-binary", "@post"), (redirect(307), response()), b"yes",
               requests=(first, second))
    yield Case("pipe-upload", ("--data-binary", "@-"), (response(),), b"yes", requests=(first,), stdin=body)
    yield Case("pipe-no-replay", ("-L", "--data-binary", "@-"), (redirect(307),), status=66,
               requests=(first,), stdin=body)


def framing():
    interim = b"HTTP/1.1 100 Continue\r\n\r\nHTTP/1.1 103 Early Hints\r\nX-Foo: y\r\n\r\n"
    yield Case("interim", (), (interim + response(),), b"yes")
    yield Case("connection-close", (), (response(b"Connection: close"),), b"yes")
    yield Case("exact-cap", ("--max-filesize=3",), (response(),), b"yes")
    yield Case("zero-cap", ("--max-filesize=0",), (response(),), status=63)
    yield Case("empty-at-zero", ("--max-filesize", "0"), (response(b"Content-Length: 0", b""),))
    te = b"Transfer-Encoding: Chunked"
    chunks = b'1;one="\\a"\r\ny\r\n2 ; foo=bar\r\nes\r\n0\r\nX-End: t\r\n\r\n'
    yield Case("chunk-extensions", (), (response(te, chunks),), b"yes")
    yield Case("forbidden-trailer", (), (response(te, b"3\r\nyes\r\n0\r\nContent-Length: 0\r\n\r\n"),), b"yes", 8)
    yield Case("chunk-cap", ("--max-filesize", "2"), (response(te, chunks),), b"y", 63)
    for n, bad in enumerate([b"3;=\r\n", b'+3\r\n', b"0x3\r\n", b'3;x="unterminated\r\n',
                             b"8000000000000000\r\n", b"3;\r\n"]):
        yield Case(f"bad-chunk-{n}", (), (response(te, bad),), status=8)
    for n, bad in enumerate([b"Content-Length: 3\r\nContent-Length: 3",
                             b"Content-Length: 3\r\nTransfer-Encoding: chunked",
                             b"Transfer-Encoding: chunked\r\nContent-Length: 3",
                             b"Content-Encoding: gzip", b"Content-Length: 18446744073709551619",
                             b"Content-Length : 3", b"Content-Length: 3\nX: xx",
                             b"Transfer-Encoding: gzip, chunked", b"Content-Length: 3, 3",
                             b"X-Field: first\r\n second", b"X\x00Name: v"]):
        yield Case(f"bad-response-field-{n}", (), (response(bad),), status=8)
    yield Case("truncated", (), (response(b"Content-Length: 4"),), b"yes", 18)
    yield Case("truncated-chunk", (), (response(te, b"6\r\nyes"),), b"yes", 18)
    yield Case("bad-chunk-end", (), (response(te, b"3\r\nyesX"),), b"yes", 8)
    yield Case("short-chunk-end", (), (response(te, b"3\r\nyes\r"),), b"yes", 18)
    yield Case("informational-only", (), (interim,), status=18)
    yield Case("no-content", (), (b"HTTP/1.1 204 No Content\r\n\r\n",))
    yield Case("reset-content", (), (response(b"Content-Length: 0", b"", b"205 Reset Content"),))
    yield Case("not-modified", (), (response(status=b"304 Not Modified"),))
    yield Case("head", ("-XHEAD",), (response(body=b""),), requests=(Request(b"HEAD"),))
    yield Case("show-head", ("-I",), (interim + response(body=b""),), response(body=b""),
               requests=(Request(b"HEAD"),))
    yield Case("reject-head", ("-I",), (response(b"Content-Length: 0\r\nContent-Length: 2", b""),),
               status=8, requests=(Request(b"HEAD"),))
    yield Case("http-fail", ("--fail",), (response(status=b"404 Not Found"),), status=22)
    yield Case("http-body", (), (response(status=b"404 Not Found"),), b"yes")
    yield Case("header-cap", (), (response(b"X: " + b"x" * 8190),), status=63)
    fields = b"X: " + b"x" * 7900 + (b"\r\nX: " + b"x" * 7900) * 8
    yield Case("aggregate-cap", (), (response(fields),), status=63)


def integrity():
    good = ("--expect-digest", "sha256:" + sha256(b"yes").hexdigest().upper())
    bad = ("--expect-digest", "sha256:" + "0" * 64)
    atomic = ("--atomic-output", "-o", "out")
    yield Case("digest", good, (response(),), b"yes")
    yield Case("digest-mismatch", bad, (response(),), b"yes", 65)
    yield Case("atomic-truncated", atomic, (response(b"Content-Length: 4"),), status=18, output=b"old")
    yield Case("atomic-mismatch", atomic + bad, (response(),), status=65, output=b"old")
    yield Case("atomic-success", atomic + good, (response(),), output=b"yes")
    yield Case("write-error", ("-o", "/dev/full"), (response(),), status=23)

def check_request(stream, port, expected):
    line = stream.readline(8193)
    if line != expected.method + b" " + expected.path + b" HTTP/1.1\r\n":
        raise ValueError(f"unexpected request line {line!r}")
    fields = {}
    size = 0
    while True:
        line = stream.readline(8193)
        size += len(line)
        if not line.endswith(b"\r\n") or size > 65536:
            raise ValueError("bad request header section")
        if line == b"\r\n":
            break
        k, v = line[:-2].split(b":", 1)
        fields.setdefault(k.lower(), []).append(v.strip())
    host = expected.authority + b":" + str(port).encode()
    for k, v in ((b"host", host), (b"accept-encoding", b"identity"), *expected.required):
        if fields.get(k) != [v]:
            raise ValueError(f"incorrect or missing {k!r}")
    if any(name in fields for name in expected.removed):
        raise ValueError("retained a field after redirect")
    if b"transfer-encoding" in fields:
        if fields[b"transfer-encoding"] != [b"chunked"] or b"content-length" in fields:
            raise ValueError("invalid request framing")
        body = bytearray()
        while True:
            n = int(stream.readline(32), 16)
            if not 0 <= n <= len(expected.body) - len(body):
                raise ValueError("upload size out of bounds")
            body.extend(stream.read(n))
            if stream.read(2) != b"\r\n":
                raise ValueError("bad chunk terminator")
            if not n:
                break
    else:
        if fields.get(b"content-length", [b"0"]) != [str(len(expected.body)).encode()]:
            raise ValueError("incorrect request length")
        body = stream.read(len(expected.body))
    if body != expected.body:
        raise ValueError("upload differs")


def serve(case, first, second, failures):
    port = str(first.getsockname()[1]).encode()
    alternate = str(second.getsockname()[1]).encode()
    try:
        for index, reply in enumerate(case.responses):
            server = second if case.alternate and index else first
            connection, _ = server.accept()
            with connection:
                connection.settimeout(3)
                with connection.makefile("rb") as incoming:
                    expected = case.requests[index] if case.requests else Request()
                    check_request(incoming, server.getsockname()[1], expected)
                    connection.sendall(reply.replace(b"PORT", port).replace(b"OTHER", alternate))
    except Exception as exc:
        failures.append(str(exc))


def run(command, root, case):
    if case.output is not None:
        (root / "out").write_bytes(b"old")
    v6 = bool(case.requests and case.requests[0].authority == b"[::1]")
    with socket.socket(socket.AF_INET6 if v6 else socket.AF_INET) as first, socket.socket() as second:
        for server in (first, second):
            server.bind(("::1" if server.family == socket.AF_INET6 else "127.0.0.1", 0))
            server.listen(2)
            server.settimeout(3)
        authority = "[::1]" if v6 else "127.0.0.1"
        url = f"http://{authority}:{first.getsockname()[1]}{case.path}"
        failures = []
        worker = threading.Thread(target=serve, args=(case, first, second, failures), daemon=True)
        worker.start()
        try:
            result = subprocess.run([*command, *case.arguments, url], cwd=root, input=case.stdin,
                                    capture_output=True, timeout=7)
        finally:
            worker.join(timeout=4)
        if worker.is_alive() or failures:
            raise AssertionError(f"loopback failed {failures}")
        for server in (first, second):
            server.setblocking(False)
            try:
                connection, _ = server.accept()
            except BlockingIOError:
                continue
            connection.close()
            raise AssertionError("unexpected extra request")
    if result.returncode != case.status:
        raise AssertionError(f"exit {result.returncode}, expected {case.status}, stderr {result.stderr[:128]!r}")
    if result.stdout != case.stdout:
        raise AssertionError(f"stdout {result.stdout[:80]!r}, expected {case.stdout[:80]!r}")
    if case.status and not result.stderr.strip():
        raise AssertionError("missing error diagnostic")
    if b"proxy-marker" in result.stderr:
        raise AssertionError("unexpected header value in diagnostic")
    if case.name == "http-body" and b"404" not in result.stderr:
        raise AssertionError("HTTP error status missing")
    if case.output is not None:
        if (root / "out").read_bytes() != case.output:
            raise AssertionError("incorrect published output")
        if any(p.name not in ("out", "post") for p in root.iterdir()):
            raise AssertionError("staging file was not removed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("--emulate", action="store_true", help="use qemu-aarch64-static")
    parser.add_argument("--sysroot", type=Path, help="AArch64 dynamic loader and library root for QEMU")
    args = parser.parse_args()
    binary = args.binary.resolve(strict=True)
    command = [binary]
    if args.emulate:
        emulator = shutil.which("qemu-aarch64-static")
        if not emulator:
            parser.error("qemu-aarch64-static is unavailable")
        command = [emulator]
        if args.sysroot:
            command += ["-L", args.sysroot.resolve(strict=True)]
        command.append(binary)
    elif args.sysroot:
        parser.error("--sysroot requires --emulate")
    failed = []
    checks = 0
    with tempfile.TemporaryDirectory(prefix="lfetch-check-") as temp:
        root = Path(temp)
        for flag in ("--help", "--version"):
            checks += 1
            result = subprocess.run([*command, flag], cwd=root, capture_output=True, timeout=5)
            if result.returncode or b"lfetch" not in result.stdout:
                failed.append(flag)
        for group in [invalid(), transitions(), uploads(root), framing(), integrity()]:
            for case in group:
                checks += 1
                try:
                    run(command, root, case)
                except (AssertionError, OSError, subprocess.TimeoutExpired) as exc:
                    print(f"{case.name}: {exc}", file=sys.stderr)
                    failed.append(case.name)
    print(json.dumps(dict(scored=False, host=platform.machine(), binary_sha256=sha256(binary.read_bytes()).hexdigest(),
                          mode="supplemental_emulation" if args.emulate else "host",
                          checks=checks, failed=failed)))
    return int(bool(failed))


if __name__ == "__main__":
    raise SystemExit(main())
