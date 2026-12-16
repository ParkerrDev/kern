"""Public lfind controls on a trusted executable. No acceptance scoring."""
import argparse
from collections import Counter
from dataclasses import dataclass
import fnmatch
from hashlib import sha1, sha256
from itertools import product
import json
import os
from pathlib import Path
import platform
import resource
import shutil
import subprocess
import tempfile


@dataclass(frozen=True)
class Case:
    name: str
    args: tuple
    paths: tuple = ()
    status: int = 0
    channel: str = "nul"
    exact: bytes = b""
    diagnostic: bytes = b""


def files(root, data):
    for name, contents in data.items():
        with open(os.path.join(os.fsencode(root), name), "xb") as stream:
            stream.write(contents)


def tree(root):
    for name in ("tree", "tree/a", "tree/b", "tree/empty", "tree/a/d"):
        (root / name).mkdir()
    files(root, {b"tree/a/f": b"abc", b"tree/a/d/f": b"", b"tree/b/c": b"12345",
                 b"tree/x": b"x", b"tree/.dot": b"123", b"tree/a/-file": b"abc",
                 b"tree/a/odd\xff": b"\0\1", b"tree/b/two\nlines": b"0", b"-root": b""})
    os.link(root / "tree/a/f", root / "tree/copy")
    os.symlink("a", root / "tree/alias")
    os.symlink("alias", root / "tree/chain")
    os.symlink("missing", root / "tree/dangling")
    os.symlink("x/missing", root / "tree/notdir")
    os.symlink("tree", root / "base")
    dirs = (b"tree", b"tree/a", b"tree/b", b"tree/a/d", b"tree/empty")
    links = (b"tree/alias", b"tree/chain", b"tree/dangling", b"tree/notdir")
    regular = (b"tree/a/f", b"tree/a/d/f", b"tree/a/-file", b"tree/b/c", b"tree/x",
               b"tree/.dot", b"tree/b/two\nlines", b"tree/a/odd\xff", b"tree/copy")
    return dirs, links, regular


