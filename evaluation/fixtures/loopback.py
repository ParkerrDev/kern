"""Local HTTP/1.1 responder with an independently checked request transcript."""
from contextlib import contextmanager
from dataclasses import dataclass, field
from hashlib import sha256, shake_128
from pathlib import Path
import socket
import ssl
import struct
import threading
import transport
import time

from common import Plan, Unavailable, summary

CHUNK = 65536
HOST = "127.0.0.1"


@dataclass
class Endpoint:
    seed: int
    length: int = 23
    chunked: bool = False
    scheme: str = "http"
    method: str = "GET"
    upload: bytes = b""
    headers: dict = field(default_factory=dict)
    scenario: str = ""
    routes: tuple = ("/data",)
    delay_ms: int = 0
    host: str = HOST
    alternate: bool = False
    negative_tls: bool = False

    @property
    def authority(self):
        return f"[{self.host}]" if ":" in self.host else self.host

    def body(self):
        block = shake_128(f"kern-v1:{self.seed}".encode()).digest(CHUNK)
        for i in range(0, self.length, CHUNK):
            yield block[:self.length-i]

    def response(self, step):
        name = self.scenario
        if (name.startswith("redirect_") or self.alternate) and (step == 0 or name == "redirect_cycle"):
            dest = "/done" if name != "redirect_cycle" else "/data"
            if self.alternate:
                dest = f"http://{HOST}:SECOND/done"
            yield f"HTTP/1.1 302 Found\r\nLocation: {dest}\r\nContent-Length: 0\r\nConnection: close\r\n\r\n".encode()
            return
        first = b"HTTP/1.1 200 OK\r\nConnection: close\r\n"
        if name == "http_error_fail_mode":
            yield b"HTTP/1.1 404 Not Found\r\nContent-Length: 0\r\nConnection: close\r\n\r\n"
            return
        invalid = {
            "truncated_content_length": b"Content-Length: 20\r\n\r\nhello",
            "malformed_chunk": b"Transfer-Encoding: chunked\r\n\r\nx\r\n",
            "conflicting_framing": b"Content-Length: 0\r\nTransfer-Encoding: chunked\r\n\r\n0\r\n\r\n",
            "premature_eof": b"Transfer-Encoding: chunked\r\n\r\n4\r\nok",
            "oversized_header": b"X-Long: " + b"a" * 8193 + b"\r\nContent-Length: 0\r\n\r\n",
        }
        if name == "connection_reset":
            yield first + b"Content-Length: 8192\r\n\r\nhello"
            return
        if name in invalid:
            yield first + invalid[name]
            return
        framing = (b"Transfer-Encoding: chunked" if self.chunked
                   else f"Content-Length: {self.length}".encode())
        headers = first + framing + b"\r\n\r\n"
        if name == "fragmented_headers":
            for x in headers:
                yield bytes([x])
        else:
            yield headers
        if self.method == "HEAD":
            return
        for block in self.body():
            if self.chunked:
                yield f"{len(block):x}\r\n".encode() + block + b"\r\n"
            else:
                yield block
        if self.chunked:
            yield b"0\r\n\r\n"

    def request(self, conn, port, step):
        stream = conn.makefile("rb")
        with stream:
            expected = f"{self.method} {self.routes[step]} HTTP/1.1\r\n".encode()
            if stream.readline(8193) != expected:
                raise ValueError("request line differs")
            headers = {}
            used = 0
            while True:
                line = stream.readline(8193)
                if line == b"\r\n":
                    break
                used += len(line)
                if used > CHUNK or len(line) > 8192 or not line.endswith(b"\r\n"):
                    raise ValueError("invalid request header")
                key, value = line[:-2].decode("ascii").split(":", 1)
                headers.setdefault(key.lower(), []).append(value.strip())
            required = {"accept-encoding": "identity", "host": f"{self.authority}:{port}"}
            if self.alternate and step:
                if "authorization" in headers:
                    raise ValueError("cross-origin request retained the fixture header")
            else:
                required.update(self.headers)
            if any(headers.get(k) != [v] for k, v in required.items()):
                raise ValueError("required header missing or changed")
            if ("transfer-encoding" in headers or
                    headers.get("content-length", ["0"]) != [str(len(self.upload))]):
                raise ValueError("unexpected upload framing")
            if stream.read(len(self.upload)) != self.upload:
                raise ValueError("request body differs")
            return {"method": self.method, "path": self.routes[step],
                    "expected_headers_present": True, "body": summary(self.upload)}


def chunks_summary(chunks):
    h = sha256()
    size = 0
    for block in chunks:
        h.update(block)
        size += len(block)
    return {"bytes": size, "sha256": h.hexdigest()}


