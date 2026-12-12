"""Public development checks for a trusted lls executable. No acceptance scores."""
import argparse
from dataclasses import dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import shutil
import stat
import subprocess
import sys
import tempfile


@dataclass(frozen=True)
class Case:
    name: str
    arguments: tuple
    stdout: bytes = b""
    status: int = 0
    channel: str = "ordinary"


def escaped(name):
    return b"".join(bytes([c]) if 32 <= c < 127 and c != 92
                    else f"\\x{c:02x}".encode() for c in name)


def lines(names, zero=False):
    if zero:
        return b"".join(x + b"\0" for x in sorted(names))
    return b"".join(escaped(x) + b"\n" for x in sorted(names))


def long_row(path, name, zero=False):
    info = os.lstat(path)
    mode = stat.filemode(info.st_mode)
    seconds = info.st_mtime_ns // 1_000_000_000
    fields = f"{mode} {info.st_nlink} {info.st_uid} {info.st_gid} {info.st_size} {seconds} ".encode()
    row = fields + (name if zero else escaped(name))
    if stat.S_ISLNK(info.st_mode):
        target = os.readlink(path)
        row += b"\0" + target if zero else b" -> " + escaped(target)
    return row + (b"\0" if zero else b"\n")


def touch(path, content=b""):
    with open(path, "xb") as stream:
        stream.write(content)


def names(root):
    yield Case("help", ("--help",), channel="help")
    yield Case("version", ("--version",), channel="version")
    yield Case("implicit-empty", ())
    yield Case("implicit-dot", ("-a",), b".\n..\n")
    yield Case("implicit-dot-recursive", ("-Ra",), b".:\n.\n..\n")
    visible = [b"A", b"AA", b" A", b"Aa", b"abc", b"ab", b"AB", b"a", b"-", b"--", b"--version",
               b"\n", b"\t\r", b"\x01", b"\x1b[1m", b"back\\slash", b"\\x0a", b"\x7f",
               b"\x80", b"\xfe", b"\xff", b"\xffa", b"s" * 255]
    hidden = [b".a", b"...", b"..b", b".\xff"]
    for name in reversed(visible + hidden):
        touch(root + b"/" + name)
    ordinary = lines(visible)
    almost = lines(visible + hidden)
    all_names = visible + hidden + [b".", b".."]
    yield Case("implicit", (), ordinary)
    yield Case("current", ("-1", "--", "."), ordinary)
    yield Case("almost-all", ("-A",), almost)
    yield Case("all", ("-a",), lines(all_names))
    yield Case("almost-last", ("-1aA",), almost)
    yield Case("all-last", ("-A", "-a1"), lines(all_names))
    yield Case("raw", ("--zero",), lines(visible, True))
    yield Case("raw-all", ("--zero", "-a"), lines(all_names, True))
    yield Case("separator", ("--", "--version", "--", "-"), b"-\n--\n--version\n")
    yield Case("explicit-hidden", (".a",), b".a\n")
    yield Case("repeated-arguments", ("a", "A", "a", "a", "AA"), b"A\nAA\na\na\na\n")
    yield Case("explicit-raw", ("--zero", b"\xffa", b"\xfe"), b"\xfe\0\xffa\0")
    long_path = b"./" * 2047 + b"a"
    yield Case("max-path", (long_path,), long_path + b"\n")
    yield Case("path-over", (long_path + b"a",), status=2)