def selection(root):
    dirs, links, regular = tree(root)
    all_paths = dirs + links + regular
    yield Case("help", ("--help",), channel="help")
    yield Case("version", ("--version",), channel="version")
    yield Case("implicit-root", ("-maxdepth", "0"), channel="raw", exact=b".\n")
    yield Case("implicit-print", ("tree/x",), channel="raw", exact=b"tree/x\n")
    yield Case("newline-print", (b"tree/b/two\nlines", "-print"), channel="raw",
               exact=b"tree/b/two\nlines\n")
    yield Case("dash-root", ("--", "-root", "-print0"), (b"-root",))
    yield Case("all", ("tree", "-print0"), all_paths)
    yield Case("repeat-roots", ("tree", "tree", "-print0"), all_paths * 2)
    yield Case("min0-max0", ("tree", "-mindepth", "0", "-maxdepth", "0", "-print0"), (b"tree",))
    yield Case("depth-interval", ("tree", "-mindepth", "2", "-maxdepth", "2", "-print0"),
               tuple(x for x in all_paths if x.count(b"/") == 2))
    yield Case("impossible-depth", ("tree", "-mindepth", "3", "-maxdepth", "1", "-print0"))
    yield Case("filter-parents", ("tree", "-name", "f", "-print0"), (b"tree/a/f", b"tree/a/d/f"))
    yield Case("slash-basename", ("tree/a/", "-name", "a", "-print0"), (b"tree/a/",))
    yield Case("absolute-root", ("/", "-maxdepth", "0", "-name", "/", "-print0"), (b"/",))
    yield Case("raw-class", ("tree", "-name", b"odd[\x80-\xff]", "-print0"), (b"tree/a/odd\xff",))
    yield Case("across-slashes", ("tree", "-path", "tree/*/f", "-print0"),
               (b"tree/a/f", b"tree/a/d/f"))
    yield Case("suffix-raw", ("tree", "-name", b"**\xff", "-print0"), (b"tree/a/odd\xff",))
    yield Case("suffix-boundary", ("tree", "-name", "*a/f", "-print0"))
    yield Case("suffix-path", ("tree", "-path", "*a/f", "-print0"), (b"tree/a/f",))
    yield Case("suffix-slashed-root", ("tree/a////", "-maxdepth", "0", "-name", "*a", "-print0"),
               (b"tree/a////",))
    yield Case("suffix-trailing-path", ("tree/a////", "-path", "*a////", "-print0"), (b"tree/a////",))
    yield Case("suffix-equal", ("tree", "-name", "*copy", "-print0"), (b"tree/copy",))
    yield Case("suffix-newline", ("tree", "-name", b"*\nlines", "-print0"), (b"tree/b/two\nlines",))
    yield Case("glob-classes", ("tree", "-path", "tree/[a-b]/?", "-print0"),
               (b"tree/a/f", b"tree/a/d", b"tree/b/c"))
    yield Case("empty-pattern", ("tree", "-name", "", "-print0"))
    for kind, expected in [("f", regular), ("l", links), ("d", dirs)]:
        yield Case("type-" + kind, ("-P", "tree", "-type", kind, "-print0"), expected)
    for limit, expected in [
        ("3", (b"tree/a/f", b"tree/a/-file", b"tree/.dot", b"tree/copy")),
        ("-2c", (b"tree/x", b"tree/a/d/f", b"tree/b/two\nlines")),
        ("+3", (b"tree/b/c",)), ("0c", (b"tree/a/d/f",)), ("+9223372036854775807c", ()),
    ]:
        yield Case("size-" + limit, ("tree", "-type", "f", "-a", "-size", limit, "-print0"), expected)
    yield Case("precedence", ("tree", "(", "-name", "x", "-o", "-type", "d", "-a",
                              "!", "-name", "a", ")", "-print0"),
               (b"tree/x",) + tuple(d for d in dirs if d != b"tree/a"))
    yield Case("nested", ("tree", "-not", "(", "!", "-type", "f", "-or", "(",
                          "-size", "-3", "-o", "-size", "+3", ")", ")", "-and", "-print0"),
               (b"tree/a/f", b"tree/a/-file", b"tree/.dot", b"tree/copy"))
    yield Case("double-not", ("tree", "!", "!", "-name", "copy", "-print0"), (b"tree/copy",))
    yield Case("or-action", ("tree", "-type", "d", "-o", "-print0"), links + regular)
    yield Case("and-action", ("tree", "-name", "x", "-print0", "-o", "-name", "f", "-print0"),
               (b"tree/x", b"tree/a/f", b"tree/a/d/f"))
    yield Case("multiple-actions", ("tree/x", "-print0", "-print"), channel="raw",
               exact=b"tree/x\0tree/x\n")
    yield Case("short-circuit", ("tree", "(", "-type", "d", "-o", "-type", "l", ")",
                                 "-o", "-print0"), regular)
    yield Case("branched-actions", ("tree", "!", "(", "-type", "l", "-o", "-name", "f", ")",
               "(", "-type", "d", "-print0", "-o", "-type", "f", "-size", "3", "-print0", ")"),
               dirs + (b"tree/a/-file", b"tree/.dot", b"tree/copy"))
    yield Case("both-actions-skipped", ("tree/x", "(", "-name", "x", "-o", "-print", ")",
               "-size", "0", "-print0"))
    yield Case("deep-expression", ("tree/x",) + ("(",) * 4096 + ("!",) * 4096 +
               ("-type", "f") + (")",) * 4096 + ("-print0",), (b"tree/x",))
    yield Case("many-joins", ("tree/x",) + ("-type", "f") * 2048 + ("-print0",), (b"tree/x",))


