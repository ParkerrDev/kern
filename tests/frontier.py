"""Subtree scheduling controls, including partial groups and queue rollback."""
from collections import Counter
import os
from pathlib import Path
import resource
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT/"utilities/lfind.kn"
PLAN = "let limit_jobs=plan();"
SPAWN = "result=pipepool(limit_jobs,branch);"
LOG = "number(2,deferred); byte(2,32); number(2,limit_jobs); byte(2,10);"


def require(ok, detail):
    if not ok:
        raise AssertionError(detail)


def fixtures(work):
    for name, widths in (("deep", [25]), ("full", [70]*12), ("wide", [1]*37),
                         ("cycle", [1]), ("flat", [0]*4)):
        for i, count in enumerate(widths):
            parent = work/name/str(i)
            parent.mkdir(parents=True)
            (parent/"plain").touch()
            (parent/"alias").symlink_to(".")
            for j in range(count):
                child = parent/str(j)
                child.mkdir()
                (child/"leaf").touch()
            if not count:
                for j in range(225):
                    (parent/str(j)).touch()
    # One large, irregular branch supplies most of the work. Each
    # directory contributes two children, so offers can reach depth six.
    for i in range(24):
        base = work/"trade"/"root"/str(i)
        base.mkdir(parents=True)
        if i in (0,7,19):
            for j in range(25):
                end = base/str(j)
                for depth in range(3,8):
                    end.mkdir()
                    (end/("leaf"+str(depth))).touch()
                    (end/os.fsdecode(b"\xff\n")).symlink_to("..")
                    (end/"side").mkdir()
                    end = end/"next"
    os.link(work/"trade/root/0/0/leaf3",work/"trade/root/7/0/twin")
    os.link(work/"deep/0/0/leaf", work/"deep/0/1/twin")
    (work/"deep/0/3/up").symlink_to("../../..")
    (work/"deep/0/7/next").mkdir()
    (work/"deep/0/7/next"/os.fsdecode(b"\xff\n")).touch()
    (work/"deep/0/21/child").mkdir()
    (work/"deep/0/21/child/end").touch()
    (work/"deep/0/9/leaf").write_bytes(b"nine")
    for i in range(12):
        folder = work/"records"/(str(i) if i % 2 else ".hidden"+str(i))
        folder.mkdir(parents=True)
        (folder/"sub").mkdir()
        for name in (b"plain", b"prefix-a", b".hidden", b"\xff\n", b"sub/.short", b"sub/xyz"):
            (folder/os.fsdecode(name)).write_bytes(name[:i%5])
        (folder/"sub/link").symlink_to("../prefix-a")


