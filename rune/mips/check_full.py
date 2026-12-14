"""Stream the maximum full image through the native Linux task."""

import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

from .build import FULL, compile_mips, storage
from .protocol import REQUEST, RESULT


def feed(pipe):
    row = bytes.fromhex("ff000000 0000ffff") * (FULL // 2)
    with pipe:
        pipe.write(REQUEST.pack(b"KMP1", FULL, FULL, 0, 0, 0, 0))
        for _ in range(FULL):
            pipe.write(row)


def verify(pipe):
    depth = FULL.bit_length()
    if pipe.read(RESULT.size) != RESULT.pack(b"KMO1", 0, depth, FULL, FULL):
        raise ValueError("unexpected full mip chain header")
    total = 0
    for index in range(depth):
        w = FULL >> index
        row = (
            bytes.fromhex("00000000 0000ffff") * (w // 2)
            if index == 0
            else bytes.fromhex("0000bc80") * w
        )
        for y in range(w):
            if pipe.read(len(row)) != row:
                raise ValueError(f"wrong pixels at level {index}, row {y}")
        total += len(row) * w
    if total != storage(FULL) or pipe.read(1):
        raise ValueError("full mip chain did not fill the exact arena")
    return total


def main():
    with TemporaryDirectory() as tmp:
        exe = Path(tmp) / "full"
        compile_mips(exe)
        with subprocess.Popen(
            [exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE
        ) as child:
            writer = Thread(target=feed, args=(child.stdin,))
            writer.start()
            try:
                total = verify(child.stdout)
                if child.wait(timeout=10):
                    raise ValueError("full mip chain failed")
            finally:
                if child.poll() is None:
                    child.kill()
                writer.join()
        print(f"Checked all {total:,} RGBA bytes of the {FULL} by {FULL} chain.")


if __name__ == "__main__":
    main()