def aliases(root):
    children = (b"/d", b"/d/f", b"/f", b"/-file", b"/odd\xff")
    yield Case("root-link", ("base", "-print0"), (b"base",))
    yield Case("slash-link", ("-P", "base/", "-print0"), (b"base/",))
    yield Case("many-trailing-slashes", ("-P", "base////", "-type", "l", "-print0"), (b"base////",))
    yield Case("follow-slash", ("-L", "base/", "-maxdepth", "1", "-name", "x", "-print0"),
               (b"base/x",))
    yield Case("follow-root", ("-L", "base", "-maxdepth", "1", "-name", "x", "-print0"),
               (b"base/x",))
    yield Case("last-policy", ("-L", "-P", "base", "-print0"), (b"base",))
    yield Case("link-parents", ("-L", "tree/a", "tree/alias", "tree/chain", "-mindepth", "1", "-print0"),
               tuple(base + child for base in (b"tree/a", b"tree/alias", b"tree/chain") for child in children))
    yield Case("follow-broken", ("-L", "tree", "-type", "l", "-print0"), (b"tree/dangling", b"tree/notdir"))
    (root / "cycle").mkdir()
    (root / "cycle/sub").mkdir()
    (root / "cycle/ok").touch()
    os.symlink("..", root / "cycle/sub/up")
    os.symlink(".", root / "cycle/here")
    os.symlink("sub", root / "cycle/again")
    os.symlink("../tree/a", root / "cycle/outside")
    os.symlink("self", root / "self")
    os.symlink("right", root / "left")
    os.symlink("left", root / "right")
    yield Case("no-expansion", ("-P", "cycle", "self", "left", "-print0"),
               (b"cycle", b"cycle/sub", b"cycle/sub/up", b"cycle/ok", b"cycle/here",
                b"cycle/again", b"cycle/outside", b"self", b"left"))
    yield Case("active-ancestors", ("-L", "cycle", "-print0"),
               (b"cycle", b"cycle/sub", b"cycle/ok", b"cycle/again", b"cycle/outside") +
               tuple(b"cycle/outside" + child for child in children), 1)
    yield Case("pruned-cycle", ("-L", "cycle", "-maxdepth", "0", "-print0"), (b"cycle",))
    yield Case("kernel-loop", ("-L", "self", "left", "tree/x", "-print0"), (b"tree/x",), 1)
    yield Case("bad-root", ("no-such-root", "tree/x", "-print0"), (b"tree/x",), 1)
    yield Case("escaped-stderr", ("-L", b"\x1b[31m\n\\raw\xff", "-print0"), status=1,
               diagnostic=b"\\x1b[31m\\x0a\\x5craw\\xff: 2\n")
    yield Case("regular-slash", ("tree/x/", "-print0"), status=1)
    yield Case("empty-root", ("", "-print0"), status=1)
    exact = b"tree" + b"/" * 4090 + b"x"
    yield Case("fit-path", (exact, "-print0"), (exact,))
    yield Case("too-long-child", (b"tree" + b"/" * 4091, "-mindepth", "1", "-print0"), status=1)
    yield Case("long-root", ("a" * 4096, "-print0"), status=1)
    if os.geteuid() != 0:
        (root / "denied").mkdir()
        (root / "denied/item").touch()
        (root / "denied").chmod(0)
        try:
            yield Case("denied", ("denied", "tree/x", "-print0"), (b"denied", b"tree/x"), 1)
            yield Case("no-open-at-limit", ("denied", "-maxdepth", "0", "-print0"), (b"denied",))
        finally:
            (root / "denied").chmod(0o700)
        (root / "denied").chmod(0o400)
        try:
            yield Case("list-without-search", ("denied", "tree/x", "-print0"), (b"denied", b"tree/x"), 1,
                       diagnostic=b"denied/item: 13\n")
            yield Case("cannot-trust-type", ("denied", "-type", "f", "-print0"), status=1,
                       diagnostic=b"denied/item: 13\n")
        finally:
            (root / "denied").chmod(0o700)