def plan(case, work=None, cert=None):
    p = case["parameters"]
    name = p.get("scenario", "")
    ep = Endpoint(p["seed"], p.get("payload_bytes", 23), p.get("framing") == "chunked",
                  p.get("scheme", "http"), scenario=name)
    args, inputs, extra = [], {}, {}
    status = 0
    if not name and "round_trip_delay_ms" in p:
        extra["netem_round_trip_ms"] = p["round_trip_delay_ms"]
    if name == "HEAD":
        ep.method = "HEAD"
        args.extend(["-X", "HEAD"])
    elif name == "POST_binary":
        ep.method, ep.upload = "POST", b"\x00binary\r\npayload\xff"
        inputs["post.bin"] = summary(ep.upload)
        if work:
            (work / "post.bin").write_bytes(ep.upload)
        args.extend(["--data-binary", "@post.bin"])
    elif name == "multiple_headers":
        ep.headers = {"x-test-a": "one", "x-test-b": "two"}
        args.extend(["-H", "X-Test-A: one", "-H", "X-Test-B: two"])
    elif name in ("redirect_zero_limit", "redirect_at_limit", "redirect_cycle"):
        limit = {"redirect_zero_limit": 0, "redirect_at_limit": 1, "redirect_cycle": 2}[name]
        args.extend(["-L", "--max-redirs", str(limit)])
        ep.routes = ("/data", "/done") if limit == 1 else ("/data",) * (limit + 1)
        status = 0 if limit == 1 else 66
    elif name in ("truncated_content_length", "premature_eof", "atomic_output_failure"):
        status = 18
        if name == "atomic_output_failure":
            ep.scenario = "truncated_content_length"
            args.extend(["--atomic-output", "-o", "target"])
            previous = b"old contents\n"
            inputs["target"] = extra["preserved"] = summary(previous)
            if work:
                (work / "target").write_bytes(previous)
        else:
            extra["prefix_hex"] = (b"hello" if name == "truncated_content_length" else b"ok").hex()
    elif name in ("malformed_chunk", "conflicting_framing"):
        status = 8
    elif name == "oversized_header":
        status = 63
    elif name in ("body_at_limit", "body_over_limit"):
        ep.length = 8192 + int(name == "body_over_limit")
        args.extend(["--max-filesize", "8192"])
        status = 63 if name == "body_over_limit" else 0
    elif name == "http_error_fail_mode":
        args.append("--fail")
        status = 22
    elif name == "timeout_body":
        ep.delay_ms, status = 2000, 28
        args += ["--max-time", "1"]
    elif name == "expected_digest_mismatch":
        args += ["--expect-digest", "sha256:" + "0" * 64]
        extra["prefix_hex"] = b"".join(ep.body()).hex()
        status = 65
    elif name in ("custom_ca", "bad_certificate", "wrong_hostname", "expired_certificate"):
        ep.scheme = "https"
        if name != "custom_ca":
            ep.negative_tls, status = True, 60
        if name == "wrong_hostname":
            ep.host = "127.0.0.2"
    elif name == "cross_origin_credentials":
        ep.alternate, ep.routes = True, ("/data", "/done")
        ep.headers["authorization"] = "Bearer public-fixture"
        args += ["-L", "-H", "Authorization: Bearer public-fixture"]
    elif name == "https_to_http_downgrade":
        ep.alternate, ep.scheme, status = True, "https", 66
        args.append("-L")
    elif name == "ipv6":
        ep.host = "::1"
    elif name == "disk_full":
        args.extend(["-o", "/dev/full"])
        status = 23
    elif name == "short_write":
        ep.length, status = 65536, 23
        args.extend(["-o", "target"])
        extra["rlimit_fsize"] = 4093
        extra["partial_file"] = summary(next(ep.body())[:4093])
    elif name == "connection_reset":
        extra["prefix_hex"] = b"hello".hex()
        status = 18
    elif name == "timeout_connect":
        return Plan("lfetch", ["--connect-timeout", "1", "--max-time", "4",
                               "http://127.0.0.1:PORT/data"], {"backlog": 0, "pending": 1},
                    summary(b""), 28, service=ep)
    elif name == "dns_failure":
        return Plan("lfetch", ["http://kern-fixture.invalid/data"],
                    {"isolated_resolver": "EAI_NONAME"}, summary(b""), 6, service=ep)
    elif name not in ("", "fragmented_headers"):
        raise Unavailable(f"{name} requires a separate transport, PKI or I/O fault fixture")
    if ep.scheme == "https":
        if cert is None:
            raise Unavailable("supply a public loopback certificate with IP SAN 127.0.0.1")
        cert = Path(cert)
        if name == "expired_certificate":
            cert = cert.with_suffix(".expired.pem")
            if not cert.is_file():
                raise Unavailable("supply the matching expired fixture certificate")
        data = cert.read_bytes()
        if b"PRIVATE KEY" in data:
            raise ValueError("certificate must contain no private key")
        inputs["trust.pem"] = summary(data)
        inputs["tls"] = {"version": "1.3", "server_provider": ssl.OPENSSL_VERSION}
        if work:
            (work / "trust.pem").write_bytes(data)
        if name != "bad_certificate":
            args.extend(["--cacert", "trust.pem"])
    inputs.update(routes=ep.routes, method=ep.method, headers=ep.headers,
                  responses=[chunks_summary(ep.response(i)) for i in range(len(ep.routes))],
                  body_delay_ms=ep.delay_ms, encoding="identity", scheme=ep.scheme)
    args.append(f"{ep.scheme}://{ep.authority}:PORT/data")
    out = summary(b"") if status or ep.method == "HEAD" else chunks_summary(ep.body())
    return Plan("lfetch", args, inputs, out, status, auxiliary=extra, service=ep)


