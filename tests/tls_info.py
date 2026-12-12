"""Compare diagnostics with the negotiated properties on local TLS servers."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse
import json
import socket
import ssl
import subprocess
import tempfile


def serve(listener, context):
    with listener.accept()[0] as sock, context.wrap_socket(sock, server_side=True) as tls:
        tls.settimeout(5)
        request = b""
        while b"\r\n\r\n" not in request and len(request) < 8192:
            part = tls.recv(4096)
            if not part:
                raise RuntimeError("request ended early")
            request += part
        if not request.startswith(b"GET / HTTP/1.1\r\n"):
            raise RuntimeError("unexpected request")
        tls.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: 3\r\n\r\nyes")
        return tls.version(), tls.cipher()[0]


def exercise(runner, cert, key, version):
    server = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    server.minimum_version = server.maximum_version = version
    server.load_cert_chain(cert, key)
    server.set_ecdh_curve("prime256v1")
    with socket.create_server(("127.0.0.1", 0)) as listener, ThreadPoolExecutor(1) as pool:
        listener.settimeout(8)
        answer = pool.submit(serve, listener, server)
        result = subprocess.run([*runner, "--cacert", cert, "--tls-info",
                                 f"httpS://127.0.0.1:{listener.getsockname()[1]}/"],
                                capture_output=True, timeout=12)
        if result.returncode or result.stdout != b"yes":
            raise RuntimeError(result)
        protocol, cipher = answer.result(timeout=10)
        line = result.stderr.decode("ascii").strip()
        fields = line.split()
        if fields[0] != "TLS" or len(fields) != 6:
            raise RuntimeError(line)
        pairs = dict(piece.split("=", 1) for piece in fields[1:])
        if pairs.get("version") != protocol or pairs.get("cipher") != cipher:
            raise RuntimeError((line, protocol, cipher))
        if pairs.get("group") not in ("P-256", "prime256v1", "secp256r1"):
            raise RuntimeError(line)
        if pairs.get("sig_type", "").lower() not in ("id-ecpublickey", "ecdsa", "ec"):
            raise RuntimeError(line)
        if pairs.get("sig_digest", "").lower() not in ("sha256", "sha384", "sha512"):
            raise RuntimeError(line)
        return pairs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("--sysroot", type=Path)
    args = parser.parse_args()
    command = ["qemu-aarch64-static", "-L", args.sysroot] if args.sysroot else []
    with tempfile.TemporaryDirectory(prefix="kern-negotiation-") as temp:
        cert, key = Path(temp) / "cert", Path(temp) / "key"
        subprocess.run(["openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt",
                        "ec_paramgen_curve:prime256v1", "-sha256", "-noenc", "-days", "2",
                        "-subj", "/CN=localhost", "-addext", "subjectAltName=IP:127.0.0.1",
                        "-keyout", key, "-out", cert], check=True, capture_output=True)
        cases = [exercise([*command, args.binary], cert, key, version)
                 for version in [ssl.TLSVersion.TLSv1_2, ssl.TLSVersion.TLSv1_3]]
        print(json.dumps(dict(scored=False, emulated=bool(command), negotiations=cases)))


if __name__ == "__main__":
    main()