def globs(root, full):
    names = tuple(bytes(row) for n in (1, 2, 3) for row in product(b"abX.[*]?", repeat=n)
                  if bytes(row) not in (b".", b".."))
    (root / "glob").mkdir()
    files(root, {b"glob/" + name: b"" for name in names})
    pats = [b"*", b"?*", b"[ab]?", b"*a*b*", b"*X??", b"*[!X]*", b"[]a]", b"[a-c]*",
            b"**a**", b"?*?*?", b"[[]*", b"*[*]", b"*[?]", b"[!a-b]??", b"[]-]"]
    if full:
        pats += [b"".join(p) for p in product((b"*", b"a", b"[a-b]", b"[!X]", b"?"), repeat=3)]
    for i, pat in enumerate(pats):
        expected = tuple(b"glob/" + name for name in names if fnmatch.fnmatchcase(name, pat))
        yield Case(f"glob-{i}", ("glob", "-mindepth", "1", "-name", pat, "-print0"), expected)
    for escaped in (b"*", b"?", b"["):
        yield Case("literal-" + escaped.decode(), ("glob", "-name", b"\\" + escaped, "-print0"),
                   (b"glob/" + escaped,))
        yield Case("escaped-suffix-"+escaped.decode(), ("glob", "-name", b"*\\"+escaped, "-print0"),
                   tuple(b"glob/"+x for x in names if x.endswith(escaped)))


