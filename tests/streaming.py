"""Output order and read boundaries outside the versioned utility catalogs."""
import argparse
import fcntl
import signal
import os
from pathlib import Path
import random
import select
import subprocess
import tempfile


def check(command, work, args, expected, status=0):
    proc = subprocess.run([*command, *args], cwd=work, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, timeout=20)
    if proc.returncode != status or proc.stdout != expected:
        raise AssertionError((command, args[:4], proc.returncode, len(proc.stdout), proc.stdout[-100:]))


def stream(command):
    # Do not close stdin until a complete match has arrived on stdout.
    with subprocess.Popen([*command, "hit"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, bufsize=0) as child:
        try:
            for part, expected in [(b"miss\nhit\x00\xff\nhi", b"hit\x00\xff\n"), (b"t\nx", b"hit\n")]:
                child.stdin.write(part)
                ready, _, _ = select.select([child.stdout], [], [], 5)
                if not ready or os.read(child.stdout.fileno(), 4096) != expected:
                    raise AssertionError("complete record withheld or corrupted")
            if child.communicate(timeout=5) != (b"", b"") or child.returncode:
                raise AssertionError("unexpected output at EOF")
        finally:
            if child.poll() is None:
                child.kill()


def mixed_fifo(command, work):
    # A symlink to a live FIFO must keep early output even with an
    # explicit worker limit. The producer waits for each match before EOF.
    (work/"first").write_bytes(b"hit\n")
    os.mkfifo(work/"fifo")
    (work/"alias").symlink_to("fifo")
    args = [*command, "-j2", "hit", "first", "alias"]
    with subprocess.Popen(args, cwd=work, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as child:
        try:
            with (work/"fifo").open("r+b", buffering=0) as pipe:
                for data, expected in [(b"", b"first:hit\n"), (b"hit\n", b"alias:hit\n")]:
                    if data:
                        pipe.write(data)
                    ready, _, _ = select.select([child.stdout], [], [], 5)
                    if not ready or os.read(child.stdout.fileno(), 4096) != expected:
                        raise AssertionError("file or FIFO match withheld while writer open")
            if child.communicate(timeout=5) != (b"", b"") or child.returncode:
                raise AssertionError("unexpected output after closing FIFO")
        finally:
            if child.poll() is None:
                child.kill()


def block_search(command, work):
    # Consecutive reads reset all cursors. The first "needle" crosses
    # a 64 KiB read, and the last row has no delimiter.
    data = b"\n"*24 + b"x"*(65536-24-3) + b"needle\n"
    data += (b"other\nneedle needle\n\0\xff\nnot here\n"*4400) + b"needle"
    (work/"a").write_bytes(data)
    patterns = [b"needle", b"\0\xff", b"eed", b"needle", b"never"]
    (work/"p").write_bytes(b"\n".join(patterns))
    selected = [(i, row) for i,row in enumerate(data.split(b"\n"), 1)
                if any(p in row for p in patterns)]
    expected = b"".join(b"a:"+str(i).encode()+b":"+row+b"\n" for i,row in selected)
    check(command, work, ["-nH", "-fp", "a", "a"], expected*2)
    check(command, work, ["-Hc", "-fp", "a"], b"a:"+str(len(selected)).encode()+b"\n")
    check(command, work, ["-lnc", "-fp", "a", "a"], b"a\na\n")
    check(command, work, ["-qlnc", "-fp", "a"], b"")
    # Verify the algorithm switch at 16 patterns, 32 bytes and 256
    # input bytes against byte membership and decimal rendering.
    rng = random.Random(83721)
    for count in (1, 2, 16, 17):
        for width in (1, 2, 3, 4, 7, 16, 31, 32, 33):
            ps = [rng.randbytes(width).replace(b"\n", b"\0") for _ in range(count)]
            if count > 2:
                ps[-1] = ps[0]
            (work/"p").write_bytes(b"\n".join(ps)+b"\n")
            rows = [b"", b"x"*127+ps[-1], ps[0]*3, ps[0][:1], ps[0][1:], b"q"*128]
            rows += [rng.randbytes(n).replace(b"\n", b"\xff")+ps[n % count] for n in range(48)]
            raw = b"\n".join(rows)+b"\n"
            for n in (255, 256, len(raw)):
                (work/"a").write_bytes(raw[:n])
                lines = raw[:n].split(b"\n")
                if lines[-1] == b"":
                    lines.pop()
                wanted = b"".join(str(i).encode()+b":"+row+b"\n" for i,row in enumerate(lines,1)
                                  if any(p in row for p in ps))
                check(command, work, ["-n", "-fp", "a"], wanted, int(not wanted))


def grep(command, work):
    stream(command)
    mixed_fifo(command, work)
    block_search(command, work)
    rows = [b"hit", b"not selected", b"hit" + b"x"*65531, b"hit" + b"\xff"*65536,
            b"a"*131070+b"hit", b"", b"hit\x00", b"hit"*11] * 3
    (work/"a").write_bytes(b"\n".join(rows))
    expected = b"".join(b"a:"+row+b"\n" for row in rows if b"hit" in row)
    check(command, work, ["-H", "hit", "a"], expected)
    (work/"a").write_bytes(b"hit\n" + b"x"*(16777216+1))
    check(command, work, ["hit", "a"], b"hit\nlgrep: input record exceeds 16 MiB\n", 2)
    check(command, work, ["-q", "hit", "a"], b"")


def cancel_find(command, work):
    # The same root repeated fills the pipe without thousands of fixture
    # files. Its 19-byte record cannot divide a 4096-byte pipe page.
    root = "x"*18
    (work/root).touch()
    record = root.encode()+b"\0"
    reader, writer = os.pipe()
    try:
        size = fcntl.fcntl(writer, fcntl.F_SETPIPE_SZ, 4096)
        if size >= len(record)*4096:
            raise AssertionError("pipe too large for cancellation test")
        with subprocess.Popen([*command, *([root]*4096), "-print0"], cwd=work,
                              stdout=writer, stderr=subprocess.PIPE) as child:
            try:
                if not select.select([reader], [], [], 5)[0]:
                    raise AssertionError("no blocked output")
                child.send_signal(signal.SIGINT)
                _, diagnostic = child.communicate(timeout=5)
            finally:
                if child.poll() is None:
                    child.kill()
                    child.wait()
        raw = os.read(reader, size)
        if (child.returncode != 1 or b"interrupted" not in diagnostic or
                not raw or raw != record*(len(raw)//len(record))):
            raise AssertionError((command, child.returncode, diagnostic, len(raw), raw[-20:]))
    finally:
        os.close(reader)
        os.close(writer)


def find(command, work):
    cancel_find(command, work)
    names = ["a"*127, "b"*90, "d\nb"]
    for name in names:
        (work/name).touch()
    # 32 records of 128 bytes exactly fill a batch. Follow it with
    # irregular boundaries, a failed root and another successful root.
    roots = [names[0]]*32 + names*41
    expected = b"".join(os.fsencode(name)+b"\0" for name in roots)
    check(command, work, [*roots, "-print0"], expected)
    check(command, work, [*roots, "absent", names[2], "-print0"],
          expected+b"lfind: cannot inspect path\nabsent: 2\nd\nb\0", 1)


if __name__ == "__main__":
    cases = {"lgrep": grep, "lfind": find}
    parser = argparse.ArgumentParser()
    parser.add_argument("utility", choices=cases)
    name = parser.parse_args().utility
    binary = (Path("build")/name).resolve()
    for argv in ([binary], ["qemu-aarch64-static", binary.with_suffix(".arm")]):
        with tempfile.TemporaryDirectory(dir="build") as folder:
            cases[name](argv, Path(folder))
        print(name, argv[0], "stream checks passed")
