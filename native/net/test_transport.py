"""Loopback controls for the Linux transports using a no-CRT assembly caller."""
from contextlib import contextmanager
import argparse
from functools import partial
import os
import platform
from pathlib import Path
import socket
import ssl
import struct
import subprocess
import tempfile
import threading

ROOT = Path(__file__).resolve().parent
CAP = 65536
UPLOAD = bytes(range(256)) * 256
CERT = b"ca.crt"
# Five little-endian words per call, followed by input bytes. The harness
# passes regular files as stdin and stdout to avoid pipe capacity assumptions.
CALLER = r"""
.intel_syntax noprefix
.bss
header: .skip 40
status: .skip 8
buffer: .skip 65536
.text
.global _start
_start:
    mov edi, 13
    mov esi, 1
    call signal@PLT
    mov r14, rsp
    lea r12, [rip+header]
    lea r13, [rip+buffer]
next:
    xor edi, edi
    mov rsi, r12
    mov edx, 40
    xor eax, eax
    syscall
    test rax, rax
    jz done
    cmp rax, 40
    jne fail
    mov rdx, [r12+32]
    cmp rdx, 65536
    ja fail
    xor edi, edi
    mov rsi, r13
    xor eax, eax
    syscall
    cmp rax, rdx
    jne fail
    mov rdi, [r12]
    mov rsi, r13
    mov rdx, [r12+8]
    cmp rdx, 65536
    ja fail
    mov rcx, [r12+16]
    mov r8, [r12+24]
    call net_transport@PLT
    cmp rsp, r14
    jne fail
    lea rsi, [rip+status]
    mov [rsi], rax
    mov edx, 8
    cmp qword ptr [r12], 3
    jne send_result
    test rax, rax
    jle send_result
    cmp rax, [r12+8]
    ja fail
    add rdx, rax
send_result:
    mov edi, 1
    mov eax, 1
    syscall
    cmp rax, rdx
    jne fail
    jmp next
fail:
    mov edi, 1
    jmp exit
done:
    xor edi, edi
exit:
    mov eax, 231
    syscall
.section .note.GNU-stack,"",@progbits
"""


def tool(folder, *args):
    result = subprocess.run(args, cwd=folder, capture_output=True, timeout=15)
    if result.returncode:
        raise RuntimeError(f"{args[0]} failed: {result.stderr.decode(errors='replace')}")


def build(folder, target, sysroot):
    if target == "aarch64":
        source = ROOT / "transport-aarch64.s"
        libs = sysroot / "lib/aarch64-linux-gnu"
        tool(folder, "clang", "--target=aarch64-linux-gnu", "-Wa,-defsym,TRANSPORT_PROBE=1",
             "-c", source, "-o", "net.o")
        tool(folder, "ld.lld", "-m", "aarch64elf", "-pie", "-z", "now", "-z", "relro",
             "-z", "noexecstack", "-z", "text", "--dynamic-linker", "/lib/ld-linux-aarch64.so.1",
             "-o", "probe", "net.o", libs / "libssl.so.3", libs / "libcrypto.so.3",
             libs / "libc.so.6")
        return ["qemu-aarch64-static", "-L", sysroot, "-E", "LD_LIBRARY_PATH=/lib/aarch64-linux-gnu"]
    if platform.machine() != "x86_64":
        raise RuntimeError("the native x86-64 controls require an x86-64 host")
    (folder / "caller.s").write_text(CALLER)
    for name, source in [("caller", "caller.s"), ("net", ROOT / "transport-x86_64.s")]:
        tool(folder, "as", "--64", "-o", name + ".o", source)
    tool(folder, "ld", "-pie", "-z", "now", "-z", "relro", "-z", "noexecstack",
         "-z", "text", "--dynamic-linker", "/lib64/ld-linux-x86-64.so.2",
         "-o", "probe", "caller.o", "net.o", "-lssl", "-lcrypto", "-lc")
    return []


