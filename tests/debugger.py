"""Replay a fixed public source-level debugging session with batch GDB."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import re
import struct
import subprocess
import tempfile
import time

SOURCE = Path("examples/debug.kn")
FILES = ("program", "program.kmap", "symbols.jsonl", "source.kn")
SOURCE_LINE = 4
CALLER_LINE = 7


def require(condition, why):
    if not condition:
        raise ValueError(why)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def export(directory, arch):
    directory.mkdir(parents=True, exist_ok=True)
    flags = ["--target", arch, "--io", "--no-solver"]
    subprocess.run(["./kern-cross", "build", SOURCE, *flags, "--map", "-o", directory / "program"],
                   check=True, timeout=15)
    symbols = subprocess.check_output(["./kern-cross", "symbols", SOURCE, *flags], timeout=15)
    (directory / "symbols.jsonl").write_bytes(symbols)
    (directory / "source.kn").write_bytes(SOURCE.read_bytes())
    for offset, line in rows(directory):
        if line:
            location = subprocess.check_output(["build/kern-locate", SOURCE, directory / "program.kmap",
                                                directory / "program", str(offset)], timeout=3)
            require(location.splitlines() == [f"{SOURCE}:{line}".encode(),
                                               SOURCE.read_bytes().splitlines()[line - 1]], "source map")
    metadata = dict(arch=arch, hashes={key: digest(directory / key) for key in FILES})
    (directory / "manifest.json").write_text(json.dumps(metadata, sort_keys=True) + "\n")


def rows(directory):
    data = (directory / "program.kmap").read_bytes()
    require(data[:8] == b"KMAP0001" and len(data) == 56 + 16*struct.unpack_from("<Q", data, 40)[0], "map")
    return list(struct.iter_unpack("<QQ", data[48:-8]))


def debug(directory, arch, remote=None):
    meta = json.loads((directory / "manifest.json").read_bytes())
    require(meta["arch"] == arch and meta["hashes"] == {k: digest(directory / k) for k in FILES}, "stale inputs")
    require(digest(SOURCE) == meta["hashes"]["source.kn"], "stale program")
    records = [json.loads(line) for line in (directory / "symbols.jsonl").read_bytes().splitlines()]
    syms = {(r["owner"], r["name"]): r for r in records}
    program = directory / "program"
    image = program.read_bytes()
    arm = arch == "aarch64"
    require(struct.unpack_from("<H", image, 18)[0] == (183 if arm else 62), "wrong image")
    entry = struct.unpack_from("<Q", image, 24)[0]
    layout = rows(directory)
    stop, = [pc for pc, line in layout if line == SOURCE_LINE]
    first = syms[None, "twice"]["offset"]
    second = syms[None, "main"]["offset"]
    require(first < stop < second < entry, "procedure order")
    arg = syms["twice", "x"]["frame"]
    local = syms["twice", "value"]["frame"]
    require(arg == 16 and local == -8, "bad frame")
    fp = "$x29" if arm else "$rbp"
    commands = ["set startup-with-shell off", "set disable-randomization off",
                "target remote " + remote if remote else "starti", f"set $base = $pc - {entry}"]
    if remote:
        commands.append(f"hbreak *($base+{stop})")
    else:
        # Ordinary software breakpoints change the text. Wait until the
        # startup CRC has succeeded and the runtime requests task storage.
        commands += ["catch syscall " + ("222" if arm else "9"), "continue", "delete 1",
                     f"break *($base+{stop})"]
    commands += ["continue", f'printf "FRAME %lu %ld %ld %lu %ld\\n", '
                 f'(unsigned long)$pc-(unsigned long)$base, *(long*)({fp}+{arg}), '
                 f'*(long*)({fp}{local}), *(unsigned long*)({fp}+8)-(unsigned long)$base, '
                 f'(long)(*(unsigned long*){fp} > (unsigned long){fp})',
                 "continue", 'printf "RESULT %ld\\n", (long)$_exitcode']
    args = ["gdb", "-nx", "-batch", "-iex", "set auto-load off", "-iex", "set debuginfod enabled off"]
    args += [item for cmd in commands for item in ("-ex", cmd)]
    result = subprocess.run([*args, program], capture_output=True, timeout=25)
    text = result.stdout.decode(errors="replace")
    frames = re.findall(r"^FRAME (\d+) (-?\d+) (-?\d+) (\d+) (\d+)$", text, re.M)
    require(result.returncode == 0 and len(frames) == 1 and "\nRESULT 42\n" in text,
            (text, result.stderr.decode(errors="replace")))
    pc, x, value, caller, linked = map(int, frames[0])
    require((pc, x, value, linked) == (stop, 21, 42, 1), frames)
    require(second < caller < entry and max(row for row in layout if row[0] < caller)[1] == CALLER_LINE,
            "caller source line")
    print(json.dumps(dict(scored=False, status="NOT_RUN", arch=arch, emulated=bool(remote),
                          gdb=subprocess.check_output(["gdb", "-nx", "--version"], timeout=5).splitlines()[0].decode(),
                          hashes=meta["hashes"], stack=[dict(proc="twice", line=SOURCE_LINE, offset=pc, x=x, value=value),
                          dict(proc="main", line=CALLER_LINE, return_offset=caller)], exit=42)))


def emulate(directory):
    # Private local socket only. Do not expose a remote debugger over TCP.
    with tempfile.TemporaryDirectory(prefix="kern-dbg-", dir="/tmp") as tmp:
        channel = Path(tmp) / "local"
        with subprocess.Popen(["qemu-aarch64-static", "-g", channel, directory / "program"]) as child:
            try:
                for _ in range(300):
                    if channel.is_socket() or child.poll() is not None:
                        break
                    time.sleep(.01)
                require(channel.is_socket(), "QEMU did not open the local socket")
                debug(directory, "aarch64", str(channel))
                require(child.wait(timeout=4) == 42, "QEMU exit")
            finally:
                if child.poll() is None:
                    child.kill()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("arch", choices=["x86_64", "aarch64"])
    parser.add_argument("directory", type=Path)
    parser.add_argument("--export", action="store_true")
    parser.add_argument("--run", action="store_true")
    parser.add_argument("--emulate", action="store_true")
    args = parser.parse_args()
    if args.emulate and (args.run or args.arch != "aarch64"):
        parser.error("emulation is a separate AArch64 check")
    if args.export:
        export(args.directory, args.arch)
    if args.run:
        require(platform.machine() == args.arch and platform.system() == "Linux", "wrong host")
        (args.directory / "program").chmod(0o700)
        debug(args.directory, args.arch)
    elif args.emulate:
        emulate(args.directory)
    elif not args.export:
        parser.error("use --export, --run or --emulate")
