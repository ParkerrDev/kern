"""Public negative language tests and loopback-only synthetic bearer controls."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse
import hashlib
import json
import socket
import ssl
import subprocess
import tempfile

MARK = b"test-only.19_-~+/=="
HEADER = b"Authorization: Bearer "


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def check_language(work):
    bad = [
        "number(1,key);", "byte(2,key);", "write(1,key,0,1);", "key=0;",
        "let copied=key; number(2,copied);", "buf0[0]=key;", "number(1,key[0]);",
        "if key==key {return 1;}", "let x=len(key);number(1,x);",
        "number(2,bit(key,255));", "return key;",
        "try net(4,key,1,0) else {return 2;}", "try bearer(buf0,buf0,10) else {return 2;}",
        "try let x=bearer(key,buf0,10) else {return 2;}", "f(key);",
    ]
    body = "task net {secret key; buf buf0[80]; proc f(x){return x;} proc main(){"
    valid = "try bearer(key,buf0,0) else {return errno();} return f(0);}}"
    path = work / "input.kn"
    checks = 0
    for arch in ("x86_64", "aarch64"):
        command = ["./kern-cross", "--json", "check", path, "--target", arch, "--io", "--net"]
        path.write_text(body + valid)
        subprocess.run(command, capture_output=True, check=True, timeout=5)
        for src in ([body + case + valid for case in bad] +
                    [body.replace("secret key;", "secret extra; secret key;") + valid]):
            path.write_text(src)
            r = subprocess.run(command, capture_output=True, timeout=5)
            require(r.returncode == 1 and json.loads(r.stderr)["code"] == "E82",
                    (src, r.stderr[:200]))
            checks += 1
    return checks


def url(server, path="/"):
    return f"https://127.0.0.1:{server.getsockname()[1]}{path}"


def answer(server, context, redirect):
    data = bytearray()
    with server.accept()[0] as conn, context.wrap_socket(conn, server_side=True) as tls:
        tls.settimeout(6)
        while b"\r\n\r\n" not in data and len(data) < 8192:
            piece = tls.recv(4096)
            if not piece:
                return bytes(data)
            data.extend(piece)
        if redirect:
            tls.sendall(b"HTTP/1.1 302 Found\r\nLocation: " + redirect.encode() +
                        b"\r\nContent-Length: 0\r\n\r\n")
        else:
            tls.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\nok")
    return bytes(data)


def exchange(runner, cert, context, token, accept, redirect=None):
    with (socket.create_server(("127.0.0.1", 0)) as first,
          socket.create_server(("127.0.0.1", 0)) as second, ThreadPoolExecutor(1) as pool):
        first.settimeout(5)
        second.settimeout(5)
        destination = second if redirect == "cross" else first
        location = url(destination, "/next") if redirect else None
        response = pool.submit(answer, first, context, location)
        if redirect:
            follow = pool.submit(answer, destination, context, None)
        result = subprocess.run([*runner, "--bearer-stdin", "-L", "--cacert", cert, url(first)],
                                input=token, capture_output=True, timeout=9)
        request = response.result(timeout=6)
        require(MARK not in result.stderr + result.stdout, "token in process output")
        if accept:
            require(result.returncode == 0 and result.stdout == b"ok" and not result.stderr,
                    ("unexpected status", result.returncode, result.stderr[:65]))
            expected = HEADER + token.removesuffix(b"\n")
            require(request.split(b"\r\n").count(expected) == 1 and request.count(HEADER) == 1,
                    "incorrect authorization")
            if redirect:
                next_request = follow.result(timeout=6)
                require(next_request.startswith(b"GET /next HTTP/1.1\r\n") and
                        MARK not in next_request and b"authorization:" not in next_request.lower(),
                        "credential released again")
        else:
            require(result.returncode == 2 and not request and not result.stdout, "invalid input released")


def exercise(runner, work):
    cert = work / "server.crt"
    key = work / "server.key"
    subprocess.run(["openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt",
                    "ec_paramgen_curve:prime256v1", "-sha256", "-noenc", "-days", "2",
                    "-subj", "/CN=localhost", "-addext", "subjectAltName=IP:127.0.0.1",
                    "-keyout", key, "-out", cert], check=True, capture_output=True, timeout=12)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(cert, key)
    # A rejected token closes without sending HTTP. Suppress post-handshake ticket writes.
    ctx.num_tickets = 0
    count = 0
    for route in (None, "same", "cross"):
        exchange(runner, cert, ctx, MARK + b"\n", True, route)
        count += 1
    for valid in (b"a", b"A"*1024, b"9"*1024+b"\n"):
        exchange(runner, cert, ctx, valid, True)
        count += 1
    for invalid in (b"", b"\n", b"=", b"abc=more", b"x\0", b"x\r\ny", b"x y",
                    b"x,", b"\xff", b"x\n\n", b"a"*1025, MARK+b"\r\nSpoof: injected"):
        exchange(runner, cert, ctx, invalid, False)
        count += 1
    with socket.create_server(("127.0.0.1", 0)) as server:
        for flags in ([url(server).replace("https:", "http:")], ["--bearer-stdin", url(server)],
                      ["-H", "Foo: value", url(server)], ["--data-binary", "@-", url(server)],
                      ["--data-binary", "@" + str(cert), url(server)]):
            r = subprocess.run([*runner, "--bearer-stdin", *flags],
                               input=MARK, capture_output=True, timeout=6)
            require(r.returncode == 2 and not r.stdout and MARK not in r.stderr, "invalid option mix")
            count += 1
        server.setblocking(False)
        try:
            server.accept()[0].close()
        except BlockingIOError:
            return count
        raise AssertionError("unexpected connection")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("--sysroot", type=Path)
    parser.add_argument("--language", action="store_true")
    opts = parser.parse_args()
    cmd = ["qemu-aarch64-static", "-L", opts.sysroot] if opts.sysroot else []
    with tempfile.TemporaryDirectory(prefix="kern-bearer-") as tmp:
        work = Path(tmp)
        checks = check_language(work) if opts.language else 0
        cases = exercise([*cmd, opts.binary], work)
        print(json.dumps(dict(scored=False, emulated=bool(cmd), compiler_negatives=checks,
                              binary_sha256=hashlib.sha256(opts.binary.read_bytes()).hexdigest(),
                              transport_cases=cases)))