def certificates(folder):
    def openssl(*args):
        tool(folder, "openssl", *args)
    req = ("req", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256", "-nodes")
    openssl(*req, "-x509", "-days", "1", "-subj", "/CN=Local test authority",
            "-keyout", "ca.key", "-out", "ca.crt", "-addext",
            "basicConstraints=critical,CA:TRUE", "-addext", "keyUsage=critical,keyCertSign")
    openssl(*req, "-subj", "/CN=localhost", "-out", "server.csr", "-keyout", "server.key")
    good = "DNS:localhost,IP:127.0.0.1,IP:::1"
    names = {"ok": good, "wrong": "DNS:other.invalid", "no-san": "",
             "dns-only": "DNS:localhost", "expired": good}
    for serial, (kind, san) in enumerate(names.items(), 1):
        ext = ("basicConstraints=critical,CA:FALSE\nkeyUsage=critical,digitalSignature\n"
               "extendedKeyUsage=serverAuth\n")
        if san:
            ext += "subjectAltName=" + san + "\n"
        (folder / "extensions").write_text(ext)
        dates = (("-not_before", "20100101000000Z", "-not_after", "20110101000000Z")
                 if kind == "expired" else ("-days", "1"))
        openssl("x509", "-req", "-in", "server.csr", "-out", kind + ".crt",
                "-CA", "ca.crt", "-CAkey", "ca.key", "-set_serial", str(serial),
                "-extfile", "extensions", *dates)


def call(op, a=0, b=0, data=b"", cap=CAP):
    return struct.pack("<QQqqQ", op, cap, a, b, len(data)) + data


def connect(port, host=b"127.0.0.1", tls=False):
    return call(2, len(host), port + tls * 65536, host)


CONFIG = call(0, 3, 5)
TRUST = call(1, len(CERT), 0, CERT)
SEND = call(4, len(UPLOAD), 0, UPLOAD)
READ = call(3, 32)
CLOSE = call(5)


def check(folder, commands, expected, runner=()):
    with tempfile.TemporaryFile() as src, tempfile.TemporaryFile() as dst:
        src.write(b"".join(commands))
        src.seek(0)
        subprocess.run([*runner, "./probe"], cwd=folder, stdin=src, stdout=dst, check=True, timeout=8)
        dst.seek(0)
        data = dst.read()
    pos = 0
    results = []
    for cmd in commands:
        value, = struct.unpack_from("<q", data, pos)
        pos += 8
        if cmd[0] == 3 and value > 0:
            results.append(data[pos:pos+value])
            pos += value
        else:
            results.append(value)
    if results != expected or pos != len(data):
        raise AssertionError(f"received {results}, expected {expected}")


@contextmanager
def server(folder, mode="transfer", cert=None, ipv6=False, tls12=False):
    names, errors = [], []
    finished = threading.Event()
    ctx = None
    if cert:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(folder / (cert + ".crt"), folder / "server.key")
        ctx.set_servername_callback(lambda sock, name, context: names.append(name))
        if tls12:
            ctx.maximum_version = ssl.TLSVersion.TLSv1_2
    listener = socket.socket(socket.AF_INET6 if ipv6 else socket.AF_INET)
    listener.bind(("::1" if ipv6 else "127.0.0.1", 0))
    listener.listen(1)
    listener.settimeout(6)

    def run():
        try:
            with listener.accept()[0] as raw:
                raw.settimeout(6)
                if mode == "stall":
                    finished.wait(5)
                    return
                if mode == "reset":
                    if raw.recv(1) != b"x":
                        raise AssertionError("expected reset marker")
                    raw.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
                    return
                if mode == "invalid":
                    raw.sendall(b"plain data\r\n")
                    return
                try:
                    stream = ctx.wrap_socket(raw, server_side=True) if ctx else raw
                except ssl.SSLError:
                    if mode == "reject":
                        return
                    raise
                with stream:
                    if mode == "reject":
                        raise AssertionError("unexpectedly authenticated server")
                    if mode == "abrupt":
                        return
                    received = bytearray()
                    while len(received) < len(UPLOAD):
                        chunk = stream.recv(4096)
                        if not chunk:
                            break
                        received.extend(chunk)
                    if received != UPLOAD:
                        raise AssertionError(f"bad upload of {len(received)} bytes")
                    stream.sendall(b"\xff")
                    if mode == "delay":
                        finished.wait(0.6)
                    if ctx:
                        try:
                            stream.unwrap().close()
                        except (ssl.SSLError, ConnectionResetError):
                            # Client received close_notify and released its socket.
                            pass
        except Exception as exc:
            errors.append(exc)

    thread = threading.Thread(target=run)
    thread.start()
    try:
        yield listener.getsockname()[1], names
    finally:
        finished.set()
        thread.join(7)
        listener.close()
    if errors:
        raise errors[0]
    if thread.is_alive():
        raise AssertionError("server did not finish")


def invalid(folder, probe):
    bad_hosts = [b"", b"x\0x", b"[::1]", b".local", b"bad..label", b"-bad", b"bad-",
                 b"A"*64, b"127.1", b"0177.0.0.1", b"0x7f000001", b"x y", b"x/y"]
    bad = [call(0, -1, 1), call(0, 1, 0), call(0, 1, 2**31), call(1, 3, 0, b"x\0x"),
           call(2, 3, 1, b"abc", 2), call(6), call(5, 0, -1), READ, SEND, connect(80)]
    probe(bad, [-2] * len(bad))
    malformed = [connect(0), connect(65536), connect(131072)]
    malformed.extend(connect(1234, h) for h in bad_hosts)
    probe([CONFIG, *malformed, call(1, 4096, 0, b"x"*4096),
           connect(1234, b"x"*255), CLOSE], [0, *([-2] * len(malformed)), -63, -63, 0])
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        probe([CONFIG, connect(sock.getsockname()[1]), CLOSE], [0, -7, 0])


def transfer(folder, probe):
    for host, tls, tls12 in [(b"localhost", False, False), (b"localhost", True, True),
                             (b"127.0.0.1", True, False), (b"::1", True, False)]:
        with server(folder, cert="ok" if tls else None, ipv6=host == b"::1",
                    tls12=tls12) as (port, names):
            probe([TRUST, CONFIG, connect(port, host, tls), call(3, 0), call(4, 0),
                   SEND, READ, READ, CLOSE, CLOSE], [0, 0, 0, -2, 0, 0, b"\xff", 0, 0, 0])
        if tls and names != ["localhost" if host == b"localhost" else None]:
            raise AssertionError(f"unexpected SNI {names}")

    with server(folder, cert="ok") as (first, _), server(folder, cert="ok") as (second, _):
        calls = [CONFIG, TRUST]
        for port in first, second:
            calls.extend([connect(port, b"localhost", True), SEND, READ, READ, CLOSE])
        probe(calls, [0, 0] + [0, 0, b"\xff", 0, 0] * 2)


def rejected(folder, probe):
    for cert, host in [("ok", b"localhost"), ("wrong", b"localhost"),
                       ("no-san", b"localhost"), ("dns-only", b"127.0.0.1"),
                       ("expired", b"localhost")]:
        with server(folder, "reject", cert=cert) as (port, _):
            prefix = [CONFIG] if cert == "ok" else [CONFIG, TRUST]
            probe([*prefix, connect(port, host, True), READ, CLOSE],
                  [0] * len(prefix) + [-60, -2, 0])
    with server(folder, "stall") as (port, _):
        probe([CONFIG, call(1, 7, 0, b"missing"), connect(port, tls=True), CLOSE],
              [0, 0, -60, 0])
    with server(folder, "invalid") as (port, _):
        probe([CONFIG, TRUST, connect(port, tls=True), CLOSE], [0, 0, -35, 0])
    with server(folder, "reset") as (port, _):
        probe([CONFIG, connect(port), call(4, 1, 0, b"x"), READ, CLOSE], [0, 0, 0, -18, 0])
    with server(folder, "abrupt", cert="ok") as (port, _):
        probe([CONFIG, TRUST, connect(port, tls=True), READ, CLOSE], [0, 0, 0, -18, 0])


def deadlines(folder, probe):
    with server(folder, "stall") as (port, _):
        probe([call(0, 1, 4), TRUST, connect(port, tls=True), CLOSE], [0, 0, -28, 0])
    with server(folder, "delay") as (a, _), server(folder, "delay") as (b, _):
        probe([call(0, 4, 1), connect(a), SEND, READ, READ, CLOSE,
               connect(b), SEND, READ, READ, CLOSE, connect(a, b"localhost")],
              [0, 0, 0, b"\xff", 0, 0, 0, 0, b"\xff", -28, 0, -28])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", choices=["x86_64", "aarch64"], default="x86_64")
    parser.add_argument("--sysroot", type=Path, default=ROOT.parents[1] / ".research/arm64/usr")
    args = parser.parse_args()
    os.umask(0o077)
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        runner = build(folder, args.target, args.sysroot.resolve())
        probe = partial(check, folder, runner=runner)
        print(f"{args.target} ({runner[0] if runner else 'native'})")
        certificates(folder)
        for control in invalid, transfer, rejected, deadlines:
            control(folder, probe)
            print(f"loopback {control.__name__} passed")


if __name__ == "__main__":
    main()
