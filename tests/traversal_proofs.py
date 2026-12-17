"""Public development checks for LAW-013 and LAW-014. Requires trusted local compilers."""
import argparse
from collections import Counter
from hashlib import sha1
import json
import os
from pathlib import Path
import platform
import re
import shutil
import stat
import struct
import tempfile

from listing_proofs import ROOT, CONTRACT, digest, need, run

SOURCE = ROOT / "utilities/lfind.kn"
SUBJECT = "34838579b2b81ad20531d62cf246a1b8996ab9e6cbd043c9b4fc66d44f9506d5"
LEAN = ROOT / "proofs/Traversal.lean"
INDEX = ROOT / "proofs/GitIndex.lean"
SECTIONS = {
    "LAW-013": ("0de5115a904b25e0b69fd32f160f8265ff364bf4d03259928086ba8f9df917e7",
                ["primary", "evaluate", "test", "suffix", "match_tail", "contains", "anchor", "anchored", "bracket", "step", "glob",
                 "specialize", "starts", "tail", "leaf", "unpack", "read_names", "children", "ancestor",
                 "release", "identity", "discard", "acquire", "checked", "prepare", "defer_entry", "visit", "walk",
                 "deepen", "plan", "give", "assigned", "resume", "branch", "main"]),
    "LAW-014": ("36de700feee944172ce9baea8970bf68521c7ef0e092a53a4526d062b8ceb7fd",
                ["arguments", "primary", "evaluate", "inspect", "unpack", "acquire", "checked", "prepare", "defer_entry", "visit", "children",
                 "walk", "give", "deepen", "assigned", "resume", "branch"]),
}


def contract_sections(file):
    data = None
    if file is None:
        file = ROOT/".research/contracts/language_goal_v0_1/formal_laws.md"
        if file.exists():
            data = file.read_bytes()
    else:
        data = file.read_bytes()
    result = {}
    for key, (section, symbols) in SECTIONS.items():
        result[key] = dict(status="NOT_RUN", symbols=symbols, spec_digest=CONTRACT, section_sha256=section,
                           contract_available=data is not None)
        if data is not None:
            need(digest(data) == CONTRACT, "wrong formal laws")
            pos = data.index(b"### "+key.encode()+b" ")
            stop = data.index(b"### LAW-014" if key == "LAW-013" else b"## HTTP client", pos+1)
            need(digest(data[pos:stop]) == section, "wrong law boundary")
            result[key]["section"] = data[pos:stop].decode()
    return result


# A temporary copy admits diagnostic invocations. All procedures
# including the production main path remain present in their original order.
PROBE = """
    if argc()>1 {
      let operation=arg(1,item);
      if is(item,operation,"@packet") {
        let amount=read(0,chunk,0,len(chunk));
        if unpack(amount,0,0,0,0)!=0 { return 1; }
        write(1,pending,0,top);
        return 0;
      }
      if is(item,operation,"@tags") || is(item,operation,"@edge") || is(item,operation,"@none") {
        let amount=read(0,chunk,0,len(chunk));
        var enabled=1;
        if is(item,operation,"@none") { enabled=0; }
        if is(item,operation,"@edge") { live=len(kinds)-3; }
        let origin=live;
        if unpack(amount,enabled,0,0,0)!=0 { return 1; }
        byte(1,live-origin);
        var stop_at=live;
        if stop_at>len(kinds) { stop_at=len(kinds); }
        write(1,kinds,origin,stop_at-origin);
        return 0;
      }
      if is(item,operation,"@ancestor") {
        let amount=read(0,chunk,0,len(chunk));
        if amount<3 || amount%3!=0 { return 2; }
        info[7]=chunk[0];
        info[8]=chunk[1];
        info[6]=chunk[2];
        var i=1;
        while i<amount/3 {
          majors[i-1]=chunk[i*3];
          minors[i-1]=chunk[i*3+1];
          inodes[i-1]=chunk[i*3+2];
          i=i+1;
        }
        number(1,ancestor(i-1,-1));
        return 0;
      }
    }
"""