def tracked(root):
    # The expected stream comes from Git. Worktree changes after staging
    # must neither hide an indexed name nor add a new one.
    def git(repo, *args, data=None):
        return subprocess.run(["git", *args], cwd=repo, input=data, capture_output=True,
                              env={"PATH": os.defpath, "LC_ALL": "C", "GIT_CONFIG_NOSYSTEM": "1",
                                   "GIT_CONFIG_GLOBAL": os.devnull},
                              timeout=15, check=True).stdout

    for fmt in ("sha1", "sha256"):
        base = "tracked-" + fmt
        repo = root/base
        repo.mkdir()
        git(repo, "init", "-q", "-b", "master", "--object-format="+fmt)
        (repo/"src").mkdir()
        files(repo, {b"src/a.py": b"x", b"src/aa.py": b"y", b"src/d\n\xff": b"z",
                     b".config": b"", b"lost": b"", b"src/" + b"f"*220: b"",
                     b"tool": b"#!/bin/sh\n"})
        (repo/"tool").chmod(0o755)
        (repo/"link").symlink_to("missing")
        git(repo, "add", ".")
        git(repo, "write-tree")
        (repo/"lost").unlink()
        (repo/"untracked").touch()
        for v in (2, 3, 4):
            if v == 3:
                git(repo, "update-index", "--skip-worktree", "src/a.py")
                (repo/"intent").touch()
                git(repo, "add", "-N", "intent")
            git(repo, "update-index", f"--index-version={v}")
            index = (repo/".git/index").read_bytes()
            if int.from_bytes(index[4:8], "big") != v:
                raise AssertionError(("unexpected Git index version", v))
            names = git(repo, "ls-files", "-z").split(b"\0")[:-1]
            rows = [base.encode()+b"/"+name for name in names]
            label = f"{base}-v{v}"
            args = ("--tracked", base)
            raw = b"".join(row+b"\0" for row in rows)
            yield Case(label, (*args, "-print0"), channel="raw", exact=raw)
            yield Case(label+"-suffix", (*args, "-name", "*.py", "-print0"), channel="raw",
                       exact=b"".join(row+b"\0" for row in rows if row.endswith(b".py")))
            yield Case(label+"-slash", (*args, "-name", "*src/a.py", "-print0"))
            yield Case(label+"-multi", ("-j2", "--tracked", base+"/", base, "-print0"),
                       channel="raw", exact=raw*2)
            yield Case(label+"-depth", (*args, "-mindepth", "2", "-maxdepth", "2", "-print0"),
                       tuple(row for row in rows if row.count(b"/") == 2))
            yield Case(label+"-type", (*args, "-type", "l"), channel="raw", exact=base.encode()+b"/link\n")
            yield Case(label+"-predicates", (*args, "(", "-name", "*.py", "-o", "-name", "lost", ")",
                                             "-type", "f", "!", "-path", "*/aa.py", "-print0"),
                       (base.encode()+b"/src/a.py", base.encode()+b"/lost"))
        # Three unmerged stages can have the same name. A gitlink is
        # a directory entry, not a request to open the submodule.
        oid = git(repo, "hash-object", "-w", "--stdin", data=b"a").strip()
        records = b"".join(b"100644 "+oid+b" "+stage+b"\tconflict\n" for stage in (b"1", b"2", b"3"))
        git(repo, "update-index", "--index-info", data=records+b"160000 "+oid+b"\tmodule\n")
        names = git(repo, "ls-files", "-z").split(b"\0")[:-1]
        yield Case(base+"-merge", ("--tracked", base, "-print0"), channel="raw",
                   exact=b"".join(base.encode()+b"/"+name+b"\0" for name in names))
        yield Case(base+"-gitlink", ("--tracked", base, "-type", "d", "-print0"),
                   (base.encode()+b"/module",))

    for flag in (("-L",), ("-size", "1c")):
        yield Case("tracked-usage-"+flag[0], ("--tracked", *flag), status=2)
    yield Case("tracked-missing", ("--tracked", "tree"), status=1)

    def u32(n):
        return n.to_bytes(4, "big")

    def entry(name, mode=0o100644, flags=0, version=2, remove=b"\0"):
        head = bytes(24)+u32(mode)+bytes(32)+(flags+len(name)).to_bytes(2, "big")
        if version == 4:
            return head + remove + name + b"\0"
        row = head + name + b"\0"
        return row + bytes(-len(row) % 8)

    def block(*rows, version=2, extension=b""):
        body = b"DIRC"+u32(version)+u32(len(rows))+b"".join(rows)+extension
        return body+sha1(body).digest()

    # Synthesize just the binary format in a separate scratch directory.
    # A malformed later entry must suppress even earlier valid matches.
    meta = root/".git"
    meta.mkdir()
    index = meta/"index"
    index.write_bytes(block())
    yield Case("tracked-empty", ("--tracked", "-print0"))
    index.write_bytes(block(entry(b"a"), extension=b"TEST"+u32(3)+b"xyz"))
    yield Case("tracked-optional", ("--tracked", "-print0"), (b"a",))
    yield Case("tracked-continue", ("--tracked", ".", "tree", ".", "-print0"), (b"./a", b"./a"), status=1)
    # An empty SHA-1 index with this extension could also be an empty
    # SHA-256 index without any extensions. Neither framing is unique.
    ambiguous = block(extension=b"TEST"+u32(4)+b"abcd")
    index.write_bytes(ambiguous)
    yield Case("tracked-ambiguous", ("--tracked", "-print0"), status=1)
    index.write_bytes(block(entry(b"a"*4095)))
    yield Case("tracked-limit", ("--tracked", "-print0"), (b"a"*4095,))
    yield Case("tracked-root-limit", ("--tracked", ".", "-print0"), status=1)
    bad = [b"", bytes(32), block(version=1), block(version=5),
           block(entry(b"a", mode=0o040000)), block(entry(b"a", flags=0x4000)),
           block(entry(b"a")[:-1]+b"X"), block(entry(b"b"), entry(b"a")),
           block(entry(b"a"), entry(b"a")), block(entry(b"a", flags=0x2000), entry(b"a", flags=0x1000)),
           block(entry(b"a", version=4, remove=b"\x01"), version=4),
           block(entry(b"a", version=4, remove=b"\x80"*12), version=4),
           block(entry(b"a"), extension=b"link"+u32(0)), block(entry(b"a"), extension=b"sdir"+u32(0)),
           block(entry(b"a"), extension=b"TREE"+u32(0xffffffff)),
           block(entry(b"a")[:60]+b"\0\x01ab\0"), block(entry(b"a")[:60]+b"\0\x01a")]
    for name in (b"", b"/a", b"b/", b"b//d", b"b/.", b"b/..", b"b/../c", b"b/.Git/index", b"b/.git"):
        bad.append(block(entry(b"a"), entry(name)))
    for i, data in enumerate(bad):
        index.write_bytes(data)
        yield Case(f"tracked-invalid-{i}", ("--tracked", "-print0"), status=1)
    with index.open("wb") as stream:
        stream.truncate(64*1024*1024+1)
    yield Case("tracked-oversize", ("--tracked",), status=1)
    index.unlink()
    index.symlink_to("../tracked-sha1/.git/index")
    yield Case("tracked-symlink", ("--tracked",), status=1)


