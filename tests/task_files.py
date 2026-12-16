#!/usr/bin/env python3
"""File changes in tasks: create, seek, sync, lock, resize, rename, unlink
and mkdir.

Builds tests/files/probe.kn with ./kern and runs scripts of file
operations through it and through Python's os module, each in its own
fresh directory. Results, errors and the final directory trees must match.
Most scripts are random. Also checks the build policy and
examples/save.kn. Linux x86-64 only. Pass a seed count to run more.
"""
import errno
import fcntl
import os
import random
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KERN = ROOT / "kern"
CAPACITY = 8200
failures = []


def check(name, actual, expected):
    if actual != expected:
        failures.append(f"{name}: expected {expected!r}, got {actual!r}")


def build(source, out, *flags):
    return subprocess.run([KERN, "--json", "build", source, *flags, "-o", out],
                          capture_output=True, text=True, timeout=60)


def hexed(data):
    return data.hex() if data else "-"


class Model:
    """The same operations through Python's os module."""

    def __init__(self):
        self.fds = {}
        self.readonly = set()

    def path(self, raw):
        if not raw or b"\0" in raw:
            raise OSError(errno.EINVAL, "path")
        if len(raw) > 4095:
            raise OSError(errno.ENAMETOOLONG, "path")
        return raw

    def span(self, number):
        if number < 0 or number > 0x7fffffff:
            raise OSError(errno.EBADF, "descriptor")

    def fd(self, number):
        self.span(number)
        if number not in self.fds:
            raise OSError(errno.EBADF, "descriptor")
        return self.fds[number]

    def adopt(self, real):
        number = 3
        while number in self.fds:
            number += 1
        self.fds[number] = real
        return number

    def create(self, raw, how, perm):
        if how < 0 or how > 7 or perm < 0 or perm > 0o777:
            raise OSError(errno.EINVAL, "create")
        flags = os.O_RDWR | os.O_CLOEXEC | os.O_NOFOLLOW
        flags |= [0, os.O_CREAT, os.O_CREAT | os.O_EXCL, os.O_CREAT | os.O_TRUNC][how & 3]
        if how & 4:
            flags |= os.O_APPEND
        return self.adopt(os.open(self.path(raw), flags, perm))

    def open(self, raw):
        number = self.adopt(os.open(self.path(raw), os.O_RDONLY | os.O_CLOEXEC))
        self.readonly.add(number)
        return number

    def seek(self, number, offset, whence):
        self.span(number)
        if whence < 0 or whence > 2:
            raise OSError(errno.EINVAL, "whence")
        return os.lseek(self.fd(number), offset, whence)

    def sync(self, number):
        os.fsync(self.fd(number))
        return 0

    def lock(self, number, how):
        self.span(number)
        if how < 0 or how > 6 or how & 3 == 3:
            raise OSError(errno.EINVAL, "lock")
        real = self.fd(number)
        operation = [fcntl.LOCK_UN, fcntl.LOCK_SH, fcntl.LOCK_EX][how & 3]
        if how & 4:
            operation |= fcntl.LOCK_NB
        fcntl.flock(real, operation)
        return 0

    def resize(self, number, size):
        self.span(number)
        if size < 0:
            raise OSError(errno.EINVAL, "size")
        os.ftruncate(self.fd(number), size)
        return 0

    def rename(self, a, b):
        os.rename(self.path(a), self.path(b))
        return 0

    def unlink(self, raw):
        os.unlink(self.path(raw))
        return 0

    def mkdir(self, raw, perm):
        if perm < 0 or perm > 0o777:
            raise OSError(errno.EINVAL, "mkdir")
        os.mkdir(self.path(raw), perm)
        return 0

    def write(self, number, data):
        real = self.fd(number)
        view = memoryview(data)
        while view:
            view = view[os.write(real, view):]
        return len(data)

    def read(self, number, count):
        data = os.read(self.fd(number), count)
        return f"{len(data)} {data.hex()}"

    def close(self, number):
        real = self.fd(number)
        del self.fds[number]
        self.readonly.discard(number)
        os.close(real)
        return 0

    def run(self, op, args):
        try:
            return str(getattr(self, op)(*args))
        except OSError as e:
            return str(-e.errno)

    def finish(self):
        for real in self.fds.values():
            os.close(real)