def metadata(root):
    folder = root + b"/fields"
    os.mkdir(folder)
    for mode in (0o640, 0o750, 0o4711, 0o4644, 0o2750, 0o2600, 0o1777, 0o1600, 0):
        path = folder + b"/mode" + f"{mode:04o}".encode()
        touch(path, b"abc")
        os.chmod(path, mode)
        os.utime(path, ns=(1234, 1_700_000_000_987_654_321))
    os.link(folder + b"/mode0640", folder + b"/hard")
    os.mkdir(folder + b"/subdir")
    os.mkfifo(folder + b"/pipe")
    os.symlink(b"subdir", folder + b"/directory-link")
    os.symlink(b"\ninvalid\xff\\", folder + b"/broken\nlink")
    os.symlink(b"cycle", folder + b"/cycle")
    os.symlink(b"mode0750", folder + b"/valid")
    visible = sorted(os.listdir(folder))

    def rows(names, zero=False):
        return b"".join(long_row(folder + b"/" + name, name, zero) for name in sorted(names))

    answer = rows(visible)
    yield Case("long", ("-l", "fields"), answer)
    yield Case("numeric-alone", ("-n", "fields"), answer)
    yield Case("numeric-and-long", ("fields", "-1nl"), answer)
    yield Case("dot-metadata", ("-al", "fields"), rows(visible + [b".", b".."]))
    yield Case("lossless-metadata", ("--zero", "-l", "fields"), rows(visible, True))
    yield Case("file-operand", ("-ln", "fields/hard"), long_row(folder + b"/hard", b"fields/hard"))
    yield Case("link-operand", ("-l", "fields/directory-link"),
               long_row(folder + b"/directory-link", b"fields/directory-link"))
    yield Case("do-not-open-fifo", ("fields/pipe",), b"fields/pipe\n")


def traversal(root):
    tree = root + b"/tree"
    os.mkdir(tree)
    for name in [b"b", b"a", b"a/sub", b"a/sub/two", b"b/empty", b".h"]:
        os.mkdir(tree + b"/" + name)
    for name in [b"file", b"b/n", b"a/sub/two/z", b".h/x"]:
        touch(tree + b"/" + name)
    os.symlink(b"..", tree + b"/a/up")
    os.symlink(b"b", tree + b"/alias")
    os.symlink(b"missing", tree + b"/dangling")
    yield Case("root-link", ("-R", "tree/alias"), b"tree/alias\n")
    yield Case("link-with-slash", ("-R", "tree/alias/"), status=2)
    yield Case("link-with-slashes", ("tree/alias///",), status=2)
    yield Case("file-with-slash", ("tree/file/",), status=2)
    yield Case("broken-link", ("tree/dangling",), b"tree/dangling\n")
    yield Case("empty", ("tree/b/empty",))
    yield Case("file-then-directory", ("tree/b", "tree/file"), b"tree/file\n\ntree/b:\nempty\nn\n")
    yield Case("several-directories", ("tree/b", "tree/a", "tree/b"),
               b"tree/a:\nsub\nup\n\ntree/b:\nempty\nn\n\ntree/b:\nempty\nn\n")
    yield Case("several-directories-zero", ("--zero", "tree/b", "tree/a"),
               b"tree/a/sub\0tree/a/up\0tree/b/empty\0tree/b/n\0")
    sections = [(b"tree", [b"a", b"alias", b"b", b"dangling", b"file"]),
                (b"tree/a", [b"sub", b"up"]), (b"tree/a/sub", [b"two"]),
                (b"tree/a/sub/two", [b"z"]), (b"tree/b", [b"empty", b"n"]), (b"tree/b/empty", [])]
    plain = b"\n".join(parent + b":\n" + lines(items) for parent, items in sections)
    raw = b"".join(parent + b"/" + name + b"\0" for parent, items in sections for name in items)
    yield Case("recursive", ("-R", "tree"), plain)
    yield Case("recursive-zero", ("-R", "--zero", "tree"), raw)
    yield Case("trailing-slash", ("-R", "tree/"), plain.replace(b"tree:", b"tree/:", 1))
    sections[0][1].insert(0, b".h")
    sections.insert(1, (b"tree/.h", [b"x"]))
    for opt, dots in (("A", []), ("a", [b".", b".."])):
        expected = b"\n".join(p + b":\n" + lines(items + dots) for p, items in sections)
        yield Case("recursive-" + opt, ("-R" + opt, "tree"), expected)