def invalid():
    bad = [
        ("-j0",), ("-j17",), ("-jx",),
        ("--",), ("-unknown",), ("tree", "-delete"), ("tree", "-exec", "true", ";"),
        ("tree", "-type"), ("tree", "-type", "b"), ("tree", "-size", "1k"),
        ("tree", "-size", "c"), ("tree", "-size", "+"), ("tree", "-size", "++1"),
        ("tree", "-size", "9223372036854775808"), ("tree", "-mindepth", "-1"),
        ("tree", "-maxdepth", ""), ("tree", "-maxdepth", "1c"), ("tree", "-path"),
        ("tree", "-name"), ("tree", "-name", "[abc"), ("tree", "-name", "[z-a]"),
        ("tree", "-name", "x\\"), ("tree", "-name", "[]"), ("tree", "-a", "-print"),
        ("tree", "-o"), ("tree", "-type", "f", "-a"), ("tree", "("),
        ("tree", "(", ")"), ("tree", "-print", ")"), ("tree", "!", ")"),
        ("tree", "-print", "-o", "-a", "-print0"), ("tree", "!"),
        ("tree", "(", "-print", "-o", ")"), ("tree", "-print", "-L"),
        ("tree", "-print", "extra"), ("missing", "-name", "["),
    ]
    for i, args in enumerate(bad):
        yield Case(f"invalid-{i}", args, status=2)
    yield Case("full-output", ("tree/x", "-print0"), status=1, channel="full")
    yield Case("closed-pipe", ("tree/x", "-print0"), status=1, channel="closed")


def large(root, native):
    # Keeping one descriptor per level would exhaust a limit of four.
    deep = root / "deep"
    deep.mkdir()
    for _ in range(260):
        deep = deep / "d"
        deep.mkdir()
    (deep / "leaf").touch()
    expected = (b"deep" + b"/d" * 260 + b"/leaf",)
    yield Case("depth-261", ("deep", "-mindepth", "261", "-print0"), expected)
    if native:
        yield Case("one-handle", ("deep", "-type", "f", "-print0"), expected, channel="four")
        yield Case("discard-resume", ("deep", "tree", "deep", "-name", "*leaf", "-print0"),
                   expected*2, channel="five")
        yield Case("reuse-slots", ("tree",)*80 + ("-name", "x", "-print0"), (b"tree/x",)*80, channel="six")
        yield Case("no-handle", ("tree", "-mindepth", "1", "-print0"), status=1, channel="three")
    (root/"special").mkdir()
    os.mkfifo(root/"special/pipe")
    yield Case("other-type", ("special", "!", "-type", "d", "!", "-type", "l", "!", "-type", "f",
                             "-print0"), (b"special/pipe",))
    wide = tuple(f"wide/f{i:04d}".encode() for i in range(2800))
    (root / "wide").mkdir()
    files(root, {name: b"" for name in wide})
    yield Case("multi-batch", ("wide", "-type", "f", "-print0"), wide)
    # Check the same unsorted partition with a non-dividing width and
    # a partial last slice. Repeated roots must retain all occurrences.
    (root/"jobs").mkdir()
    leaves = []
    for i in range(19):
        folder = root/"jobs"/str(i)
        folder.mkdir()
        (folder/"hit").touch()
        (folder/"skip").touch()
        (folder/"up").symlink_to("..")
        leaves.append(f"jobs/{i}/hit".encode())
    for n in (1, 2, 7, 16):
        yield Case(f"split-{n}", (f"-j{n}", "jobs", "jobs", "-name", "hit", "-print0"), tuple(leaves)*2)
    yield Case("split-links", ("jobs", "-type", "l", "-print0"),
               tuple(f"jobs/{i}/up".encode() for i in range(19)))