def variants(work):
    text = SOURCE.read_text()
    require(text.count(PLAN)==text.count(SPAWN)==1, "scheduler binding changed")
    observed = text.replace(PLAN, PLAN+"\n          "+LOG)
    yield "ordinary", text
    # Fail if the walker even tries to open a pruned child. Separately
    # simulate a successful open of a different directory after the test.
    lookup = "  proc acquire(n,depth) {"
    opened = "opened=checked(acquire(end,depth),end);"
    require(text.count(lookup)==text.count(opened)==1, "prune binding changed")
    yield "nochild", text.replace(lookup, lookup+' if depth>0 { fail("unexpected open"); }')
    yield "replaced", text.replace(opened, opened+" info[7]=-1;")
    # Exercise the ordinary lookup, a prefetched packet without a usable
    # dot hint, equal inodes on different devices and cache eviction.
    yield "legacy", text.replace("share=1;", "share=1; legacy=1;")
    yield "untrusted", text.replace("if amount>=21", "if amount>len(chunk)")
    yield "collision", text.replace("info[7]=-1;", "info[7]=-1; inodes[0]=info[6]; majors[0]=4294967296;")
    yield "evict", text.replace("ahead=0;", "ahead=0; if depth==5 && retain>0 { return -1; }")
    yield "generic", text.replace("direct=specialize();", "direct=specialize(); direct=0;")
    publish = "return offer(packet,start+n);"
    delivered = "resume(amount);"
    require(text.count(publish)==text.count(delivered)==1,"packet binding")
    traced = text.replace(publish, "let ok=offer(packet,start+n); "
                         "if ok!=0 {byte(2,depth+64);} return ok;").replace(
                             delivered, "byte(2,packet[0]+96); "+delivered)
    yield "exchange",traced
    yield "high",traced.replace("share=1;", "share=1; inodes[0]=-1;")
    yield "observed", observed
    yield "short", observed.replace(SPAWN, "result=pipepool(2,branch);")
    yield "unavailable", observed.replace(SPAWN, "if argc()==0 { "+SPAWN+" }")
    # Repeated short reads force a rollback after several packets.
    packets = observed.replace("buf chunk[65536]", "buf chunk[192]").replace(
        "if info[4]<=4096", "if info[4]>=0")
    yield "packets", packets
    # With eleven siblings pending, a 64-slot queue fills before this
    # 70-directory listing reaches the separate 4096-byte probe limit.
    yield "capacity", packets.replace("words components[512]", "words components[64]").replace(
        "if status==2 {", "if status==2 { if live>prior { byte(2,43); }")
    # Simulate missing record types after the root was enumerated.
    yield "unknown", observed.replace("if searchable!=0 {", "if searchable!=0 && staging==0 {")
    # A real directory hard-link needs special facilities. Set the saved
    # parent identity to that of its child instead, after the snapshot.
    st = (work/"cycle/0/0").stat()
    alias = (f"saved_inodes[0]={st.st_ino}; saved_majors[0]={os.major(st.st_dev)};"
             f" saved_minors[0]={os.minor(st.st_dev)};")
    yield "ancestor", text.replace(PLAN, PLAN+"\n          "+alias)


def binaries(work, arch, flags):
    images = {}
    for key, body in variants(work):
        src, images[key] = work/(key+".kn"), work/key
        src.write_text(body)
        subprocess.run([ROOT/"kern-cross","build",src,"--target",arch,"--io","--workers",
                        "--no-solver",*flags,"-o",images[key]],check=True,timeout=15)
    return images


def files(work, name):
    root = work/name
    return [os.fsencode(f.relative_to(work)) for f in (root,*root.rglob("*"))]


