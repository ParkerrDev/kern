"""Replay the public LAW-011 and LAW-012 reference and bind observed lls output."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import re
import shutil
import struct
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "utilities/lls.kn"
LEAN = ROOT / "proofs/Listing.lean"
CONTRACT = "34cc848bfa33cce2ec761c99fb9c6e7d93e0f80265d848fea8ad6fe86968e8c3"
SUBJECT = "c23037a18cd0eb2e8ecdb9c657ccf91d93563f0f644b91b1798802ffe1d8d745"
SECTIONS = {
    "LAW-011": "624dac97bbc39ad97e29d1914fc99f119a6a0995a9cf6b383f42bc8c8e62757c",
    "LAW-012": "92f429fc71c59e0b6c685c68867f1626df274798152a4ff54d4110c607980572",
}
SYMBOLS = {
    "LAW-011": ["arguments", "remember", "decode", "collect", "join", "hex", "text",
                "render", "frame", "descend", "problem", "main"],
    "LAW-012": ["before", "merge", "sort", "frame"],
}
MODES = {"normal": [], "almost": ["-A"], "all": ["-a"]}
SPECIAL = [b".", b".."]
CHILD = [b"f", b".y"]
FILES = [b"\xff", b"\x80", b"\x7f", b"AB", b"A", b"Aa", b"a", b"\n", b"\t ", b"\\x0a",
         b"two words", b"-n", b"...", b".\xff"]
NAMES = FILES + [b"alias", b"sub", b"link"]
PACKETS = [
    [], SPECIAL * 2,
    [b"ab", b"a", b"a", b"a\xff", b"ab", b"b", b"\xff", b"\x01", b"a"],
    [b"...", b".a", b"..b", b".", b"z", b"..", b"\xff", b"-z", b".", b".\xff", b".."],
    [b"\x80", b"\x7f", b"\xfe", b"\xff", b"\x7f\x01", b"ab", b"abc", b"ab\x7f", b"a"],
]


def digest(data):
    return sha256(data).hexdigest()


def need(condition, message):
    if not condition:
        raise AssertionError(message)


def run(work, args, stdin=b"", code=0, locale="C"):
    env = dict(os.environ, LEAN_PATH=str(work), LC_ALL=locale)
    p = subprocess.run(args, input=stdin, capture_output=True, cwd=work, env=env, timeout=90)
    need(p.returncode == code, (args, p.returncode, p.stdout[-4000:], p.stderr[-4000:]))
    return p


def laws(contract):
    if contract is None:
        contract = ROOT/".research/contracts/language_goal_v0_1/formal_laws.md"
        if not contract.exists():
            return {key: dict(status="NOT_RUN", symbols=names, spec_digest=CONTRACT,
                              section_sha256=SECTIONS[key], contract_available=False)
                    for key, names in SYMBOLS.items()}
    raw = contract.read_bytes()
    need(digest(raw) == CONTRACT, "expected the original v0.1 formal_laws.md")
    results = {}
    for key, names in SYMBOLS.items():
        first = raw.index(b"### " + key.encode() + b" ")
        last = raw.index(b"### LAW-", first+1)
        need(digest(raw[first:last]) == SECTIONS[key], "wrong law boundaries")
        results[key] = dict(status="NOT_RUN", symbols=names, spec_digest=CONTRACT, contract_available=True,
                            section_sha256=digest(raw[first:last]), section=raw[first:last].decode())
    return results


def driver(source):
    # Keep the declarations and every utility procedure preceding main verbatim.
    # Reuse the synthetic entries initialization from collect exactly.
    pre, marker, _ = source.partition("  proc main() {")
    need(marker and pre.count("  proc collect(fd) {") == 1, "unexpected utility layout")
    setup = pre.split("  proc collect(fd) {", 1)[1].split("    var left=1;", 1)[0]
    return pre + marker + """
    if arguments()!=0 { return 2; }
    if detail!=0 { return descend(0,order[0]); }
    let begin=count;