def line(op, args):
    letter = {"create": "c", "open": "o", "seek": "s", "sync": "y", "lock": "l",
              "resize": "r", "rename": "n", "unlink": "u", "mkdir": "m",
              "write": "w", "read": "g", "close": "x"}[op]
    words = [hexed(a) if isinstance(a, bytes) else str(a) for a in args]
    if op == "write":
        words = [str(args[0]), hexed(args[1])]
    return " ".join([letter, *words])


def tree(base):
    found = {}
    for top, dirs, files in os.walk(base):
        for name in dirs + files:
            full = os.path.join(top, name)
            info = os.lstat(full)
            key = os.path.relpath(full, base)
            if os.path.islink(full):
                found[key] = ("link", os.readlink(full))
            elif os.path.isdir(full):
                found[key] = ("dir", info.st_mode & 0o777)
            else:
                found[key] = ("file", info.st_mode & 0o777, Path(full).read_bytes())
    return found


def setup(base):
    os.symlink("a", os.path.join(base, "s"))
    Path(base, "ro").write_bytes(b"read only\n")
    os.mkdir(os.path.join(base, "full"))
    Path(base, "full", "x").write_bytes(b"x")


def compare(probe, name, plan, count=None):
    """Run plan (a list of steps, or a function of the model that gives the
    next step) through Python first, then the same steps through the probe."""
    with tempfile.TemporaryDirectory() as kern_dir, tempfile.TemporaryDirectory() as py_dir:
        setup(kern_dir)
        setup(py_dir)
        cwd = os.getcwd()
        model = Model()
        steps = []
        want = []
        try:
            os.chdir(py_dir)
            for i in range(len(plan) if count is None else count):
                step = plan[i] if count is None else plan(model)
                steps.append(step)
                want.append(model.run(*step))
        finally:
            model.finish()
            os.chdir(cwd)
        script = "".join(line(op, args) + "\n" for op, args in steps)
        r = subprocess.run([probe], input=script.encode(), cwd=kern_dir,
                           capture_output=True, timeout=60)
        got = r.stdout.decode().splitlines()
        if r.returncode != 0:
            failures.append(f"{name}: probe exited {r.returncode}: {r.stderr.decode()}")
            return
        for i, (g, w) in enumerate(zip(got, want)):
            if g != w:
                failures.append(f"{name}: step {i} {line(*steps[i])}: kern {g}, python {w}")
                return
        check(f"{name} result count", len(got), len(want))
        check(f"{name} tree", tree(kern_dir), tree(py_dir))


NAMES = [b"a", b"b", b"c", b"d", b"d/x", b"d/y", b"a/x", b"s", b"ro", b"full",
         b"full/x", b"missing/x", b"", b"a\0b", b"x" * 256, b"y" * 4096,
         b"./b", b"d/../c"]


GOOD = [b"a", b"b", b"c", b"d", b"d/x", b"s", b"ro", b"full", b"full/x", b"missing/x"]
BAD_FDS = [40, -1, 2**31]


def stepper(rng):
    """Random steps that never write to a closed or read-only descriptor and
    never wait for a lock."""
    def step(model):
        open_fds = sorted(model.fds)
        writable = [n for n in open_fds if n not in model.readonly]
        fd = rng.choice(open_fds) if open_fds and rng.random() < 0.9 else rng.choice(BAD_FDS)
        roll = rng.random()
        if roll < 0.2:
            how = rng.choice([0, 1, 2, 3, 4, 5, 6, 7, 1, 5, 8, -1])
            perm = rng.choice([0o600, 0o644, 0o400, 0o777, 0o1000, -1])
            return ("create", [rng.choice(NAMES), how, perm])
        if roll < 0.25:
            return ("open", [rng.choice(GOOD)])
        if roll < 0.38 and writable:
            data = bytes(rng.randrange(256) for _ in range(rng.choice([0, 1, 5, 300])))
            return ("write", [rng.choice(writable), data])
        if roll < 0.48:
            return ("read", [fd, rng.choice([0, 1, 7, 512])])
        if roll < 0.56:
            return ("seek", [fd, rng.choice([0, 1, 3, -1, 100]), rng.choice([0, 1, 2, 3, -1])])
        if roll < 0.62:
            return ("resize", [fd, rng.choice([0, 2, 10, 5000, -1])])
        if roll < 0.66:
            return ("sync", [fd])
        if roll < 0.72:
            return ("lock", [fd, rng.choice([0, 4, 5, 6, 3, 7, -1])])
        if roll < 0.8:
            return ("rename", [rng.choice(NAMES), rng.choice(NAMES)])
        if roll < 0.86:
            return ("unlink", [rng.choice(NAMES)])
        if roll < 0.92:
            return ("mkdir", [rng.choice(NAMES), rng.choice([0o700, 0o755, 0o1000, -1])])
        return ("close", [fd])
    return step


