"""Build the five Linux x86-64 implementations, optionally adding rendezvous calls."""
import json
from pathlib import Path
import shutil
import subprocess

from . import ROOT, digest
from .candidate import PROJECT
from ..contract import require

RUST = PROJECT/"bench/rust"
CURRENT = "edges"
PREVIOUS = {"edges":"lex", "lex":"radix", "radix":"lanes", "lanes":"probe", "probe":"gather", "gather":"seek", "seek":"fields", "fields":"decimal", "decimal":"maps", "maps":"slices", "slices":"fold", "fold":"pool"}
SOURCES = {"Kern": ROOT/"kernels.kn", "Previous": ROOT/"history/lex/kernels.kn",
           "Rust": RUST/"src/bin/micro.rs", "GCC": ROOT/"kernels.c", "Clang": ROOT/"kernels.c"}
KERN = ["--io", "--no-solver", "--target", "x86_64", "--opt"]
C = ["-std=c17", "-O3", "-Wall", "-Wextra", "-Werror"]
CARGO = ["build", "--release", "--locked", "--offline", "--bin", "micro"]
MODES = ("process", "prepared")
CONFIG = ("Cargo.toml", "Cargo.lock", "clippy.toml")


# Cargo validates explicitly declared example paths even for a single bin.
def rust_files():
    examples = sorted((RUST/"examples").rglob("*.rs"))
    return CONFIG + tuple(str(path.relative_to(RUST)) for path in examples)


def insert(text, marker, replacement):
    require(text.count(marker) == 1, "ambiguous operation boundary")
    return text.replace(marker, replacement)


def gates(src):
    text = src.read_text()
    if src.suffix == ".kn":
        field = "  proc field(at) {"
        text = insert(text, field, "  buf fence[1];\n  var entered;\n"+field)
        begin = "    copybytes(right,0,packet,48+a,b);"
        end = "        byte(1,status);"
        text = insert(text, begin, begin+"""
    entered=1;
    byte(4,82);
    if read(3,fence,0,1)!=1 || fence[0]!=71 { return 5; }""")
        return insert(text, end, """        if entered!=0 {
          byte(4,68);
          if read(3,fence,0,1)!=1 || fence[0]!=71 { return 5; }
        }
"""+end)
    if src.suffix == ".c":
        start = "byte token;"
        step = """if (write(4, "@", 1) != 1 || read(3, &token, 1) != 1 || token != 'G') _exit(125);"""
    else:
        start = """let mut from_parent = std::fs::File::open("/proc/self/fd/3").map_err(|_| RESOURCE)?;
    let mut to_parent = std::fs::OpenOptions::new().write(true).open("/proc/self/fd/4").map_err(|_| RESOURCE)?;
    let mut token = [0_u8];"""
        step = """to_parent.write_all(b"@").map_err(|_| RESOURCE)?;
    from_parent.read_exact(&mut token).map_err(|_| RESOURCE)?;
    if token != *b"G" { return Err(RESOURCE); }"""
    text = insert(text, "// Begin prepared operation", start+"\n    "+step.replace("@", "R"))
    return insert(text, "// Finish prepared operation", step.replace("@", "D"))


def source_text(source, mode):
    return gates(source) if mode=="prepared" else source.read_text()


def sources(revision=CURRENT):
    require(revision in PREVIOUS, "unknown CPU trial")
    if revision == CURRENT:
        return SOURCES
    return SOURCES | {"Kern":ROOT/"history"/revision/"kernels.kn",
                      "Previous":ROOT/"history"/PREVIOUS[revision]/"kernels.kn"}


def inputs(revision=CURRENT, *, fresh=True):
    roster = sources(revision)
    rust = rust_files() if fresh else CONFIG
    files = set(roster.values()) | {RUST/f for f in rust}
    pairs = {p:p for p in sorted(files)}
    # The trial hashed its candidate before the source moved to history.
    pairs[roster["Kern"]] = ROOT/"kernels.kn"
    return {str(original.relative_to(PROJECT)):digest(p.read_bytes()) for p,original in pairs.items()}


def add_revisions(parser):
    group = parser.add_mutually_exclusive_group()
    for name in PREVIOUS:
        if name != CURRENT:
            group.add_argument("--"+name,dest="revision",action="store_const",const=name,
                               help="select the archived "+name+" comparison")
    parser.set_defaults(revision=CURRENT)


def build(work, mode, label, *, revision=CURRENT, compiler=PROJECT/"kern-cross"):
    src = sources(revision)[label]
    folder = work/mode/label
    folder.mkdir(parents=True)
    code = folder/src.name
    output = folder/"program"
    code.write_text(source_text(src, mode))
    if label == "Rust":
        for name in rust_files():
            (folder/name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(RUST/name, folder/name)
        (folder/"src/bin").mkdir(parents=True)
        shutil.copyfile(code,folder/"src/bin/micro.rs")
        subprocess.run(["cargo",*CARGO],cwd=folder,check=True,timeout=120,capture_output=True)
        shutil.copyfile(folder/"target/release/micro",output)
        output.chmod(0o700)
    elif label in ("Clang","GCC"):
        subprocess.run([label.lower(),*C,code,"-o",output],check=True,timeout=60)
    else:
        # These trials compare compiler changes as well as task source.
        # Reconstruct the baseline from its own pinned assembly inputs.
        if revision in ("seek","gather","probe","lanes","radix","lex","edges") and label=="Previous":
            from ..builds.prior_compiler import build as build_previous
            compiler = folder/"kern-cross"
            previous = PREVIOUS[revision]
            checksum = build_previous(compiler,cross=True,**{previous:True})
            pins = json.loads((ROOT/f"history/{previous}-images.json").read_bytes())
            require(checksum==pins["tools"]["kern-cross"]["sha256"],"wrong prior compiler")
        subprocess.run([compiler,"build",code,*KERN,"-o",output],check=True,timeout=30)
        subprocess.run([compiler,"audit",output],capture_output=True,check=True,timeout=30)
    return output


def tool_info(compiler=PROJECT/"kern-cross"):
    tools = {}
    for name in ("gcc","clang","rustc","cargo","kern-cross"):
        path = compiler if name=="kern-cross" else Path(shutil.which(name))
        version = "assembly" if name=="kern-cross" else subprocess.check_output(
            [name,"--version"],text=True,timeout=15).splitlines()[0]
        tools[name] = dict(version=version,sha256=digest(path.read_bytes()))
    return tools


def describe(images,revision=CURRENT):
    out = {}
    for mode, programs in images.items():
        out[mode] = {}
        for name, path in programs.items():
            raw = path.read_bytes()
            require(raw[:6] == b"\x7fELF\2\1" and raw[18:20] == b"\x3e\x00", "wrong ELF target")
            out[mode][name] = dict(bytes=len(raw),sha256=digest(raw),
                                  source=digest(source_text(sources(revision)[name],mode).encode()))
    return out