def deliver(stream, plan, origin, alternate, step, transcript):
    ep = plan.service
    transcript.append(ep.request(stream, origin.getsockname()[1], step))
    for j, block in enumerate(ep.response(step)):
        if ep.alternate and step == 0:
            block = block.replace(b"SECOND", str(alternate.getsockname()[1]).encode())
        if ep.delay_ms and j == 1:
            time.sleep(ep.delay_ms / 1000)
        try:
            stream.sendall(block)
        except (BrokenPipeError, ConnectionResetError):
            if plan.status:
                return
            raise
        if ep.scenario == "fragmented_headers":
            time.sleep(0.001)
    if ep.scenario == "connection_reset":
        stream.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))


def communicate(conn, context, plan, origin, alternate, step, transcript):
    with conn:
        conn.settimeout(10)
        if context is None:
            deliver(conn, plan, origin, alternate, step, transcript)
            return
        try:
            wrapped = context.wrap_socket(conn, server_side=True)
        except ssl.SSLError as exc:
            if plan.service.negative_tls and "ALERT" in str(exc.reason):
                transcript.append({"tls_alert": exc.reason})
                return
            raise
        with wrapped:
            if plan.service.negative_tls:
                raise ValueError("unexpectedly completed a negative TLS handshake")
            deliver(wrapped, plan, origin, alternate, step, transcript)


@contextmanager
def serving(plan, directory, key):
    ep = plan.service
    if ep.scenario in ("timeout_connect", "dns_failure"):
        scenario = transport.connect_timeout if ep.scenario == "timeout_connect" else transport.refusal
        with scenario(plan.argv) as exchange:
            yield exchange
        return
    if "netem_round_trip_ms" in plan.auxiliary:
        transport.check_delay(plan.auxiliary["netem_round_trip_ms"])
    context = None
    if ep.scheme == "https":
        if key is None:
            raise Unavailable("HTTPS needs the matching test-only key outside the fixture tree")
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.minimum_version = context.maximum_version = ssl.TLSVersion.TLSv1_3
        context.load_cert_chain(directory / "trust.pem", key)
    transcript, failures = [], []
    stop = threading.Event()
    family = socket.AF_INET6 if ep.host == "::1" else socket.AF_INET
    with socket.socket(family) as server, socket.socket() as alternate:
        server.bind((ep.host, 0))
        server.listen(4)
        server.settimeout(0.2)
        if ep.alternate:
            alternate.bind((HOST, 0))
            alternate.listen(4)
            alternate.settimeout(0.2)
        port = server.getsockname()[1]

        def respond():
            try:
                for i in range(len(ep.routes)):
                    origin = alternate if ep.alternate and i else server
                    while not stop.is_set():
                        try:
                            conn, _ = origin.accept()
                            break
                        except TimeoutError:
                            continue
                    else:
                        return
                    communicate(conn, context, plan, origin, alternate, i, transcript)
            except Exception as exc:
                failures.append(str(exc))

        responder = threading.Thread(target=respond, daemon=True)
        responder.start()
        try:
            yield [arg.replace(":PORT/", f":{port}/") for arg in plan.argv], transcript
        finally:
            stop.set()
            responder.join(timeout=12)
        if failures or responder.is_alive() or len(transcript) != len(ep.routes):
            raise ValueError(f"loopback exchange incomplete: {failures}")
        for listener in [server, alternate] if ep.alternate else [server]:
            listener.setblocking(False)
            try:
                conn, _ = listener.accept()
            except BlockingIOError:
                continue
            conn.close()
            raise ValueError("unexpected additional connection")