def fixed_cases(probe):
    compare(probe, "write and read back", [
        ("create", [b"a", 2, 0o600]), ("write", [3, b"hello"]), ("seek", [3, 0, 0]),
        ("read", [3, 16]), ("resize", [3, 2]), ("seek", [3, 0, 2]), ("sync", [3]),
        ("close", [3]), ("open", [b"a"]), ("read", [3, 16])])
    compare(probe, "append after reading", [
        ("create", [b"log", 5, 0o600]), ("write", [3, b"one\n"]), ("seek", [3, 0, 0]),
        ("read", [3, 2]), ("write", [3, b"two\n"]), ("seek", [3, 0, 0]), ("read", [3, 64])])
    compare(probe, "replace by rename", [
        ("create", [b"t", 1, 0o600]), ("write", [3, b"old"]), ("close", [3]),
        ("create", [b"t.new", 2, 0o600]), ("write", [3, b"new"]), ("sync", [3]),
        ("close", [3]), ("rename", [b"t.new", b"t"]), ("open", [b"t"]), ("read", [3, 8])])
    compare(probe, "exclusive and emptying creation", [
        ("create", [b"e", 2, 0o640]), ("create", [b"e", 2, 0o640]), ("write", [3, b"abc"]),
        ("create", [b"e", 3, 0o600]), ("read", [4, 8]), ("create", [b"e", 0, 0]),
        ("create", [b"nope", 0, 0o600])])
    compare(probe, "links and directories", [
        ("create", [b"s", 1, 0o600]), ("create", [b"full", 1, 0o600]), ("mkdir", [b"full", 0o700]),
        ("mkdir", [b"m", 0o750]), ("create", [b"m/f", 2, 0o600]), ("unlink", [b"m"]),
        ("unlink", [b"m/f"]), ("rename", [b"m", b"full"]), ("rename", [b"missing", b"z"])])
    compare(probe, "locks on two descriptors", [
        ("create", [b"k", 1, 0o600]), ("create", [b"k", 0, 0o600]), ("lock", [3, 6]),
        ("lock", [4, 6]), ("lock", [4, 5]), ("lock", [3, 0]), ("lock", [4, 6]),
        ("lock", [3, 5]), ("lock", [4, 1]), ("lock", [3, 3]), ("lock", [3, 7])])
    compare(probe, "path guards", [
        ("create", [b"", 1, 0o600]), ("create", [b"a\0b", 1, 0o600]),
        ("create", [b"y" * 4095, 1, 0o600]), ("create", [b"y" * 4096, 1, 0o600]),
        ("mkdir", [b"", 0o700]), ("unlink", [b"y" * 5000]), ("rename", [b"", b"a"]),
        ("rename", [b"a", b"y" * 4096])])
    compare(probe, "descriptor guards", [
        ("sync", [40]), ("sync", [-1]), ("sync", [2**31]), ("seek", [40, 0, 0]),
        ("resize", [40, 0]), ("lock", [40, 1]), ("lock", [-5, 1]), ("seek", [40, 0, 5]),
        ("resize", [40, -1]), ("lock", [40, 9]), ("close", [40])])


