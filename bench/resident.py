"""Measure a child at its first stdout write, separately from timed runs."""
import fcntl
import os
from pathlib import Path
import subprocess
import time


def at_output(cmd, expected=b"42\n", *, stdin=None):
    read_end, write_end = os.pipe()
    with os.fdopen(read_end, "rb", buffering=0) as reader, os.fdopen(write_end, "wb", buffering=0) as writer:
        capacity = fcntl.fcntl(write_end, fcntl.F_GETPIPE_SZ)
        if writer.write(bytes(capacity)) != capacity:
            raise RuntimeError("could not fill output pipe")
        with subprocess.Popen(cmd, stdin=stdin, stdout=writer) as process:
            writer.close()
            root = Path("/proc") / str(process.pid)
            deadline = time.monotonic() + 1
            rss = None
            try:
                while process.poll() is None and time.monotonic() < deadline:
                    try:
                        waiting = any("pipe_write" in p.read_text()
                                      for p in (root / "task").glob("*/wchan"))
                        if waiting:
                            rows = (root / "smaps_rollup").read_text().splitlines()
                            rss = next(int(row.split()[1]) for row in rows if row.startswith("Rss:"))
                            break
                    except FileNotFoundError:
                        continue
                    except PermissionError:
                        break
                    time.sleep(0.001)
            finally:
                if reader.read(capacity) != bytes(capacity):
                    process.kill()
                    raise RuntimeError("unexpected pipe contents")
            if process.wait(timeout=5) or reader.read() != expected:
                raise RuntimeError(cmd)
            return rss