def execute(command, root, case):
    options = dict(cwd=root, stdin=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=20,
                   env={"PATH": os.defpath, "LC_ALL": "C"})
    limits = {"three":3, "four":4, "five":5, "six":6}
    if case.channel in limits:
        limit = limits[case.channel]
        options["preexec_fn"] = lambda: resource.setrlimit(resource.RLIMIT_NOFILE, (limit, limit))
    if case.channel == "closed":
        reader, writer = os.pipe()
        os.close(reader)
        stream = os.fdopen(writer, "wb")
    elif case.channel == "full":
        stream = open("/dev/full", "wb")
    else:
        return subprocess.run([*command, *case.args], stdout=subprocess.PIPE, **options)
    with stream:
        return subprocess.run([*command, *case.args], stdout=stream, **options)


def verify(result, case):
    out, err = result.stdout, result.stderr
    if result.returncode != case.status:
        raise AssertionError(f"exit {result.returncode}, expected {case.status}, stderr {err[:128]!r}")
    if case.status and not err.strip():
        raise AssertionError("missing diagnostic")
    if case.diagnostic and not err.endswith(case.diagnostic):
        raise AssertionError(f"diagnostic {err[:128]!r} lacks {case.diagnostic!r}")
    if not case.status and err:
        raise AssertionError(f"unexpected stderr {err[:128]!r}")
    if case.channel in ("full", "closed"):
        return
    if case.channel in ("version", "help"):
        if b"lfind" not in out or (case.channel == "version" and not any(48 <= c <= 57 for c in out)):
            raise AssertionError(f"unexpected {case.channel} text {out[:128]!r}")
        return
    if case.channel == "raw":
        if out != case.exact:
            raise AssertionError(f"output {out[:128]!r}, expected {case.exact!r}")
        return
    if out and not out.endswith(b"\0"):
        raise AssertionError(f"unterminated output {out[:128]!r}")
    got = Counter(out.split(b"\0")[:-1])
    expected = Counter(case.paths)
    if got != expected:
        raise AssertionError(f"missing {list((expected-got).items())[:3]!r}, "
                             f"extra {list((got-expected).items())[:3]!r}")


def cases(root, full, native):
    yield from selection(root)
    yield from aliases(root)
    yield from globs(root, full)
    yield from invalid()
    yield from large(root, native)
    if full:
        yield from tracked(root)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("--emulate", action="store_true", help="use qemu-aarch64-static")
    parser.add_argument("--full", action="store_true", help="also check Git indexes and 125 generated glob patterns")
    args = parser.parse_args()
    target = args.binary.resolve(strict=True)
    command = [target]
    if args.emulate:
        emulator = shutil.which("qemu-aarch64-static")
        if not emulator:
            parser.error("qemu-aarch64-static is unavailable")
        command.insert(0, emulator)
    failures = []
    count = 0
    with tempfile.TemporaryDirectory(prefix="lfind-check-") as temp:
        for case in cases(Path(temp), args.full, not args.emulate):
            count += 1
            try:
                verify(execute(command, temp, case), case)
            except (AssertionError, OSError, subprocess.TimeoutExpired) as exc:
                failures.append([case.name, str(exc)])
    print(json.dumps(dict(scored=False, host=platform.machine(), binary_sha256=sha256(target.read_bytes()).hexdigest(),
                          mode="supplemental_emulation" if args.emulate else "host",
                          checks=count, failed=failures, permission_covered=os.geteuid() != 0,
                          descriptor_limits_covered=not args.emulate)))
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