def glob_cases(folder):
    # The historical build replay pins the original lfind test file.
    from lfind import Case, files as add_files, tree
    dirs, links, regular = tree(folder)
    all_paths = dirs + links + regular
    yield Case("prune-default", ("tree/", "-prune"), channel="raw", exact=b"tree/\n")
    yield Case("prune-not", ("tree", "!", "-prune", "-print0"))
    yield Case("prune-or", ("tree", "-name", "a", "-prune", "-o", "-print0"),
               tuple(p for p in all_paths if p != b"tree/a" and not p.startswith(b"tree/a/")))
    yield Case("prune-skipped", ("tree", "(", "-type", "d", "-o", "-prune", ")", "-print0"), all_paths)
    yield Case("prune-negated", ("tree", "!", "(", "-name", "a", "-prune", ")", "-print0"),
               tuple(p for p in all_paths if p != b"tree/a" and not p.startswith(b"tree/a/")))
    yield Case("prune-later-false", ("tree", "-name", "a", "-prune", "-type", "f", "-o", "-print0"),
               tuple(p for p in all_paths if not p.startswith(b"tree/a/")))
    yield Case("prune-alias", ("-L", "tree/alias", "tree/a", "-name", "alias", "-prune",
                               "-o", "-name", "f", "-print0"), (b"tree/a/f", b"tree/a/d/f"))
    yield Case("prune-size", ("tree", "-type", "d", "-size", "-9223372036854775807c", "-prune", "-print0"), (b"tree",))
    yield Case("prune-repeat", ("tree/x", "-print0", "-prune", "-print0"), (b"tree/x",)*2)
    yield Case("prune-depth", ("tree", "-mindepth", "2", "-prune", "-print0"),
               tuple(p for p in all_paths if p.count(b"/")==2))
    yield Case("prune-raw", ("tree", "-name", b"*\xff", "-prune", "-print0"), (b"tree/a/odd\xff",))
    yield Case("contains-start", ("tree", "-name", "**-fi***", "-print0"), (b"tree/a/-file",))
    yield Case("contains-end", ("tree", "-name", "*opy*", "-print0"), (b"tree/copy",))
    yield Case("contains-name", ("tree", "-name", "*a/f*", "-print0"))
    yield Case("contains-path", ("tree", "-path", "*/.*", "-print0"), (b"tree/.dot",))
    yield Case("contains-cross", ("tree", "-path", "**a/d/**", "-print0"), (b"tree/a/d/f",))
    yield Case("contains-raw", ("tree", "-name", b"*d\xff*", "-print0"), (b"tree/a/odd\xff",))
    yield Case("contains-newline", ("tree", "-name", b"*o\nl*", "-print0"), (b"tree/b/two\nlines",))
    yield Case("contains-escaped", ("tree", "-name", r"*\**", "-print0"))
    yield Case("contains-fallback", ("tree", "-name", "*[o]p?*", "-print0"), (b"tree/copy",))
    yield Case("many-stars", ("tree", "-name", "*****", "-print0"), all_paths)
    (folder/"names").mkdir()
    add_files(folder, {b"names/"+name:b"" for name in (
        b"7.rs", b"x0.rs", b"x9.rs", b"xA.rs", b"n.rs.more", b".rs", b"x*.rs",
        b"x].rs", b"y?.rs", b"two09.rs", b"\xff0.rs", b"6a.rs", b"xy", b"a\nb")})
    digits = (b"names/7.rs", b"names/x0.rs", b"names/x9.rs", b"names/two09.rs", b"names/\xff0.rs")
    for label, flag, pattern, expected in (
        ("digit", "-name", "*[0-9].rs", digits),
        ("class-query", "-name", "***[0-9]?.rs", (b"names/two09.rs", b"names/6a.rs")),
        ("leading-close", "-name", "*[]].rs", (b"names/x].rs",)),
        ("quote-star", "-name", r"**\*.rs", (b"names/x*.rs",)),
        ("quote-question", "-name", r"*\?.rs", (b"names/y?.rs",)),
        ("inner-star", "-name", "*[0-9]*a.rs", (b"names/6a.rs",)),
        ("negated", "-name", "*[!0-9]0.rs", (b"names/x0.rs", b"names/\xff0.rs")),
        ("bare-star-in-class", "-name", "*[*].rs", (b"names/x*.rs",)),
        ("whole-path", "-path", "*/[0-9].rs", (b"names/7.rs",)),
        ("basename", "-name", "*/[0-9].rs", ()),
        ("too-long", "-name", "*?????????????", ()),
        ("control", "-name", "*a?b", (b"names/a\nb",)),
    ):
        yield Case("fixed-"+label, ("names", flag, pattern, "-print0"), expected)
    yield Case("fixed-joins", ("names", "(", "-name", "*[0-9].rs", "-o", "-name", "*?.rs", ")",
                              "!", "-name", "*[!0-9].rs", "-print0"), digits)