def policy_cases(probe_source, tmp):
    out = os.path.join(tmp, "p")
    r = build(probe_source, out, "--io")
    check("needs --files", (r.returncode != 0, "--files" in r.stdout + r.stderr), (True, True))
    plain = os.path.join(tmp, "plain.kn")
    Path(plain).write_text("task {\n  proc main() {\n    try sync(1) else { return 1; }\n    return 0;\n  }\n}\n")
    r = build(plain, out, "--io")
    check("sync needs only --io", r.returncode, 0)
    r = build(plain, out, "--io", "--files")
    check("unused --files", r.returncode != 0, True)
    r = build(probe_source, out, "--io", "--files", "--files")
    check("repeated --files", r.returncode != 0, True)
    r = build(probe_source, out, "--files")
    check("--files without --io", r.returncode != 0, True)
    bound = os.path.join(tmp, "bound.kn")
    Path(bound).write_text("task {\n  proc main() {\n    try let r = sync(1) else { return 1; }\n    return r;\n  }\n}\n")
    check("sync binds nothing", build(bound, out, "--io").returncode != 0, True)
    unbound = os.path.join(tmp, "unbound.kn")
    Path(unbound).write_text("task {\n  buf p[8];\n  proc main() {\n    try create(p, 1, 1, 384) else { return 1; }\n    return 0;\n  }\n}\n")
    check("create needs a binding", build(unbound, out, "--io", "--files").returncode != 0, True)
    cross = ROOT / "kern-cross"
    if cross.exists():
        r = subprocess.run([cross, "--json", "build", probe_source, "--io", "--files",
                            "--target", "aarch64", "-o", out], capture_output=True, text=True, timeout=60)
        check("aarch64 fails closed", (r.returncode != 0, "aarch64" in r.stdout + r.stderr), (True, True))


def example_cases(tmp):
    saver = os.path.join(tmp, "save")
    r = build(str(ROOT / "examples" / "save.kn"), saver, "--io", "--files")
    if r.returncode != 0:
        failures.append(f"save example: {r.stdout} {r.stderr}")
        return
    with tempfile.TemporaryDirectory() as work:
        Path(work, "doc").write_bytes(b"old\n")
        data = bytes(range(256)) * 700
        r = subprocess.run([saver, "doc"], input=data, cwd=work, capture_output=True, timeout=30)
        check("save replaces", (r.returncode, Path(work, "doc").read_bytes() == data,
                                sorted(os.listdir(work))), (0, True, ["doc"]))
        os.mkdir(os.path.join(work, "doc.tmp"))
        r = subprocess.run([saver, "doc"], input=b"lost", cwd=work, capture_output=True, timeout=30)
        check("save keeps the old file", (r.returncode, Path(work, "doc").read_bytes() == data),
              (errno.EISDIR, True))


def manual_case(tmp):
    section = (ROOT / "docs" / "tasks.md").read_text().split("## File changes\n", 1)[1]
    source = os.path.join(tmp, "notes.kn")
    Path(source).write_text(section.split("```metallang\n", 1)[1].split("```", 1)[0])
    notes = os.path.join(tmp, "notes")
    r = build(source, notes, "--io", "--files")
    if r.returncode != 0:
        failures.append(f"manual: {r.stdout} {r.stderr}")
        return
    with tempfile.TemporaryDirectory() as work:
        for text in (b"one\n", b"two\n"):
            subprocess.run([notes], input=text, cwd=work, check=True, timeout=30)
        made = Path(work, "notes")
        check("manual appends", (made.read_bytes(), made.stat().st_mode & 0o077), (b"one\ntwo\n", 0))


def main():
    if sys.platform != "linux" or os.uname().machine != "x86_64":
        print("task_files: skipped, needs Linux x86-64")
        return 0
    seeds = int(sys.argv[1]) if len(sys.argv) > 1 else 300
    source = str(ROOT / "tests" / "files" / "probe.kn")
    with tempfile.TemporaryDirectory() as tmp:
        probe = os.path.join(tmp, "probe")
        r = build(source, probe, "--io", "--files")
        if r.returncode != 0:
            print(r.stdout, r.stderr)
            return 1
        fixed_cases(probe)
        for seed in range(seeds):
            rng = random.Random(seed)
            compare(probe, f"seed {seed}", stepper(rng), rng.choice([5, 20, 60]))
            if len(failures) > 10:
                break
        policy_cases(source, tmp)
        example_cases(tmp)
        manual_case(tmp)
    for f in failures:
        print("FAIL", f)
    print(f"task_files: {len(failures)} failures")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
