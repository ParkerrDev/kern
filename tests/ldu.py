"""Check Linux disk accounting against lstat on both native targets."""
import argparse
import os
from pathlib import Path
import shutil
import stat
import subprocess
import tempfile


def totals(path):
    seen = set()
    allocated = logical = 0
    for entry in [path, *path.rglob("*")]:
        info = entry.lstat()
        identity = info.st_dev, info.st_ino
        if identity in seen:
            continue
        seen.add(identity)
        allocated += info.st_blocks * 512
        if stat.S_ISREG(info.st_mode) or stat.S_ISLNK(info.st_mode):
            logical += info.st_size
    return allocated, logical


def create(root):
    root.mkdir()
    anchor = root / ".prefix"
    anchor.write_bytes(b"contents" * 4099)
    (root / "alias").hardlink_to(anchor)
    (root / "dangling").symlink_to("missing")
    (root / "loop").symlink_to(".")
    (root / "empty").touch()
    os.mkfifo(root / "pipe")
    with (root / "sparse").open("wb") as sparse:
        sparse.truncate(32 * 2**30 + 1)
    for i in range(24):
        child = root / f"branch {i}" / "sub"
        child.mkdir(parents=True)
        (child / "hard").hardlink_to(anchor)
        os.link(root / "dangling", child / "link", follow_symlinks=False)
        (child / os.fsdecode(b"\xff")).write_bytes(b"a" * (i + 1))
        if i == 0:
            other = child / "shared"
            other.write_bytes(b"z" * 10763)
        else:
            (child / "shared").hardlink_to(other)
    for entry in (anchor, other):
        with entry.open("rb") as src:
            os.fsync(src.fileno())


