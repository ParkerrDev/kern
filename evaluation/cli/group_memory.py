"""Sample one command in a private Linux PID namespace, separately from timing."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time


def members():
    # Read the namespace process list, never the task lists. Threads already
    # share their process's address space. Include forked descendants as well.
    return {int(name) for name in os.listdir("/proc") if name.isdecimal()}


def snapshot(group, target):
    rss = pss = 0
    for pid in group:
        root = Path("/proc") / str(pid)
        actual = (root / "exe").stat()
        if not os.path.samestat(actual, target):
            raise ValueError(("unexpected executable", pid, os.readlink(root / "exe")))
        fields = {key: int(value) for key, value, *rest in
                  (line.split() for line in (root / "smaps_rollup").read_text().splitlines())
                  if key in ("Rss:", "Pss:")}
        rss += fields["Rss:"]
        pss += fields["Pss:"]
    return rss, pss


def ready(actual, target, launcher):
    # During exec the child can briefly still identify as the interpreter
    # after the close-on-exec notification. Never charge that image.
    if os.path.samestat(actual, target):
        return True
    if os.path.samestat(actual, launcher):
        return False
    raise ValueError("unexpected child executable before measurement")


def measure(argv):
    # Bubblewrap owns PID 1. Never examine unrelated host processes.
    base = members()
    if base != {1, os.getpid()} or os.getpid() != 2:
        raise ValueError("expected a fresh two-process sandbox")
    expected = os.stat(argv[0])
    launcher = os.stat("/proc/self/exe")
    activated = False
    starting = 0
    peaks = [0, 0]
    counts = {}
    missed = 0
    with subprocess.Popen(argv, stdout=subprocess.PIPE, stdin=subprocess.DEVNULL) as child:
        while child.poll() is None:
            group = members() - base
            try:
                if not activated:
                    activated = ready(os.stat(f"/proc/{child.pid}/exe"), expected, launcher)
                    if not activated:
                        starting += 1
                        if starting > 100:
                            raise ValueError("target never replaced the launch image")
                        time.sleep(0.001)
                        continue
                values = snapshot(group, expected)
                if child.pid not in group or group != members() - base:
                    raise ProcessLookupError
            except (ProcessLookupError, FileNotFoundError, KeyError):
                missed += 1
            except Exception:
                # Do not close the output pipe underneath a live command.
                child.communicate(timeout=10)
                raise
            else:
                counts[len(group)] = counts.get(len(group), 0) + 1
                peaks = list(map(max, peaks, values))
            time.sleep(0.003)
        raw = child.stdout.read()
        if child.wait() or not counts:
            raise ValueError("missing command or memory results")
    # The disk command emits one short line. The caller checks its full hash.
    sys.stdout.buffer.write(raw)
    print(json.dumps(dict(rss=peaks[0], pss=peaks[1], counts=counts, missed=missed, starting=starting)),
          file=sys.stderr)


if __name__ == "__main__":
    measure(sys.argv[1:])
