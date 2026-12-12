"""Local stalls outside socket polling and inside atomic output."""
import argparse
import fcntl
from pathlib import Path
import socket
import subprocess
import tempfile
import time


def exercise(command, mode):
    with tempfile.TemporaryDirectory() as temp, socket.socket() as sock:
        root = Path(temp)
        dest = root / "artifact"
        dest.write_bytes(b"previous")
        sock.bind(("127.0.0.1", 0))
        sock.listen()
        sock.settimeout(3)
        url = f"http://127.0.0.1:{sock.getsockname()[1]}/"
        options = {"input": ["--data-binary", "@-"], "output": [],
                   "atomic": ["--atomic-output", "-o", "artifact"]}[mode]
        start = time.monotonic()
        with subprocess.Popen([*command, "--max-time", "1", *options, url], cwd=root,
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE) as proc:
            try:
                if mode == "output":
                    fcntl.fcntl(proc.stdout, fcntl.F_SETPIPE_SZ, 4096)
                conn, _ = sock.accept()
                with conn:
                    conn.settimeout(2)
                    req = b""
                    while b"\r\n\r\n" not in req and len(req) < 65536:
                        part = conn.recv(4096)
                        if not part:
                            raise AssertionError("client stopped before request")
                        req += part
                    if mode != "input":
                        conn.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: 65536\r\n\r\n")
                        conn.sendall(b"x"*65536 if mode == "output" else b"x")
                    status = proc.wait(timeout=3)
                elapsed = time.monotonic()-start
                err = proc.stderr.read()
                if status != 28 or not 0.90 <= elapsed < 2.5 or b"deadline" not in err:
                    raise AssertionError((mode, status, elapsed, err))
                if dest.read_bytes() != b"previous" or list(root.iterdir()) != [dest]:
                    raise AssertionError(f"staging or publication error during {mode} timeout")
                print(f"bounded {mode} stall")
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("--sysroot", type=Path)
    args = parser.parse_args()
    runner = ["qemu-aarch64-static", "-L", args.sysroot.resolve()] if args.sysroot else []
    for case in ("input", "output", "atomic"):
        exercise([*runner, args.binary.resolve()], case)