def errors(root):
    for index, argv in enumerate([("-z",), ("--bad",), ("-1lX",), ("--zero=value",), ("",), ("absent",)]):
        yield Case(f"invalid-{index}", argv, status=2)
    yield Case("bad-operand-continues", ("absent", "a"), b"a\n", 2)
    yield Case("write-failed", ("tree",), status=1, channel="full")
    yield Case("pipe-closed", ("tree",), status=1, channel="closed")
    if os.geteuid() != 0:
        folder = root + b"/restricted"
        os.mkdir(folder)
        os.mkdir(folder + b"/closed")
        touch(folder + b"/closed/item")
        try:
            os.chmod(folder + b"/closed", 0)
            yield Case("operand-denied", ("restricted/closed",), status=2)
            yield Case("child-denied", ("-R", "restricted"), b"restricted:\nclosed\n", 1)
            os.chmod(folder + b"/closed", 0o444)
            yield Case("names-without-stat", ("restricted/closed",), b"item\n")
            yield Case("metadata-denied", ("-l", "restricted/closed"), status=1)
        finally:
            os.chmod(folder + b"/closed", 0o700)


def scale(root, full):
    folder = root + b"/wide"
    os.mkdir(folder)
    expected = [b"common-prefix-" + sha256(str(i).encode()).hexdigest().encode()[:24]
                for i in range(10001 if full else 2049)]
    for name in expected:
        touch(folder + b"/" + name)
    yield Case("multiple-getdents", ("--zero", "wide"), lines(expected, True))
    if full:
        deep = b"deep"
        os.mkdir(root + b"/" + deep)
        expected = bytearray()
        for _ in range(258):
            deep += b"/d"
            os.mkdir(root + b"/" + deep)
            expected.extend(deep + b"\0")
        yield Case("deep-no-descriptor-stack", ("--zero", "-R", "deep"), bytes(expected))


def run(prefix, root, case):
    command = [*prefix, *case.arguments]
    options = dict(cwd=root, env={"LC_ALL": "C.UTF-8", "TZ": "UTC", "PATH": os.defpath},
                   stdin=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=30)
    if case.channel in ("full", "closed"):
        if case.channel == "closed":
            reader, writer = os.pipe()
            os.close(reader)
            output = os.fdopen(writer, "wb")
        else:
            output = open("/dev/full", "wb")
        with output:
            result = subprocess.run(command, stdout=output, **options)
    else:
        result = subprocess.run(command, stdout=subprocess.PIPE, **options)
    if result.returncode != case.status:
        raise AssertionError(f"exit {result.returncode}, expected {case.status}, stderr {result.stderr[:120]!r}")
    if case.status != 0 and not result.stderr.strip():
        raise AssertionError("missing error diagnostic")
    if case.channel in ("help", "version"):
        if b"lls" not in result.stdout.lower():
            raise AssertionError("missing program name")
        if case.channel == "version" and not any(c in range(48, 58) for c in result.stdout):
            raise AssertionError("missing version")
    elif result.stdout is not None and result.stdout != case.stdout:
        raise AssertionError(f"got {result.stdout[:160]!r} ({len(result.stdout)} bytes), "
                             f"expected {case.stdout[:160]!r} ({len(case.stdout)} bytes)")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("--emulate", action="store_true", help="run via qemu-aarch64-static")
    parser.add_argument("--full", action="store_true", help="include wider and deeper trees")
    args = parser.parse_args()
    binary = args.binary.resolve(strict=True)
    prefix = [binary]
    if args.emulate:
        emulator = shutil.which("qemu-aarch64-static")
        if not emulator:
            parser.error("qemu-aarch64-static is unavailable")
        prefix.insert(0, emulator)
    failed = []
    checks = 0
    with tempfile.TemporaryDirectory(prefix="lls-check-") as tmp:
        root = os.fsencode(tmp)
        for cases in [names(root), metadata(root), traversal(root), errors(root), scale(root, args.full)]:
            for case in cases:
                checks += 1
                try:
                    run(prefix, root, case)
                except (AssertionError, OSError, subprocess.TimeoutExpired) as exc:
                    print(f"{case.name}: {exc}", file=sys.stderr)
                    failed.append(case.name)
    print(json.dumps(dict(scored=False, host=platform.machine(), binary_sha256=sha256(binary.read_bytes()).hexdigest(),
                          mode="supplemental_emulation" if args.emulate else "host", full=args.full,
                          checks=checks, failed=failed, permission_covered=os.geteuid() != 0)))
    return int(bool(failed))


if __name__ == "__main__":
    raise SystemExit(main())
