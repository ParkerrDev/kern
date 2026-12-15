"""Check Linux disk accounting against lstat on both native targets."""
import argparse
import json
import os
from pathlib import Path
import random
import resource
import shutil
import stat
import subprocess
import sys
import tempfile

from call_registers import replay_model

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from evaluation.cli import ranked_inputs as ranked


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


def shared_tree(root):
    # Visit z before a on an insertion-ordered filesystem. Include
    # punctuation that sorts before '/', raw bytes and prefix names.
    for name in ("z", "a/inner", "a/next", "a-tag", "a0", "empty", "last",
                 "a/inner/deeper", os.fsdecode(b"\xfe"), "line\nbreak", "tab\there"):
        (root / name).mkdir(parents=True)
    for i in range(280):
        src = root / "z" / f"link{i}"
        src.write_bytes(bytes([i % 251]) * (i+1))
        (root / "a/inner" / f"some-long-name-{i:03}").hardlink_to(src)
        (root / "a/next" / f"other{i:03}").hardlink_to(src)
    one = root / "a/inner/deeper/only"
    one.write_bytes(b"abcdefg")
    for name in ("a/inner/k", "a/next/r"):
        (root / name).hardlink_to(one)
    anchor = root / "a/first"
    anchor.write_bytes(b"prefix")
    for name in ("z/deferred", "a-tag/f", "a0/p"):
        (root / name).hardlink_to(anchor)
    for i, name in enumerate(("1", "10", "1.0", os.fsdecode(b"\xff"))):
        (root / "a/next" / name).write_bytes(b"n" * (i+1))
    (root / "z/alink").symlink_to("nonexistent")
    os.link(root / "z/alink", root / "a/next/alias", follow_symlinks=False)
    (root / "under").symlink_to("a")
    (root / "tree").symlink_to(".")
    # Only one link lies within the operand.
    (root.parent / "external").hardlink_to(root / "a/next/1")


def permutation_tree(root, reverse):
    dirs = ("z", "alpha/q", "alpha/other/deeper", "x")
    for directory in (reversed(dirs) if reverse else dirs):
        (root / directory).mkdir(parents=True)
    for i, paths in enumerate((("z/b", "alpha/q/longer", "alpha/other/deeper/c", "x/d"),
                               ("alpha/other/shallow", "alpha/other/deeper/a", "alpha/q/near"),
                               ("alpha/q/single", "alpha/q/another")), 1):
        first, *aliases = reversed(paths) if reverse else paths
        anchor = root / first
        anchor.write_bytes(b"a" * (i * 127))
        for name in aliases:
            (root / name).hardlink_to(anchor)