def check(program, work):
    count = 0

    def run(args, expected=None, prefix=(), stdin=b"", status=2):
        nonlocal count
        r = subprocess.run([*prefix, *program, *args], cwd=work, input=stdin,
                           capture_output=True, timeout=10)
        if expected is None:
            valid = r.returncode == status and not r.stdout and r.stderr
        else:
            valid = not r.returncode and not r.stderr and r.stdout == expected
        if not valid:
            raise AssertionError((args, expected, r))
        count += 1

    disk, logical = totals(work / "tree")
    for width in ("1", "2", "4", "16"):
        for flags, amount in ((["-s"], (disk+1023)//1024),
                              (["--allocated-bytes"], disk),
                              (["-b"], logical), (["-a"], (logical+1023)//1024)):
            for option in ([], ["-x"]):
                run(["-j", width, *option, *flags, "tree"], b"%d\ttree\n" % amount)
    run(["tree///"], b"%d\ttree///\n" % ((disk+1023)//1024))
    for path in ("chain", "flat", "single"):
        disk, logical = totals(work / path)
        for width in ("1", "2", "4"):
            for mode, amount in (("--allocated-bytes", disk), ("-b", logical)):
                run(["-j", width, mode, path], b"%d\t%s\n" % (amount, os.fsencode(path)))
    for name in ("tree/dangling", "tree/loop/", "tree/sparse", "tree/pipe",
                 "tree/empty", "tree/alias", "-name"):
        size = (work / name).lstat().st_size
        run(["-b", "--", name], b"%d\t%s\n" % (size, os.fsencode(name)))
    for args in ([], ["-b"], ["-s", ""], ["-x", "missing"], ["--"], ["-name"],
                 ["-j", "tree"], ["--", "tree", "tree"], ["-q", "tree"],
                 ["tree", "tree"], ["-j", "0", "tree"], ["-j", "17", "tree"],
                 ["-j", "x", "tree"], ["-j", "-2", "tree"]):
        run(args)
    if os.geteuid():
        denied = work / "tree/branch 5"
        denied.chmod(0)
        try:
            run(["-j", "1", "tree"], status=1)
            run(["-j", "4", "tree"], status=1)
        finally:
            denied.chmod(0o755)
    if shutil.which("bwrap"):
        box = ["bwrap", "--unshare-all", "--die-with-parent", "--ro-bind", "/usr", "/usr",
               "--dev", "/dev", "--proc", "/proc", "--ro-bind", program[-1], program[-1],
               "--ro-bind", work / "cross", "/tree", "--tmpfs", "/tree/mount",
               "--file", "0", "/tree/mount/file", "--chdir", "/"]
        run(["-b", "/tree"], b"6\t/tree\n", box, b"1234")
        run(["-b", "-x", "/tree"], b"2\t/tree\n", box, b"1234")
    print(f"{program[-1].name}: {count} checks")


def compiler(work):
    for op in ("diskmeta(p,1,0,a)", "childdisk(3,p,0,1,a)"):
        for n in (6, 7):
            src = work / "meta.pig"
            src.write_text(f"task(1){{buf p[4];words a[{n}];proc main(){{"
                           f"try {op} else{{return 1;}} return 0;}}}}")
            r = subprocess.run(["./slop", "--json", "check", src, "--io", "--no-solver"],
                               capture_output=True, timeout=5)
            if (n == 7 and r.returncode) or (n == 6 and
                    (not r.returncode or b'"E75"' not in r.stdout + r.stderr)):
                raise AssertionError(r)


def prefix_cases(work):
    # Prefix-only hard links, a deep prefix and a split after a single child.
    for root in ("flat", "chain/deep/path", "single"):
        base = work / root
        base.mkdir(parents=True)
        original = base / "a"
        original.write_bytes(b"a" * 8193)
        (base / "b").hardlink_to(original)
        (base / "ordinary").write_bytes(b"b" * 9217)
        if root != "flat":
            child = base / "child"
            child.mkdir()
            (child / "alias").hardlink_to(original)
            (child / "nested").write_bytes(b"c" * 16385)
        if root.startswith("chain"):
            (base / "second").mkdir()
            (base / "second/other").hardlink_to(original)


def large_tree(root, programs):
    # Optional existing fixture. Avoid creating hundreds of thousands of entries.
    seen = set()
    visits = allocated = logical = 0
    todo = [root]
    while todo:
        path = todo.pop()
        info = path.lstat()
        if stat.S_ISDIR(info.st_mode):
            todo.extend(path.iterdir())
        elif info.st_nlink > 1:
            visits += 1
            identity = info.st_dev, info.st_ino
            if identity in seen:
                continue
            seen.add(identity)
        allocated += info.st_blocks * 512
        if stat.S_ISREG(info.st_mode) or stat.S_ISLNK(info.st_mode):
            logical += info.st_size
    if visits <= 262144 or len(seen) >= 262144:
        raise ValueError("expected more visits than slots but fewer distinct linked files")
    for program in programs:
        for mode, amount in (("--allocated-bytes", allocated), ("-b", logical)):
            for width in ("1", "2"):
                got = subprocess.check_output([*program, "-j", width, mode, root], timeout=90)
                if got != b"%d\t%s\n" % (amount, os.fsencode(root)):
                    raise AssertionError((program, width, mode, got))
        print(f"{program[-1].name}: 4 large checks, {visits} visits, {len(seen)} identities")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scale", type=Path, help="existing hard-link tree")
    args = parser.parse_args()
    programs = ([Path("build/ldu").resolve()],
                [shutil.which("qemu-aarch64-static"), Path("build/ldu.arm").resolve()])
    with tempfile.TemporaryDirectory(dir="build") as scratch:
        work = Path(scratch).resolve()
        compiler(work)
        create(work / "tree")
        prefix_cases(work)
        (work / "-name").write_bytes(b"dash")
        (work / "cross/mount").mkdir(parents=True)
        (work / "cross/local").write_bytes(b"ab")
        for program in programs:
            check(program, work)
    if args.scale:
        large_tree(args.scale, programs)