def exercise(work, arch, images):
    runner = [] if arch=="x86_64" else ["qemu-aarch64-static"]
    expected = {name: files(work,name) for name in ("deep","flat","full","wide","cycle")}
    count = 0

    def limited():
        resource.setrlimit(resource.RLIMIT_NOFILE,(5,5))

    def walk(mode, args, want, diagnostic=b"", code=0, limit=False):
        nonlocal count
        actual = subprocess.run([*runner,images[mode],*args,"-print0"],cwd=work,timeout=30,
                                capture_output=True,preexec_fn=limited if limit else None)
        require((actual.returncode,actual.stderr)==(code,diagnostic), (mode,args,actual.stderr))
        require(actual.stdout.endswith(b"\0"), (mode,args,"missing final delimiter"))
        got = Counter(actual.stdout[:-1].split(b"\0"))
        require(got == Counter(want),(mode,args,len(got),len(want)))
        count += 1

    from lfind import execute, verify
    with tempfile.TemporaryDirectory(dir=work) as folder:
        for case in glob_cases(Path(folder)):
            verify(execute([*runner,images["ordinary"]],Path(folder),case),case)
            count += 1

    walk("nochild", ["deep", "-mindepth", "1", "-prune"], [b"deep/0"])
    walk("replaced", ["deep", "-name", "never", "-prune", "-o"], [b"deep"],
         b"lfind: directory changed during lookup\ndeep\n", 1)
    walk("ordinary", ["-L","cycle","-name","0","-prune","-o"], [b"cycle"])
    kept = [p for p in expected["wide"] if not p.startswith(b"wide/1")]
    for mode in ("observed", "unavailable", "short"):
        walk(mode, ["-j4", "wide", "wide", "-path", "wide/1*", "-prune", "-o"],
             kept*2, b"0 4\n"*2)

    records = files(work,"records")
    # Test both the specialized worker and the original interpreter with
    # fresh size metadata, repeated roots, raw bytes and action placement.
    def info(p):
        return (work/os.fsdecode(p)).lstat()
    def regular(p):
        return not (work/os.fsdecode(p)).is_symlink() and (work/os.fsdecode(p)).is_file()
    for flags, wanted in (
        (["-name","**in"], [p for p in records if p.endswith(b"in")]),
        (["-name","**[ia]n","!","-path","*/.*"], [p for p in records if p.endswith(b"in") and b"/." not in p]),
        (["-name","*[!a-d]?z","-path","*/sub*"], [p for p in records if p.endswith(b"/xyz")]),
        (["-name","*?a?n","-size","-3c"], [p for p in records if p.endswith(b"/plain") and info(p).st_size<3]),
        (["-name",b"*?\\\n"], [p for p in records if p.endswith(b"\xff\n")]),
        (["-name","*ub"], [p for p in records if p.endswith(b"/sub")]),
        (["-name","***","-type","l"], [p for p in records if p.endswith(b"/link")]),
        (["-name","*","-name","*ink"], [p for p in records if p.endswith(b"/link")]),
        (["-name","*i[nk]k","-o","-name","*xyz"], [p for p in records if p.endswith(b"/xyz")]),
        (["(","-name","*i[nk]k","-o","-name","*xyz",")"],
         [p for p in records if p.endswith((b"/link",b"/xyz"))]),
        (["-path","*/pre*"], [p for p in records if b"/pre" in p]),
        (["-path",b"*/\xff*"], [p for p in records if b"/\xff" in p]),
        (["-path","*/.*"], [p for p in records if b"/." in p]),
        (["!","-path","*/.*"], [p for p in records if b"/." not in p]),
        (["-path","*/sub/.*"], [p for p in records if b"/sub/." in p]),
        (["-mindepth","2","-maxdepth","2"], [p for p in records if p.count(b"/")==2]),
        (["-type","l","-size","+0"], [p for p in records if p.endswith(b"/link")]),
        (["-size","-3c","-type","f"], [p for p in records if regular(p) and info(p).st_size<3]),
        (["-size","+0c","-type","d"], [p for p in records if (work/os.fsdecode(p)).is_dir()
                                            and not (work/os.fsdecode(p)).is_symlink() and info(p).st_size>0]),
        (["(","-size","0c","-o","-type","l",")"], [p for p in records if info(p).st_size==0
                                                 or (work/os.fsdecode(p)).is_symlink()]),
        (["-type","f","-size","-3c"], [p for p in records if regular(p) and info(p).st_size<3]),
        (["-type","f","-size","0c","!","-path","*/.*"],
         [p for p in records if regular(p) and info(p).st_size==0 and b"/." not in p]),
        (["!","(","-type","f","-path","*/pre*",")"],
         [p for p in records if not (regular(p) and b"/pre" in p)]),
        (["-type","f","-print0","-size","0"], [p for p in records if regular(p)] +
         [p for p in records if regular(p) and info(p).st_size==0]),
    ):
        for mode in ("ordinary","generic"):
            walk(mode,["-j2","records","records",*flags],wanted*2)
    args = [*runner,images["exchange"],"-j2","records","-print0"]
    trial = subprocess.run(args,cwd=work,timeout=30,capture_output=True)
    require(trial.returncode==0 and Counter(trial.stdout.split(b"\0"))==Counter(records+[b""]), "wide paths")
    sent = trial.stderr.count(b"A")
    require(sent>0 and sent==trial.stderr.count(b"a") and len(trial.stderr)==2*sent, "wide transfers")
    count += 1
    trade = files(work,"trade")
    for mode,flags,want in (
        ("exchange",[],trade),
        ("exchange",["-name","leaf*"],[p for p in trade if p.split(b"/")[-1].startswith(b"leaf")]),
        ("exchange",["-mindepth","5"],[p for p in trade if p.count(b"/")>=5]),
    ):
        args = [*runner,images[mode],"trade",*flags,"-print0"]
        trial = subprocess.run(args,cwd=work,timeout=30,capture_output=True)
        require(trial.returncode==0 and trial.stdout.endswith(b"\0"), (mode,flags,trial.stderr))
        require(Counter(trial.stdout[:-1].split(b"\0"))==Counter(want),(mode,flags,"path mismatch"))
        sent = Counter(x-64 for x in trial.stderr if x<96)
        received = Counter(x-96 for x in trial.stderr if x>=96)
        require(sent and sent==received and set(sent)<=set(range(3,7)), (mode,sent,received))
        count += 1
    for mode in ("legacy", "untrusted", "collision", "evict"):
        walk(mode,["-j2","trade"],trade)
    walk("high",["trade"],trade)
    walk("ordinary",["trade","trade"],trade*2)
    walk("ordinary",["trade","-maxdepth","4"],[p for p in trade if p.count(b"/")<=4])
    for mode in ("short","unavailable"):
        log = b"24 3\n"
        walk(mode,["trade"],trade,log)
    deep = expected["deep"]
    for mode in ("ordinary","observed","short","unavailable"):
        log = b"" if mode=="ordinary" else b"25 4\n"
        walk(mode,["deep","deep"],deep*2,log*2)
        walk(mode,["deep","-name","leaf"],[f for f in deep if f.endswith(b"/leaf")],log)
        walk(mode,["deep","-mindepth","3"],[f for f in deep if f.count(b"/")>=3],log)
    for mode in ("ordinary","unavailable","packets"):
        log = b"" if mode=="ordinary" else b"4 4\n"
        walk(mode,["flat"],expected["flat"],log)
    for name in ("full","wide"):
        walk("ordinary",[name],expected[name])
    walk("capacity",["full"],expected["full"],b"+12 8\n")
    walk("unknown",["deep"],deep,b"27 4\n")
    walk("observed",["-j2","deep"],deep,b"25 2\n")
    walk("ordinary",["deep","wide","flat","full","deep"],
         deep+expected["wide"]+expected["flat"]+expected["full"]+deep)
    walk("observed",["-j1","deep"],deep,b"0 1\n")
    walk("observed",["deep","-maxdepth","2"],[f for f in deep if f.count(b"/")<=2],b"0 1\n")
    walk("observed",["deep","(","-size","+0","-o","-size","0",")"],deep,b"27 4\n")
    empty = [p for p in deep if (work/os.fsdecode(p)).is_file()
             and not (work/os.fsdecode(p)).is_symlink() and (work/os.fsdecode(p)).stat().st_size==0]
    for mode in ("observed","short","unavailable","unknown"):
        walk(mode,["deep","-type","f","-size","0c"],empty,b"27 4\n")
        walk(mode,["deep","-type","f","-size","4c"],[b"deep/0/9/leaf"],b"27 4\n")
    walk("observed",["-j1","deep","-type","f","-size","0c"],empty,b"0 1\n")
    walk("ancestor",["cycle"],[f for f in expected["cycle"] if not f.startswith(b"cycle/0/0")],
         b"lfind: directory cycle\ncycle/0/0\n",1)
    walk("ancestor",["cycle","deep"],[f for f in expected["cycle"] if not f.startswith(b"cycle/0/0")]+deep,
         b"lfind: directory cycle\ncycle/0/0\n",1)
    if not runner:
        walk("ordinary",["deep"],deep,limit=True)
    return count


def run():
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as tmp:
        work = Path(tmp)
        fixtures(work)
        for arch in ("x86_64","aarch64"):
            for flags in ([],["--opt"]):
                n = exercise(work,arch,binaries(work,arch,flags))
                print(arch, flags, n, "subtree scheduling checks passed")


if __name__ == "__main__":
    run()