# The declarative fixture gives the expected paths independently of walk order.
DIRS = [b"t", b"t/d", b"t/e", b"o", b"c", b"c/s"]
FILES = [b"t/d/f", b"t/d/\xff", b"t/x\n", b"o/z", b"c/ok"]
LINKS = {
    b"t/m": b"d", b"t/out": b"../o", b"t/bad": b"gone", b"base": b"t",
    b"self": b"self", b"one": b"two", b"two": b"one",
    b"c/s/up": b"..", b"c/here": b".", b"c/again": b"s",
}
TREE = [b"t", b"t/d", b"t/e", b"t/d/f", b"t/d/\xff", b"t/x\n", b"t/h", b"t/m", b"t/out", b"t/bad"]
EXPANDED = TREE + [b"t/m/f", b"t/m/\xff", b"t/out/z"]
CYCLE = [b"c", b"c/s", b"c/ok", b"c/again"]
MAX = 2**63-1


def create_fixture(work):
    root = os.fsencode(work)+b"/"
    for d in DIRS:
        os.mkdir(root+d)
    for f in FILES:
        with open(root+f, "xb"):
            pass
    os.link(root+b"t/d/f", root+b"t/h")
    for path, target in LINKS.items():
        os.symlink(target, root+path)
    deep = work/"deep"
    deep.mkdir()
    for _ in range(257):
        deep = deep/"d"
        deep.mkdir()
    (deep/"leaf").touch()
    need(os.path.samefile(root+b"t/d/f", root+b"t/h"), "missing hard-link alias")


def key(info):
    return (os.major(info.st_dev), os.minor(info.st_dev), info.st_ino)


def triple(values):
    return "⟨"+",".join(str(n) for n in values)+"⟩"


def kind(info):
    if stat.S_ISLNK(info.st_mode):
        return ".link"
    tag = ".directory " if stat.S_ISDIR(info.st_mode) else ".file "
    return tag + triple(key(info))


def edge(work, parent, name):
    path = os.fsencode(work) + b"/" + parent + name.rstrip(b"/")
    try:
        direct = kind(os.lstat(path))
    except FileNotFoundError:
        direct = ".failure"
    resolved = direct
    if direct == ".link":
        try:
            resolved = kind(os.stat(path))
        except FileNotFoundError:
            resolved = ".link"
        except OSError as exc:
            need(exc.errno == 40, exc)
            resolved = ".failure"
    return f"⟨{list(name)},{direct},{resolved}⟩"


def graph(work):
    # Capture byte order before executing either compiler's output.
    rows = []
    paths = [*DIRS, *FILES, *LINKS, b"t/h"]
    for d in DIRS:
        path = os.fsencode(work)+b"/"+d
        observed = os.listdir(path)
        expected = [os.path.basename(n) for n in paths if os.path.dirname(n) == d]
        need(Counter(observed) == Counter(expected), (d, observed, expected))
        entries = ",".join(edge(work, d+b"/", name) for name in observed)
        rows.append(f"({triple(key(os.lstat(path)))},[{entries}])")
    return "def fixture : Graph := [" + ",".join(rows) + "]"