""" + setup + """
    let n=read(0,packet,0,len(packet));
    if decode(n)!=0 { return 1; }
    if recursive!=0 {
      frame(1,begin,0);
      if marks[1]!=used || stops[1]!=count || cursors[1]!=begin { return 2; }
      return status;
    }
    sort(begin,count);
    var i=begin;
    while i<count {
      number(1,order[i]);
      byte(1,10);
      i=i+1;
    }
    return 0;
  }
}
"""


def file_tree(work):
    folder = work / "tree"
    folder.mkdir()
    root = os.fsencode(folder) + b"/"
    for name in FILES:
        with open(root+name, "xb"):
            pass
    os.link(root+b"A", root+b"alias")
    os.mkdir(root+b"sub")
    for name in CHILD:
        with open(root+b"sub/"+name, "xb"):
            pass
    os.symlink(b"sub", root+b"link")
    need(sorted(os.listdir(root)) == sorted(NAMES), "fixture changed")
    need(os.lstat(root+b"A").st_ino == os.lstat(root+b"alias").st_ino, "missing hard link")


def inode(name):
    # A finite renaming of observations preserves the deliberate aliases.
    return 1 if name in (b"A", b"alias") else 2 + int.from_bytes(b"\x01"+name, "big")


def rows(names):
    return "["+",".join(f"⟨{i},{inode(n)},{list(n)},{'true' if n in [b'sub', *SPECIAL] else 'false'}⟩"
                        for i, n in enumerate(names)) + "]"


def kept(names, mode):
    return [n for n in names if n not in SPECIAL and (mode != "normal" or not n.startswith(b"."))]


def expected(names, mode, zero, base=b""):
    selected = kept(names, mode) + (SPECIAL if mode == "all" else [])
    if zero:
        return b"".join(base + n + b"\0" for n in sorted(selected))
    def escape(n):
        return b"".join(bytes([b]) if 32 <= b <= 126 and b != 92 else f"\\x{b:02x}".encode() for b in n)
    return b"".join(escape(n)+b"\n" for n in sorted(selected))


def packet(names):
    raw = bytearray()
    for i, name in enumerate(names):
        width = (20 + len(name) + 7) & ~7
        raw += struct.pack("<QqHB", inode(name) % (2**64), i+1, width, 4 if name in SPECIAL else 8)
        raw += name + b"\0" + b"\xaa" * (width-20-len(name))
    need(len(raw) <= 4096, "single packet exceeds harness limit")
    return bytes(raw)


def packed_offsets(names, mode):
    items = [(b".", 0), (b"..", 2)] if mode == "all" else []
    offset = 5
    for n in kept(names, mode):
        items.append((n, offset))
        offset += len(n)+1
    return [i for _, i in sorted(items, key=lambda item: item[0])]


def compile_images(work, arch, compiler):
    images = {}
    for source, name in [("lls.kn", "lls"), ("trace.kn", "trace")]:
        dest = name+"."+arch
        flags = ["build", source, "--io", "--no-solver", "--target", arch, "-o", dest]
        p = run(work, [compiler, *flags])
        need(not p.stdout and not p.stderr, p)
        data = (work / dest).read_bytes()
        need(data.startswith(b"\x7fELF\x02\x01") and int.from_bytes(data[18:20], "little") ==
             (62 if arch == "x86_64" else 183), dest)
        images[name] = dict(artifact=dest, subject_artifact_digest=digest(data), flags=flags)
    return images


def controls(work, arch, runner, images):
    equations = []
    records = []

    def check(which, flags, expected, stdin=b"", code=0, err=b"", locale="C"):
        args = [*runner, "./"+images[which]["artifact"], *flags]
        p = run(work, args, stdin=stdin, code=code, locale=locale)
        need((p.stdout, p.stderr) == (expected, err), (args, p.stdout, p.stderr, expected, err))
        records.append(dict(artifact=which, flags=flags, stdin_hex=stdin.hex(), locale=locale,
                            expected=dict(code=code, stdout_hex=expected.hex(), stderr_hex=err.hex()),
                            observed=dict(code=p.returncode, stdout_hex=p.stdout.hex(), stderr_hex=p.stderr.hex())))
        return p.stdout

    def equation(lhs, data):
        name = f"check_{arch}_{len(equations)}"
        equations.append(f"theorem {name} : {lhs} = {data} := by decide\n#print axioms {name}")

    for mode, flags in MODES.items():
        for i, names in enumerate(PACKETS):
            answer = packed_offsets(names, mode)
            stream = check("trace", flags, b"".join(f"{v}\n".encode() for v in answer), packet(names))
            equation(f"(sort (packed .{mode} part{i})).map Entry.offset",
                     [int(v) for v in stream.splitlines()])
        for zero in (False, True):
            target = expected(NAMES, mode, zero)
            args = [*flags, *(["--zero"] if zero else []), "tree"]
            stdout = check("lls", args, target)
            equation(f"render .{mode} tree [] {str(zero).lower()}", list(stdout))
            check("lls", args, target, locale="C.UTF-8")
        base = b"tree/"
        sub = b"tree/sub/"
        target = expected(NAMES, mode, True, base) + expected(CHILD, mode, True, sub)
        stdout = check("lls", [*flags, "-R", "--zero", "tree/"], target)
        equation(f"render .{mode} tree {list(base)} true ++ render .{mode} child {list(sub)} true",
                 list(stdout))

    error = b"lls: cannot read metadata\nmissing: 2\n"
    check("lls", ["--zero", "missing"], b"", code=2, err=error)
    check("trace", ["--zero", "-R"], b"", packet([b"missing"]), code=1, err=error)
    check("trace", ["-l", "missing"], b"", code=1, err=b"lls: cannot inspect directory\nmissing: 2\n")
    check("lls", ["--zero", "tree/A", "tree/alias", "tree/A"],
          b"tree/A\0tree/A\0tree/alias\0")
    check("trace", [], b"", b"\x00"*19, code=1, err=b"lls: short directory record\n")
    check("trace", [], b"", packet([b"a/b"]), code=1, err=b"lls: invalid directory component\n")
    check("trace", [], b"", packet([b""]), code=1, err=b"lls: empty or unterminated directory name\n")
    check("trace", [], b"", packet([b"abc"]).replace(b"\0\xaa", b"zz"),
          code=1, err=b"lls: empty or unterminated directory name\n")
    return equations, records


def kernel(work, lean, checker, equations):
    def compile_one(module):
        args = [lean, "-t0", "-j1", "-DwarningAsError=true", "-o", module+".olean", module+".lean"]
        p = run(work, args)
        log = (p.stdout+p.stderr).decode()
        (work / (module+".log")).write_text(log)
        info = {}
        statements = re.findall(r"^theorem (\w+)", (work / (module+".lean")).read_text(), re.M)
        for name in statements:
            full = ("Listing." if module == "Listing" else "") + name
            match = re.findall(r"^'"+re.escape(full)+r"' (?:does not depend on any axioms|"
                               r"depends on axioms: \[([^\]]*)\])$", log, re.M)
            need(len(match) == 1, (full, log))
            used = match[0].split(", ") if match[0] else []
            need(set(used) <= {"propext", "Quot.sound"}, (full, used))
            info[full] = used
        need(len(info) == (47 if module == "Listing" else len(equations)), module)
        p = run(work, [checker, "-v", module])
        trace = p.stdout + p.stderr
        need(("replaying "+module).encode() in trace, trace)
        (work / (module+".replay")).write_bytes(trace)
        return info

    declarations = compile_one("Listing")
    intro = ["import Listing", "open Listing", "set_option maxRecDepth 4096", "set_option maxHeartbeats 3000000",
             f"def tree : Rows := {rows(NAMES+SPECIAL)}", f"def child : Rows := {rows(CHILD+SPECIAL)}"]
    intro.extend(f"def part{i} : Rows := {rows(ns)}" for i, ns in enumerate(PACKETS))
    checks = [f"#check {name}" for name in declarations]
    (work / "Observed.lean").write_text("\n".join(intro+checks+equations)+"\n")
    observed = compile_one("Observed")
    # Alter one membership flag, an equal-key tie, a comparison and a delimiter.
    bad = [
        "example : offsets .normal demo = [0,2,17,12,20,7,5] := by decide",
        "example : offsets .normal demo = [20,12,7,5] := by decide",
        "example : arena [128,0] [127,0] = true := by decide",
        "example : render .normal demo [] true = [97,0,97,0,97,98,0,255,10] := by decide",
    ]
    (work / "Rejected.lean").write_text("\n".join(intro+bad)+"\n")
    p = run(work, [lean, "-j1", "-t0", "Rejected.lean"], code=1)
    rejected = p.stdout+p.stderr
    (work / "Rejected.log").write_bytes(rejected)
    errors = re.findall(rb"Rejected.lean:(\d+):\d+: error", rejected)
    need(list(map(int, errors)) == list(range(len(intro)+1, len(intro)+len(bad)+1)), rejected)
    need(rejected.count(b"proved that the proposition") == len(bad), rejected)
    return dict(checked=declarations, observed=observed, rejected=len(bad))


def execute(work, contract):
    need(platform.machine() == "x86_64" and platform.system() == "Linux", "requires a Linux x86-64 host")
    work = work.resolve()
    spec = laws(contract)
    source = SOURCE.read_bytes()
    need(digest(source) == SUBJECT, "changed lls source, review the binding before reuse")
    (work / "lls.kn").write_bytes(source)
    (work / "trace.kn").write_text(driver(source.decode()))
    shutil.copyfile(LEAN, work / LEAN.name)
    lean = Path(shutil.which("lean")).resolve()
    checker = lean.with_name("leanchecker")
    emulator = Path(shutil.which("qemu-aarch64-static")).resolve()
    tools = [lean, checker, emulator, ROOT/"kern", ROOT/"kern-cross"]
    hashes = {str(p): digest(p.read_bytes()) for p in tools}
    file_tree(work)
    equations, observations = [], {}
    for arch, compiler, command in [("x86_64", ROOT/"kern", []), ("aarch64", ROOT/"kern-cross", [str(emulator)])]:
        images = compile_images(work, arch, compiler)
        bindings, runs = controls(work, arch, command, images)
        observations[arch] = dict(emulated=bool(command), runner=command, images=images, runs=runs)
        equations.extend(bindings)
    checked = kernel(work, lean, checker, equations)
    need(hashes == {str(p): digest(p.read_bytes()) for p in tools}, "tool changed during execution")
    dependencies = [SOURCE, LEAN, Path(__file__).resolve(), LEAN.with_suffix(".md"), ROOT/"Makefile",
                    ROOT/"src/crc.inc", ROOT/"native/aarch64/ops.inc", ROOT/"native/aarch64/templates.s",
                    *sorted((ROOT/"src").glob("*.s")), *sorted((ROOT/"native/task").glob("*.s"))]
    files = {f.name: digest(f.read_bytes()) for f in sorted(work.iterdir()) if f.is_file()}
    need(files["lls.kn"] == digest(SOURCE.read_bytes()) and files[LEAN.name] == digest(LEAN.read_bytes()),
         "source or proof changed during execution")
    result = dict(purpose="public development only", scoring=False, status="NOT_RUN", digest_algorithm="SHA-256",
                  law_bindings=spec, subject_implementation_digest=SUBJECT, host=platform.platform(),
                  source_files={str(p.relative_to(ROOT)): digest(p.read_bytes()) for p in dependencies},
                  tools=hashes, lean=run(work, [lean, "--version"]).stdout.decode(), files=files,
                  premises="proofs/Listing.md", replay="python3 -B tests/listing_proofs.py",
                  theorem_inventory=checked, observations=observations)
    (work/"evidence.json").write_text(json.dumps(result, indent=2, sort_keys=True)+"\n")
    print(f"{len(checked['checked'])} checked model theorems, {len(checked['observed'])} output equalities, "
          f"{checked['rejected']} rejected mutations")
    for arch, report in observations.items():
        print(arch, "emulated" if report["emulated"] else "host", len(report["runs"]), "executions",
              report["images"]["lls"]["subject_artifact_digest"])
    print("LAW-011 and LAW-012 remain NOT_RUN. No acceptance scoring.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--contract", type=Path, help="require an exact v0.1 formal_laws.md")
    parser.add_argument("--out", type=Path, help="retain the checks in a new directory")
    args = parser.parse_args()
    if args.out:
        args.out.mkdir(mode=0o700)
        execute(args.out, args.contract)
    else:
        with tempfile.TemporaryDirectory() as temp:
            execute(Path(temp), args.contract)


if __name__ == "__main__":
    main()