def report(root, depth, policy, disk, unit):
    # Independent tree oracle. Gather paths by identity and use the
    # standard path library to find the enclosing directory of all names.
    groups = {}
    children = {}
    for parent, dirs, files in os.walk(os.fsencode(root)):
        children[parent] = []
        for name in dirs + files:
            path = os.path.join(parent, name)
            s = os.lstat(path)
            if stat.S_ISDIR(s.st_mode):
                children[parent].append(path)
            else:
                groups.setdefault((s.st_dev, s.st_ino), []).append(path)
    charges = {p: os.lstat(p).st_blocks * 512 if disk else 0 for p in children}
    for names in groups.values():
        info = os.lstat(names[0])
        regular = stat.S_ISREG(info.st_mode) or stat.S_ISLNK(info.st_mode)
        size = info.st_size if regular else 0
        if disk:
            size = info.st_blocks * 512
        dirs = [os.path.dirname(p) for p in names]
        if policy == "lca":
            dirs = [os.path.commonpath(dirs)]
        elif policy == "first":
            dirs = [os.path.dirname(min(names))]
        for d in dirs:
            charges[d] += size

    output = bytearray()

    def walk(path, level):
        total = charges[path] + sum(walk(p, level+1) for p in children[path])
        if level <= depth:
            name = os.path.relpath(path, os.fsencode(root.parent))
            output.extend(b"%d\t%s\n" % ((total+unit-1)//unit, name))
        return total

    walk(os.fsencode(root), 0)
    return bytes(output)


def depth_checks(work, run):
    for name in ("tree", "shared"):
        root = work / name
        for depth in (0, 1, 2, 4095):
            for flags, policy in (([], "first"), (["--lca"], "lca"), (["-l"], "links")):
                for units, disk, unit in ((["-b"], False, 1), (["-k"], True, 1024)):
                    expected = report(root, depth, policy, disk, unit)
                    for width in ("1", "2", "4", "16"):
                        run(["-j", width, "-d", str(depth), *flags, *units, name+"///"], expected)
        for flags, disk, unit in ((["--allocated-bytes"], True, 1), (["-a"], False, 1024),
                                  (["-m"], True, 1048576)):
            run(["--max-depth", "3", "-x", *flags, name], report(root, 3, "first", disk, unit))
        for width in ("1", "2", "4"):
            run(["-j", width, "-s", "-b", "--count-links", name], report(root, 0, "links", False, 1))
    for flags, policy in (([], "first"), (["--lca"], "lca"), (["-l"], "links")):
        reports = []
        for name in ("forward", "reverse"):
            expected = report(work / name, 4, policy, False, 1)
            for width in ("1", "2", "16"):
                run(["-j", width, "-b", "-d", "4", *flags, name], expected)
            reports.append(sorted(expected.replace(name.encode(), b"root").splitlines()))
        if reports[0] != reports[1]:
            raise AssertionError("link ownership changed with directory order")
        for name in ("flat", "single", "chain"):
            expected = report(work / name, 8, policy, False, 1)
            run(["-j", "4", "-b", "-d", "8", *flags, name], expected)
    run(["-j", "4", "-d", "5", "-b", "tree/loop/"], b"1\ttree/loop\n")
    run(["-j", "2", "-d", "5", "-b", "--", "-name"], b"4\t-name\n")
    # The gate needs two descriptors and each private pipe needs two more.
    # Leave room for zero, one or two children before an attempted four.
    for limit in (5, 7, 8):
        run(["-j", "4", "-b", "-d", "3", "shared"], report(work / "shared", 3, "first", False, 1),
            setup=lambda n=limit: resource.setrlimit(resource.RLIMIT_NOFILE, (n, n)))
    for bad in (["-d"], ["-d", "-1"], ["-d", "4096"], ["--lca"], ["-d", "3", "-s"],
                ["-s", "-d", "0"], ["-d", "2", "-l", "--lca"],
                ["-d", "x"], ["-d", "9223372036854775808"]):
        run([*bad, "tree"])


def check(program, work):
    count = 0

    def run(args, expected=None, prefix=(), stdin=b"", status=2, setup=None):
        nonlocal count
        r = subprocess.run([*prefix, *program, *args], cwd=work, input=stdin, preexec_fn=setup,
                           capture_output=True, timeout=10)
        if expected is None:
            valid = r.returncode == status and not r.stdout and r.stderr
        else:
            valid = not r.returncode and not r.stderr and r.stdout == expected
        if not valid:
            raise AssertionError((args, expected, r))
        count += 1

    for flags in (["--top", "1"], ["--json", "-s"], ["--json", "--lca"],
                  ["--json", "--top", "4096"], ["--json", "--top", "0"],
                  ["--json", "--top", "-1"], ["--json", "--top", "4097"]):
        # The otherwise valid 4096 report selects paths containing invalid UTF-8.
        run([*flags, "tree"])
    for path in ("tree/dangling", "-name"):
        output = subprocess.check_output([*program, "--json", "-a", "--", path], cwd=work, timeout=10)
        row, = json.loads(output)["entries"]
        if row["path"] != path or row["name"] != Path(path).name or row["depth"] != 0:
            raise AssertionError(row)
    depth_checks(work, run)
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
            run(["-d", "0", "tree"], status=2)
            run(["-j", "2", "-d", "1", "tree"], status=1)
        finally:
            denied.chmod(0o755)
    if shutil.which("bwrap"):
        box = ["bwrap", "--unshare-all", "--die-with-parent", "--ro-bind", "/usr", "/usr",
               "--dev", "/dev", "--proc", "/proc", "--ro-bind", program[-1], program[-1],
               "--ro-bind", work / "cross", "/tree", "--tmpfs", "/tree/mount",
               "--file", "0", "/tree/mount/file", "--chdir", "/"]
        run(["-b", "/tree"], b"6\t/tree\n", box, b"1234")
        run(["-b", "-x", "/tree"], b"2\t/tree\n", box, b"1234")
        run(["-b", "-d", "1", "/tree"], b"4\t/tree/mount\n6\t/tree\n", box, b"1234")
        run(["-b", "-d", "1", "-x", "/tree"], b"2\t/tree\n", box, b"1234")
    print(f"{program[-1].name}: {count} checks")


def capacity_checks(work):
    # Exercise each exhaustion branch on the ordinary fixture without
    # creating a quarter of a million distinct inodes just to hit a cap.
    source = Path("utilities/ldu.pig").read_text()
    limits = (("words parent[262144]", "words parent[3]", b"traversal failed"),
              ("buf paths[33554432]", "buf paths[7]", b"traversal failed"),
              ("buf spellings[33554432]", "buf spellings[9]", b"linked paths exceed"),
              ("words owners[262144]", "words owners[1]", b"too many linked files"))
    for old, small, message in limits:
        if source.count(old) != 1:
            raise AssertionError(old)
        src = work / "small.pig"
        src.write_text(source.replace(old, small))
        for cmd, arch, prefix in (("./slop", "x86_64", []),
                                  ("./slop-cross", "aarch64", ["qemu-aarch64-static"])):
            binary = work / "small"
            subprocess.run([cmd, "build", src, "--io", "--workers", "--opt", "--no-solver",
                            "--target", arch, "-o", binary], check=True, timeout=10)
            r = subprocess.run([*prefix, binary, "-d", "0", "-b", "shared"], cwd=work,
                               capture_output=True, timeout=10)
            if r.returncode != 2 or r.stdout or message not in r.stderr:
                raise AssertionError((arch, small, r))
    src.write_text(source.replace("buf results[100663296]", "buf results[8]"))
    for arch, prefix in (("x86_64", []), ("aarch64", ["qemu-aarch64-static"])):
        subprocess.run(["./slop-cross", "build", src, "--io", "--workers", "--opt", "--no-solver",
                        "--target", arch, "-o", binary], check=True, timeout=10)
        r = subprocess.run([*prefix, binary, "-j", "2", "-d", "1", "shared"], cwd=work,
                           capture_output=True, timeout=10)
        if r.returncode != 1 or r.stdout or b"task failed" not in r.stderr:
            raise AssertionError((arch, r))
    print("Five reduced limits checked on both targets")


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


def uneven_tree(work, programs):
    # A chain, a wide frontier and uneven branches. More than 128 linked
    # identities force the parent to grow its table during the merge.
    rng = random.Random(203752)
    root = work / "layout"
    first = root / "one/two"
    first.mkdir(parents=True)
    branches = [first / f"set-{n}" for n in range(39)]
    for child in branches:
        child.mkdir()
    for n in range(191):
        child = rng.choice(branches) / f"deep{n}"
        child.mkdir()
        branches.append(child)
    folders = [root, root / "one", first, *branches]
    for i, folder in enumerate(folders):
        path = folder / f"{i}.txt"
        with path.open("xb") as file:
            file.write(bytes([i]) * (13+i))
            file.flush()
            os.fsync(file.fileno())
        for j in range(rng.randrange(9)):
            (rng.choice(folders) / f"{i}-{j}").hardlink_to(path)
    for i in range(20):
        (branches[i] / f"tag{i}").symlink_to("here")
    for flags, policy in (([], "first"), (["--lca"], "lca"), (["-l"], "links")):
        for mode, depth, unit in (("-b", 4095, 1), ("-k", 5, 1024)):
            expected = report(root, depth, policy, mode == "-k", unit)
            for program in programs:
                for width in range(1, 17):
                    args = [*program, "-d", str(depth), "-j", str(width), mode, *flags, root.name]
                    r = subprocess.run(args, cwd=work, capture_output=True, timeout=10)
                    if r.returncode or r.stderr or r.stdout != expected:
                        raise AssertionError((args, r.returncode, r.stderr))
    print("96 uneven tree checks per target across all 16 worker counts")


def ranked_tree(tree):
    for i in range(80):
        folder = tree / f"group{i:03}"
        folder.mkdir(parents=True)
        for j in range(6):
            with (folder / f"{j}.dat").open("xb") as f:
                if j == 0:
                    f.write(bytes([i]) * (327 + i * 241))
                    f.flush()
                    os.fsync(f.fileno())
                else:
                    f.truncate((i % 17 + j) * 5003)
    for path in ("a/inner", "a-tag", "å/π", "x"*204 + "/" + "y"*200):
        (tree / path).mkdir(parents=True)
        (tree / path / '"\\\x01\t\n').write_bytes(b"short")
    anchor = tree / "group070/1.dat"
    for alias in ("a/inner/shared", "a-tag/first", "root"):
        (tree / alias).hardlink_to(anchor)
    (tree / "pointer").symlink_to("missing")
    os.link(tree / "pointer", tree / "å/π/link", follow_symlinks=False)
    os.mkfifo(tree / "named pipe")


def rank_checks(work, programs):
    tree = work / "ranking/tree"
    ranked_tree(tree)
    for links in (False, True):
        summary, rows = ranked.inventory(tree, links)
        for units, limit, depth in (([], 1, None), (["-a"], 20, None), (["-b"], 64, 2),
                                    (["-k"], 64, 1), (["-a"], 4096, None), ([], 12, 0)):
            flags = ["--json", *units]
            if links:
                flags += ["-l"]
            if limit != 20:
                flags += ["--top", str(limit)]
            if depth is not None:
                flags += ["-d", str(depth)]
            expected = ranked.Expected(summary, rows, units in (["-a"], ["-b"]), limit, depth)
            reference = None
            for program in programs:
                for width in ("1", "2", "16"):
                    args = [*program, *flags, "-j", width, "tree"]
                    r = subprocess.run(args, cwd=tree.parent, capture_output=True, timeout=10)
                    if r.returncode or r.stderr or (limit == 4096 and len(r.stdout) <= 131072):
                        raise AssertionError((args, r.returncode, r.stderr, len(r.stdout)))
                    ranked.verify(r.stdout, "test", expected)
                    output = json.loads(r.stdout)
                    elapsed = output.pop("scan_ms")
                    if type(elapsed) is not int or elapsed < 0:
                        raise AssertionError(elapsed)
                    for key in expected["sizes"]:
                        order = [(-row["bytes"], row["path"]) for row in output[key]]
                        if order != sorted(order):
                            raise AssertionError((args, key, "tie order"))
                    if reference is not None and output != reference:
                        raise AssertionError((args, "rankings changed"))
                    reference = output
    print("36 ranked reports per target with tied cutoffs, long paths and linked names")


def reduced_tree(tree, counts):
    for prefix, count in zip(("a", "a-tag", "z"), counts, strict=True):
        for i in range(count):
            leaf = tree / prefix / f"d{i:02}" / "sub"
            leaf.mkdir(parents=True)
            (leaf / "item").write_bytes(b"x"*(17*i+ord(prefix[0])))
    # A linked name in the undivided prefix, interleaved retained and
    # finished branches, and a winning name under the second root.
    anchors = ("a-tag/d01/sub/item", "a/d00/sub/item", "z/d00/sub/item")
    for name, paths in zip(anchors, (("a/d00/sub/copy", "z/d00/other"),
                                    ("before", "a-tag/d00/sub/link"),
                                    ("a/d00/alias", "z/d00/sub/x")), strict=True):
        for alias in paths:
            (tree / alias).hardlink_to(tree / name)


def early_checks(work, programs):
    # Test both directions across the cutoff of twice the requested limit.
    total = 0
    for index, counts in enumerate(((1, 2, 19), (19, 21, 1), (19, 23, 17))):
        tree = work / f"cut{index}" / "tree"
        reduced_tree(tree, counts)
        for links in (True, False):
            info, rows = ranked.inventory(tree, links)
            for limit, depth in ((1, None), (2, 1), (7, 3), (19, None)):
                expected = ranked.Expected(info, rows, True, limit, depth)
                flags = ["-a", "--json", "--top", str(limit)]
                if links:
                    flags.append("-l")
                if depth is not None:
                    flags += ["-d", str(depth)]
                reference = None
                for program in programs:
                    for width in (1, 2, 3):
                        args = [*program, *flags, "-j", str(width), "tree"]
                        raw = subprocess.check_output(args, cwd=tree.parent, timeout=10)
                        ranked.verify(raw, "compact", expected)
                        actual = json.loads(raw)
                        actual.pop("scan_ms")
                        if reference is not None and actual != reference:
                            raise AssertionError((args, index, "changed after folding"))
                        reference = actual
                total += 3
    print(f"{total} directory ranking checks per target across the transfer cutoff")


def reduced_limits(work):
    # Each worker fits separately. Even with all its rows finalized locally,
    # the full tree must still exceed these two independent limits.
    base = work / "limits"
    for name in ("a", "b"):
        for i in range(8):
            (base / "tree" / name / str(i)).mkdir(parents=True)
    source = Path("utilities/ldu.pig").read_text()
    src, binary = work / "capacity.pig", work / "capacity"
    for decl, small, reason in (("words parent[262144]", "words parent[13]", b"too many directories"),
                                ("buf paths[33554432]", "buf paths[96]", b"traversal failed")):
        src.write_text(source.replace(decl, small))
        for arch, prefix in (("x86_64", []), ("aarch64", ["qemu-aarch64-static"])):
            subprocess.run(["./slop-cross", "build", src, "--io", "--workers", "--opt", "--no-solver",
                            "--target", arch, "-o", binary], check=True, timeout=10)
            cmd = [*prefix, binary, "--json", "--top", "1", "-j", "2", "tree"]
            result = subprocess.run(cmd, cwd=base, capture_output=True, timeout=10)
            if result.returncode != 2 or result.stdout or reason not in result.stderr:
                raise AssertionError(result)
    print("Global directory and path limits checked after worker reduction")


def large_shares(work):
    # Exercise the overflow branch without requiring petabytes of storage.
    tree = work / "shares"
    tree.mkdir()
    for n in (1, 31, 32):
        (tree / str(n)).write_bytes(b"x"*n)
    src, binary = work / "shares.pig", work / "large"
    code = Path("utilities/ldu.pig").read_text()
    for expr in ("let whole=amount[0]", "let share=percent(cost[id]"):
        if code.count(expr) != 1:
            raise AssertionError(expr)
        code = code.replace(expr, expr+"*200000000000000")
    src.write_text(code)
    for arch, prefix in (("x86_64", []), ("aarch64", ["qemu-aarch64-static"])):
        subprocess.run(["./slop-cross", "build", src, "--io", "--workers", "--opt", "--no-solver",
                        "--target", arch, "-o", binary], check=True, timeout=10)
        out = subprocess.check_output([*prefix, binary, "--json", "-b", "shares"], cwd=work, timeout=10)
        if [row["share_pct"] for row in json.loads(out)["entries"]] != [50, 48.44, 1.56]:
            raise AssertionError(out)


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
    reference = None
    for program in programs:
        for mode, amount in (("--allocated-bytes", allocated), ("-b", logical)):
            for width in ("1", "2"):
                got = subprocess.check_output([*program, "-j", width, mode, root], timeout=90)
                if got != b"%d\t%s\n" % (amount, os.fsencode(root)):
                    raise AssertionError((program, width, mode, got))
            for policy in ([], ["--lca"]):
                got = subprocess.check_output([*program, "-j", "2", "-d", "0", mode, *policy, root],
                                              timeout=90)
                if got != b"%d\t%s\n" % (amount, os.fsencode(root)):
                    raise AssertionError((program, policy, mode, got))
        for width in ("1", "2"):
            rows = subprocess.check_output([*program, "-j", width, "-d", "4095", "-b", root], timeout=90)
            if reference is None:
                reference = rows
            if rows != reference:
                raise AssertionError((program, width, "large directory order or total changed"))
        print(f"{program[-1].name}: 10 large checks, {visits} visits, {len(seen)} identities")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scale", type=Path, help="existing hard-link tree")
    args = parser.parse_args()
    programs = ([Path("build/ldu").resolve()],
                [shutil.which("qemu-aarch64-static"), Path("build/ldu.arm").resolve()])
    with tempfile.TemporaryDirectory(dir="build") as scratch:
        work = Path(scratch).resolve()
        replay_model(work, "DirectorySizes", {
            "": "finalized climb",
            "propext": "earlier_zero later_credit transfer exact_roll common_exact",
            "propext, Quot.sound": "least_path stable_owner shared stable_ancestor",
        })
        replay_model(work, "Capture", {
            "": "first",
            "propext, Quot.sound": "bounded ordered exact overflow last spare advance coverage disjoint prior fresh",
            "propext, Classical.choice, Quot.sound": "progress",
        })
        replay_model(work, "Ranked", {
            "": "start",
            "propext": "append allEarlier reject merge",
            "propext, Quot.sound": "monotone insert replace noHiddenWinner sameTop roundHalfUp fastProduct nameBounds separate",
            "propext, Classical.choice, Quot.sound": "residueStep",
        })
        replay_model(work, "EarlyTotals", {
            "propext": "seeded unchanged prefixCount",
            "propext, Quot.sound": "stable swap commute reorder delay monotone increasing unique remap",
            "propext, Classical.choice, Quot.sound": "closed twoPhase",
        })
        compiler(work)
        shared_tree(work / "shared")
        capacity_checks(work)
        permutation_tree(work / "forward", False)
        permutation_tree(work / "reverse", True)
        create(work / "tree")
        prefix_cases(work)
        (work / "-name").write_bytes(b"dash")
        (work / "cross/mount").mkdir(parents=True)
        (work / "cross/local").write_bytes(b"ab")
        for program in programs:
            check(program, work)
        rank_checks(work, programs)
        early_checks(work, programs)
        reduced_limits(work)
        large_shares(work)
        if args.scale:
            uneven_tree(work, programs)
    if args.scale:
        large_tree(args.scale, programs)