def cases():
    # The payloads here are multisets. Exact later checks against Lean use
    # the host's readdir order for this particular run.
    def case(label, roots, names, follow=False, lo=0, hi=MAX, select="anyEntry", errors=(), flags=None):
        return dict(label=label, roots=roots, names=names, follow=follow, lo=lo, hi=hi, select=select,
                    errors=errors, flags=flags)

    yield case("physical", [b"t"], TREE, flags=[])
    yield case("logical", [b"t"], EXPANDED, True)
    yield case("empty", [b"t/e"], [b"t/e"])
    yield case("root-only", [b"t"], [b"t"], hi=0)
    yield case("filtered-parent", [b"t"], [b"t/d/f", b"t/d/\xff", b"t/x\n", b"t/h"], select="files")
    yield case("at-depth-two", [b"t"], [b"t/d/f", b"t/d/\xff"], lo=2)
    yield case("depth-cutoff", [b"t"], [b"t/d", b"t/e"], lo=1, hi=1, select="directories")
    yield case("no-eligible-depth", [b"t"], [], lo=2, hi=1)
    yield case("physical-links", [b"t"], [b"t/m", b"t/out", b"t/bad"], select="links")
    yield case("dangling-link", [b"t"], [b"t/bad"], True, select="links")
    yield case("repeat-and-alias", [b"t/h", b"t/d/f", b"t/h"], [b"t/h", b"t/d/f", b"t/h"], select="files")
    yield case("repeat-directory", [b"t/d"]*2, [b"t/d", b"t/d/f", b"t/d/\xff"]*2)
    yield case("root-link", [b"base"], [b"base"], flags=[])
    yield case("root-link-slashes", [b"base///"], [b"base///"], select="links", flags=["-L", "-P"])
    yield case("root-link-follow", [b"base/"], [b"base/"+n[2:] if n != b"t" else b"base/"
                                                   for n in EXPANDED], True)
    yield case("external-link", [b"t/out"], [b"t/out"])
    yield case("external-follow", [b"t/out"], [b"t/out", b"t/out/z"], True)
    yield case("loops-physical", [b"self", b"one", b"two"], [b"self", b"one", b"two"])
    yield case("loops-logical", [b"self", b"one", b"t/e"], [b"t/e"], True,
               errors=[(b"symlink cycle or link limit", n+b": 40") for n in (b"self", b"one")])
    yield case("ancestor-physical", [b"c"], CYCLE+[b"c/here", b"c/s/up"])
    cycles = [(b"directory cycle", n) for n in (b"c/here", b"c/s/up", b"c/again/up")]
    yield case("ancestor-logical", [b"c"], CYCLE, True, errors=cycles)
    yield case("cycle-filtered", [b"c"], [b"c/ok"], True, select="files", errors=cycles)
    yield case("cycle-at-limit", [b"c"], CYCLE, True, hi=1, errors=cycles[:1])
    yield case("cycle-pruned", [b"c"], [b"c"], True, hi=0)
    yield case("failed-operand", [b"missing", b"t/h"], [b"t/h"], errors=[(b"cannot inspect path", b"missing: 2")])
    yield case("trailing-file", [b"t/h/"], [], errors=[(b"trailing slash requires directory", b"t/h/")])


def compile_images(work, arch, compiler):
    result = {}
    for name in ("lfind", "probe"):
        out = name+"."+arch
        flags = ["build", name+".kn", "--io", "--workers", "--no-solver", "--target", arch, "-o", out]
        p = run(work, [compiler, *flags])
        need(not p.stdout and not p.stderr, p)
        data = (work/out).read_bytes()
        need(data.startswith(b"\x7fELF\x02\x01") and int.from_bytes(data[18:20], "little") ==
             (62 if arch == "x86_64" else 183), out)
        result[name] = dict(artifact=out, subject_artifact_digest=digest(data), flags=flags)
    return result


def dir_packet(names, tags=None):
    raw = bytearray()
    for i, name in enumerate(names):
        width = ((20+len(name)+7)//8)*8
        raw.extend(struct.pack("<QqHB", i+100, i+1, width, 8 if tags is None else tags[i]))
        raw.extend(name+b"\0"+b"\xee"*(width-20-len(name)))
    need(len(raw) <= 4096, "oversize diagnostic packet")
    return bytes(raw)


def packets():
    yield []
    yield [b".", b"..", b"..", b"."]
    yield [b"z", b"aa", b"a", b"z", b"\n", b"\xff"]
    yield [b"...", b".hidden", b".", b"..b", b"..", b".\x01"]


def run_controls(work, arch, prefix, images):
    runs, equations = [], []

    def capture(label, artifact, args, code, stdin=b""):
        executable = "../"+images[artifact]["artifact"]
        p = run(work, [*prefix, executable, *args], stdin=stdin, code=code)
        row = dict(label=label, artifact=artifact, args_hex=[os.fsencode(x).hex() for x in args],
                   stdin_hex=stdin.hex(), status=p.returncode, stdout_hex=p.stdout.hex(), stderr_hex=p.stderr.hex())
        runs.append(row)
        return p, row

    def bind(label, lhs, rhs):
        name = f"check_{arch}_{label.replace('-', '_')}"
        equations.append(f"theorem {name} : {lhs} = {rhs} := by decide\n#print axioms {name}")

    def check_paths(label, args, names, errors=()):
        expected = int(bool(errors))
        p, row = capture(label, "lfind", [*args, "-print0"], expected)
        need(not p.stdout or p.stdout.endswith(b"\0"), "unterminated path")
        observed = p.stdout[:-1].split(b"\0") if p.stdout else []
        need(Counter(observed) == Counter(names), (label, observed, names))
        err = p.stderr.split(b"\n")
        need(err[-1] == b"" and len(err) == len(errors)*2+1, (label, p.stderr))
        pairs = [(b"lfind: "+why, path) for why, path in errors]
        need(Counter(zip(err[:-1:2], err[1::2])) == Counter(pairs), (label, p.stderr, pairs))
        row["expected"] = dict(status=expected, path_multiset_hex=[n.hex() for n in names],
                               error_pairs_hex=[[line.hex(), path.hex()] for line, path in pairs])
        return p

    for case in cases():
        follow, roots, lo, hi = case["follow"], case["roots"], case["lo"], case["hi"]
        flags = case["flags"] if case["flags"] is not None else ["-L" if follow else "-P"]
        args = [*flags, *roots]
        if lo:
            args += ["-mindepth", str(lo)]
        if hi != MAX:
            args += ["-maxdepth", str(hi)]
        if case["select"] != "anyEntry":
            args += ["-type", case["select"][0]]
        p = check_paths(case["label"], args, case["names"], case["errors"])
        nodes = ",".join(edge(work, b"", r) for r in roots)
        lhs = f"response fixture ⟨{str(follow).lower()},{lo},{hi}⟩ {case['select']} [{nodes}]"
        bind(case["label"], lhs, f"({p.returncode},{list(p.stdout)})")

    for label, scope, stars, suffix, expected in [
        ("suffix-name", "-name", 1, b"f", [b"t/d/f"]),
        ("suffix-path", "-path", 2, b"/d/f", [b"t/d/f"]),
        ("suffix-raw", "-name", 2, b"\xff", [b"t/d/\xff"]),
        ("suffix-empty", "-path", 3, b"", TREE),
        ("suffix-bound", "-name", 1, b"d/f", []),
    ]:
        p = check_paths(label, ["-P", "t", scope, b"*"*stars + suffix], expected)
        subject = "s.path" if scope == "-path" else "s.edge.name"
        predicate = f"(fun s _ => matchTail {list(suffix)} {subject})"
        lhs = f"response fixture ⟨false,0,{MAX}⟩ {predicate} [{edge(work,b'',b't')}]"
        bind(label, lhs, f"({p.returncode},{list(p.stdout)})")

    # An unconditional prune at the first eligible depth has the
    # same finite observation as cutting off expansion at that depth.
    for depth in (0, 1):
        label = f"prune-at-{depth}"
        names = [n for n in TREE if n.count(b"/") == depth]
        p = check_paths(label, ["-j1", "t", "-mindepth", str(depth), "-prune"], names)
        lhs = f"response fixture ⟨false,{depth},{depth}⟩ anyEntry [{edge(work,b'',b't')}]"
        bind(label, lhs, f"({p.returncode},{list(p.stdout)})")

    end = b"deep" + b"/d"*257 + b"/leaf"
    check_paths("depth-258", ["deep", "-mindepth", "258"], [end])
    check_paths("depth-pruned", ["deep", "-maxdepth", "257", "-type", "f"], [])

    def probe(label, arg, stdin, output, why=b""):
        p, row = capture(label, "probe", [arg], int(bool(why)), stdin)
        row["expected"] = dict(status=int(bool(why)), stdout_hex=output.hex(), stderr_hex=why.hex())
        need(p.stdout == output and p.stderr == why, (label, p.stdout, p.stderr))
        return p.stdout

    for i, raw in enumerate(packets()):
        clean = [n for n in raw if n not in [b".", b".."]]
        out = probe(f"unpack{i}", "@packet", dir_packet(raw), b"".join(b"\0"+n for n in clean))
        bind(f"unpack{i}", f"pushAll {[list(n) for n in clean]}", list(out))
    probe("slash-rejected", "@packet", dir_packet([b"a/b"]), b"", b"lfind: invalid directory name\n")
    probe("truncated", "@packet", bytes(19), b"", b"lfind: truncated directory record\n")

    names = [b".", b"z", b"..", b"z", b"a", b"c", b"f", b"q"]
    packet = dir_packet(names, [4,8,4,10,0,4,1,255])
    tags = [8,10,0,4,1,255]
    for mode, base, enabled in [("tags",0,True), ("edge",65533,True), ("none",0,False)]:
        expected = bytes([len(tags), *(tags if enabled else [0]*len(tags))[:65536-base]])
        out = probe(mode, "@"+mode, packet, expected)
        bind(mode, f"([6] : Bytes) ++ cachedTags 65536 {base} {str(enabled).lower()} {tags}", list(out))

    k = (8, 3, 19)
    other = [(8, 3, 20), (8, 4, 19), (9, 3, 19)]
    for i, chain in enumerate([[], other, [k, *other], [*other, k], [other[0], k, other[2]], other*3]):
        data = b"".join(map(bytes, [k, *chain]))
        out = probe(f"ancestor{i}", "@ancestor", data, b"1" if k in chain else b"0")
        bind(f"ancestor{i}", f"ancestor {triple(k)} [{','.join(map(triple, chain))}]",
             "true" if out == b"1" else "false")
    # Independently check every occurrence, including filtered roots and
    # identical path displays from repeated root operands.
    shards = work/"shards"
    shards.mkdir()
    try:
        children = []
        for i in range(19):
            directory = shards/str(i)
            directory.mkdir()
            (directory/"file").touch()
            (directory/"up").symlink_to("..")
            children.extend([os.fsencode(f"shards/{i}"+suffix) for suffix in ("", "/file", "/up")])
        for width in (1, 2, 7, 16):
            label = f"partition{width}"
            check_paths(label, [f"-j{width}", "shards", "shards", "-mindepth", "1"], children*2)
            check_paths(label+"-root", [f"-j{width}", "shards", "shards", "-mindepth", "1",
                                        "-maxdepth", "2"], children*2)
            # Check the exact implementation cuts, including the last bound.
            points = [19*i//width for i in range(width+1)]
            bind(label, f"(List.range {width+1}).map (cut 19 {width})", str(points))
    finally:
        shutil.rmtree(shards)
    # Version 4 includes the strip count before each path suffix.
    # Keep this snapshot independent of the live directory graph.
    git = work/".git"
    git.mkdir()
    try:
        for label, entries, expected in [
            ("tracked-prefix", [(0, b"src/a"), (1, b"b"), (5, b"z")], b"src/a\0src/b\0z\0"),
            ("tracked-long", [(0, b"a"*130), (130, b"b")], b"a"*130+b"\0b\0"),
            ("tracked-prune", [(0, b"mod"), (3, b"src/a")], b"mod\0src/a\0"),
            ("tracked-over", [(0, b"a"), (2, b"b")], None),
        ]:
            body = bytearray(struct.pack(">4sII", b"DIRC", 4, len(entries)))
            size = 0
            for strip, suffix in entries:
                size = max(0, size-strip)+len(suffix)
                mode = 0o160000 if suffix == b"mod" else 0o100644
                body.extend(struct.pack(">24xI32xH", mode, size))
                body.extend(bytes([strip]) if strip < 128 else bytes([128, strip-128]))
                body.extend(suffix+b"\0")
            raw = bytes(body)+sha1(body).digest()
            (git/"index").write_bytes(raw)
            action = ["-prune"] if label == "tracked-prune" else []
            p, row = capture(label, "lfind", ["--tracked", *action, "-print0"], int(expected is None))
            row["index_hex"] = raw.hex()
            need(p.stdout == (expected or b"") and bool(p.stderr) == (expected is None), (label, p))
            args = ",".join(f"({strip},{list(suffix)})" for strip, suffix in entries)
            bind(label, f"GitIndex.report [{args}]", f"({p.returncode},{list(p.stdout)})")
    finally:
        shutil.rmtree(git)
    need(len(runs) == 62 and len(equations) == 54, "incomplete public controls")
    return runs, equations


def kernel(work, lean, checker, data, bindings):
    def replay(name, count):
        p = run(work, [lean, "-t0", "-j1", "-DwarningAsError=true", "-o", name+".olean", name+".lean"])
        text = (p.stdout+p.stderr).decode()
        (work/(name+".log")).write_text(text)
        declarations = re.findall(r"^theorem (\w+)", (work/(name+".lean")).read_text(), re.M)
        used = {}
        for theorem in declarations:
            full = (name+"." if name != "Observed" else "") + theorem
            pattern = r"^'"+re.escape(full)+r"' (?:does not depend on any axioms|depends on axioms: \[([^\]]*)\])$"
            m = re.findall(pattern, text, re.M)
            need(len(m) == 1, (full, m))
            used[full] = m[0].split(", ") if m[0] else []
            need(set(used[full]) <= {"propext", "Quot.sound"}, (full, used[full]))
        need(len(used) == count, (name, count, len(used)))
        p = run(work, [checker, "-v", name])
        log = p.stdout+p.stderr
        need(("replaying "+name).encode() in log, log)
        (work/(name+".replay")).write_bytes(log)
        return used

    checked = replay("Traversal", 90)
    checked.update(replay("GitIndex", 10))
    intro = ["import GitIndex", "import Traversal", "open Traversal", "set_option maxRecDepth 4096",
             "set_option maxHeartbeats 3000000"]
    checks = ["#check "+name for name in checked]
    (work/"Observed.lean").write_text("\n".join([*intro, data, *checks, *bindings])+"\n")
    observed = replay("Observed", len(bindings))
    # A cycle hidden as success, global deduplication, expansion of a root
    # link, and a device mismatch must all be refuted by the checked model.
    intro.append("open Traversal.Examples")
    bad = [
        "example : GitIndex.report [(0,[97]),(2,[98])] = (1,[97,0]) := by decide",
        "example : GitIndex.report [(0,[97,98]),(1,[99])] = (0,[97,98,0,99,0]) := by decide",
        "example : status graph logical [a] = 0 := by decide",
        "example : output graph logical files [a] = [[97,47,99,47,102]] := by decide",
        "example : output graph physical files [alias] = [[99,47,102]] := by decide",
        "example : ancestor d [sub] = true := by decide",
        "example : cachedTags 3 2 true [8,10] = [8,10] := by decide",
        "example : cachedTags 3 0 false [10] = [10] := by decide",
        "example : matchTail [47,102] [102] = true := by decide",
        "example : anchored [fun b => b == 97] [97,98] = true := by decide",
        "example : anchored [fun _ => true, fun _ => true] [97] = true := by decide",
        "example : componentHit [46] [97,47,46,120,47,98] = false := by decide",
        "example : componentHit [97,98] [47,97,47,98] = true := by decide",
    ]
    (work/"Rejected.lean").write_text("\n".join(intro+bad)+"\n")
    p = run(work, [lean, "-j1", "-t0", "Rejected.lean"], code=1)
    log = p.stdout+p.stderr
    (work/"Rejected.log").write_bytes(log)
    errors = re.findall(rb"Rejected.lean:(\d+):\d+: error", log)
    need(list(map(int, errors)) == list(range(len(intro)+1, len(intro)+len(bad)+1)), log)
    need(log.count(b"proved that the proposition") == len(bad), log)
    return dict(checked=checked, observed=observed, rejected=len(bad))


def execute(work, contract):
    need(platform.system() == "Linux" and platform.machine() == "x86_64", "requires Linux x86-64")
    law_info = contract_sections(contract)
    source = SOURCE.read_bytes()
    need(digest(source) == SUBJECT, "lfind changed, review the bindings")
    mark = b"  proc main() {"
    need(source.count(mark) == 1, "unexpected main procedure")
    (work/"lfind.kn").write_bytes(source)
    (work/"probe.kn").write_bytes(source.replace(mark, mark+PROBE.encode()))
    proof = work/"proof"
    proof.mkdir()
    shutil.copyfile(LEAN, proof/LEAN.name)
    shutil.copyfile(INDEX, proof/INDEX.name)
    lean = Path(shutil.which("lean")).resolve()
    checker = lean.with_name("leanchecker")
    emulator = Path(shutil.which("qemu-aarch64-static")).resolve()
    tools = [lean, checker, emulator, ROOT/"kern", ROOT/"kern-cross"]
    hashes = {str(p):digest(p.read_bytes()) for p in tools}
    observations, bindings = {}, []
    # Keep cyclic links and raw names confined to the disposable tree.
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        tree = Path(tmp)
        create_fixture(tree)
        data = graph(tree)
        for arch, compiler, prefix in [("x86_64", ROOT/"kern", []), ("aarch64", ROOT/"kern-cross", [str(emulator)])]:
            images = compile_images(work, arch, compiler)
            runs, equations = run_controls(tree, arch, prefix, images)
            observations[arch] = dict(emulated=bool(prefix), runner=prefix, images=images, runs=runs)
            bindings.extend(equations)
        need(graph(tree) == data, "the observed directory table changed")
    proofs = kernel(proof, lean, checker, data, bindings)
    need(hashes == {str(p):digest(p.read_bytes()) for p in tools}, "tool changed")
    dependencies = [SOURCE, LEAN, INDEX, ROOT/"tests/frontier.py", Path(__file__).resolve(), ROOT/"tests/listing_proofs.py",
                    LEAN.with_suffix(".md"), ROOT/"Makefile", ROOT/"src/crc.inc", ROOT/"native/aarch64/ops.inc",
                    ROOT/"native/aarch64/templates.s", *sorted((ROOT/"src").glob("*.s")),
                    *sorted((ROOT/"native/task").glob("*.s"))]
    files = {str(f.relative_to(work)):digest(f.read_bytes()) for folder in (work, proof)
             for f in sorted(folder.iterdir()) if not f.is_symlink() and f.is_file()}
    need(files["lfind.kn"] == digest(SOURCE.read_bytes()) and files["proof/"+LEAN.name] == digest(LEAN.read_bytes())
         and files["proof/"+INDEX.name] == digest(INDEX.read_bytes()),
         "source or proof changed")
    result = dict(purpose="public development only", scoring=False, status="NOT_RUN", digest_algorithm="SHA-256",
                  law_bindings=law_info, subject_implementation_digest=SUBJECT, host=platform.platform(),
                  source_files={str(p.relative_to(ROOT)):digest(p.read_bytes()) for p in dependencies},
                  tools=hashes, lean=run(work, [lean, "--version"]).stdout.decode(), files=files,
                  premises="proofs/Traversal.md", replay="python3 -B tests/traversal_proofs.py",
                  theorem_inventory=proofs, observations=observations)
    (work/"evidence.json").write_text(json.dumps(result, indent=2, sort_keys=True)+"\n")
    print(f"{len(proofs['checked'])} checked model theorems, {len(proofs['observed'])} concrete equalities, "
          f"{proofs['rejected']} rejected mutations")
    for arch, report in observations.items():
        print(arch, "emulated" if report["emulated"] else "host", len(report["runs"]), "executions",
              report["images"]["lfind"]["subject_artifact_digest"])
    print("LAW-013 and LAW-014 remain NOT_RUN. No acceptance scoring.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--contract", type=Path, help="require an exact v0.1 formal_laws.md")
    parser.add_argument("--out", type=Path, help="retain the checks in a new directory")
    args = parser.parse_args()
    if args.out:
        args.out.mkdir(mode=0o700)
        execute(args.out.resolve(), args.contract)
    else:
        with tempfile.TemporaryDirectory() as temp:
            execute(Path(temp), args.contract)


if __name__ == "__main__":
    import frontier
    frontier.run()
    main()
