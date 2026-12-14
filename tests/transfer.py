"""Replay the public transfer proofs and observe a fresh local client. No scoring."""
import argparse
from dataclasses import dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import tempfile
import threading

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "utilities/lfetch.kn"
MODEL = ROOT / "proofs/Transfer.lean"
KERN = ROOT / "kern"
CROSS = ROOT / "kern-cross"
MAX = 2**63 - 1
CONTRACT = "34cc848bfa33cce2ec761c99fb9c6e7d93e0f80265d848fea8ad6fe86968e8c3"
# This review covers all callees and task entry points, including the parts
# outside the restricted token grammar. A changed client requires a new review.
REVIEWED = "1d6593ae996ed169d383f080238186fd89ff200a9672ac8431e1c37210c02f9a"
SYMBOLS = {
    "LAW-016": ["charge", "overspend", "scalar", "response_field", "consume", "chunks",
                "response_body", "redirect", "deliver", "transfer", "main"],
    "LAW-017": ["next_hop", "extra_hop", "arguments", "build_request", "send_request",
                "redirect", "transfer", "main"],
}
SITES = {
    'chargeRule.tokens "left" "n"': ("  if n<0 ||", "\n\nfn next_hop"),
    'hopRule.tokens "used" "cap"': ("  if used<0 ||", "\n\nnever overspend"),
    "outputSite": ("      let residual into remaining=", "      cursor=cursor+n;"),
    "followSite": ("    let following into hops=", "    let closed=disconnect();"),
    "grantSite": ("    let result=resolve();", "\n  }\n\n  proc deliver"),
    "requestSite": ("    var pending=1;", "\n  }\n\n  proc main"),
}
TOKEN = re.compile(r"\s+|[A-Za-z_][A-Za-z0-9_]*|[0-9]+|\|\||&&|>=|<=|==|!=|[-+()<>{},;=]")
MUTATIONS = [
    ("n>left { -1", "n>=left { -1", "E33"),
    ("used>=cap { -1", "used>cap { -1", "E30"),
    ("{ left-n }", "{ left+n }", "E30"),
    ("{ used+1 }", "{ used }", "E33"),
    ("if residual<0", "if residual<=0", None),
    ("return 63 without residual; }\n      if save", "return 0 without residual; }\n      if save", None),
    ("net(7,wire,n,cursor)", "net(7,wire,n+1,cursor)", None),
    ("if save!=0", "if save==0", None),
    ("remaining=residual;", "remaining=limit;", "E66"),
    ("remaining=residual;", "", "E67"),
    ("return 63 without residual;", "return 63;", "E68"),
    ("if following<0", "if following>0", None),
    ("let framing=response_body(0);", "let framing=response_body(1);", None),
    ("hops=following;", "hops=0;", "E66"),
    ("hops=following;", "", "E68"),
    ("if next!=0 { return next; }", "if next!=0 { return 0; }", None),
    ("let result=send_request();", "let again=send_request(); let result=send_request();", None),
]


def need(ok, detail):
    if not ok:
        raise AssertionError(detail)


def digest(data):
    return sha256(data).hexdigest()


def run(*args, wd=ROOT, status=0):
    p = subprocess.run(args, cwd=wd, capture_output=True, timeout=60,
                       env=dict(os.environ, LEAN_PATH=str(wd)))
    need(p.returncode == status, (args, p.returncode, p.stdout, p.stderr))
    return p


def contract(path):
    data = path.read_bytes()
    need(digest(data) == CONTRACT, "expected v0.1 formal_laws.md")
    sections = {}
    for key in ("LAW-016", "LAW-017"):
        start = data.index(b"### " + key.encode() + b" ")
        end = data.index(b"\n### LAW-", start)
        sections[key] = dict(law_id=key, status="NOT_RUN", span=[start, end], symbols=SYMBOLS[key],
                             spec_digest=digest(data[start:end]), subject_implementation_digest=REVIEWED)
    return sections


def extract(src):
    terms = {}
    for name, (begin, end) in SITES.items():
        need(src.count("\n" + begin) == 1, begin)
        i = src.index("\n" + begin) + 1
        j = src.index(end, i)
        fragment = src[i:j]
        tokens = TOKEN.findall(fragment)
        need("".join(tokens) == fragment, fragment)
        terms[name] = dict(span=[i, j], tokens=[tok for tok in tokens if not tok.isspace()])
    return terms


def equation(name, term):
    return f"example : {name} = {json.dumps(term['tokens'])} := by rfl"


def controls(work, src, original):
    bad, changes = [], []
    for i, (before, after, expected) in enumerate(MUTATIONS):
        need(src.count(before) == 1, before)
        text = src.replace(before, after)
        modified = extract(text)
        changed = [k for k, v in modified.items() if v["tokens"] != original[k]["tokens"]]
        need(len(changed) == 1, (before, changed))
        site = changed[0]
        bad.append(equation(site, modified[site]))
        if expected:
            file = work / f"changed{i}.kn"
            file.write_text(text)
            p = run(KERN, "check", file, "--io", "--net", status=1)
            need(expected.encode() in p.stderr, p.stderr)
            (work / f"changed{i}.log").write_bytes(p.stderr)
        changes.append(dict(before=before, after=after, site=site, diagnostic=expected))
    bad.extend([
        "example : charge 2 3 = 0 := by rfl",
        "example : nextHop 0 0 = 1 := by rfl",
        "example : Write (.writing 2 0 2 1 []) (.writing 2 0 2 3 []) := .part (by decide)",
        "example : Write (.failed 2 23) (.complete 2) := .finish",
        "example : Trace 3 0 0 2 .issued := .issue .begin",
    ])
    return bad, changes


def replay(work, src, lean, checker):
    def compile_module(name):
        result = run(lean, "-j1", "-t0", "-DwarningAsError=true", "-o", name + ".olean",
                     name + ".lean", wd=work)
        (work / (name + ".log")).write_bytes(result.stdout + result.stderr)
        check = run(checker, "-v", name, wd=work)
        replayed = check.stdout + check.stderr
        need(b"replaying " + name.encode() in replayed, replayed)
        (work / (name + ".replay")).write_bytes(replayed)
        return result.stdout.decode()

    shutil.copyfile(MODEL, work / MODEL.name)
    log = compile_module("Transfer")
    names = re.findall(r"^theorem (\w+)", MODEL.read_text(), re.M)
    for name in names:
        need(f"'Transfer.{name}'" in log, name)
    for used in re.findall(r"depends on axioms: \[([^\]]*)\]", log):
        need(set(used.split(", ")) <= {"propext", "Quot.sound"}, used)
    sites = extract(src)
    header = ["import Transfer", "open Transfer"]
    good = [equation(k, v) for k, v in sites.items()]
    good.extend("#check Transfer." + name for name in names)
    (work / "Source.lean").write_text("\n".join(header + good) + "\n")
    compile_module("Source")
    bad, changes = controls(work, src, sites)
    (work / "Invalid.lean").write_text("\n".join(header + bad) + "\n")
    p = run(lean, "-j1", "-t0", "Invalid.lean", wd=work, status=1)
    diagnostics = p.stdout + p.stderr
    (work / "Invalid.log").write_bytes(diagnostics)
    lines = {int(i) for i in re.findall(rb"Invalid.lean:(\d+):\d+: error", diagnostics)}
    need(lines == set(range(3, 3 + len(bad))), lines)
    return dict(lean=run(lean, "--version").stdout.decode(), assumptions=log,
                theorems=names, sites=sites, changed=changes, rejected=len(bad))


def build(work, target, arm):
    cpu = target == "x86_64"
    compiler = [KERN] if cpu else [CROSS]
    flags = [] if cpu else ["--target", target]
    module = work / f"build/lfetch.{target}.ktm"
    run(*compiler, "build", work / "lfetch.kn", "--io", "--net", *flags, "-o", module)
    helper = work / ("helpers-" + target)
    run(*compiler, "build", work / "helpers.kn", *flags, "-o", helper)
    assembler = ["as", "--64"] if cpu else ["clang", "--target=aarch64-linux-gnu", "-c"]
    objects = []
    for part in ("host", "output", "transport"):
        obj = work / f"{part}-{target}.o"
        run(*assembler, ROOT / f"native/net/{part}-{target}.s", "-o", obj, wd=work)
        objects.append(obj)
    binary = work / ("lfetch-" + target)
    if cpu:
        linker = ["ld"]
        loader = "/lib64/ld-linux-x86-64.so.2"
        libs = ["-lssl", "-lcrypto", "-lc"]
        runner = []
    else:
        linker = ["ld.lld", "-m", "aarch64elf"]
        loader = "/lib/ld-linux-aarch64.so.1"
        libs = ["-L" + str(arm / "lib/aarch64-linux-gnu"), "-l:libssl.so.3",
                "-l:libcrypto.so.3", "-l:libc.so.6"]
        runner = ["qemu-aarch64-static", "-L", str(arm), "-E", "LD_LIBRARY_PATH=/lib/aarch64-linux-gnu"]
    run(*linker, "-pie", "-z", "noexecstack", "-z", "relro", "-z", "now",
        "--dynamic-linker", loader, "-o", binary, *objects, *libs)
    need(binary.read_bytes().count(module.read_bytes()) == 1, "embedded module differs")
    loader_path = Path(loader) if cpu else arm / loader[1:]
    listing = run(*runner, loader_path, "--list", binary).stdout
    (work / (target + ".libraries")).write_bytes(listing)
    dependencies = {str(loader_path): digest(loader_path.read_bytes())}
    for line in listing.decode().splitlines():
        if " => " not in line:
            continue
        name, resolved = line.strip().split(" => ", 1)
        if name == loader:
            continue
        path = Path(resolved.split(" (0x", 1)[0])
        need(path.is_absolute(), line)
        if not cpu:
            path = arm / path.relative_to("/")
        dependencies[str(path)] = digest(path.read_bytes())
    return runner, binary, helper, dependencies


def boundaries(runner, helper):
    checks = []
    for a in (-(MAX + 1), -1, 0, 1, 100, MAX-1, MAX):
        for b in (-(MAX + 1), -1, 0, 1, 100, MAX-1, MAX):
            for k, expected in enumerate([a-b if 0 <= b <= a else -1, a+1 if 0 <= a < b else -1]):
                p = run(*runner, helper, str(k), str(a), str(b))
                need(p.stdout == f"{expected}\n".encode(), (k, a, b, p.stdout, expected))
                checks.append([k, a, b, expected])
    return checks


def message(fields, data=b"", status=b"200 OK"):
    return b"HTTP/1.1 " + status + b"\r\n" + fields + b"\r\n\r\n" + data


def move(path, data=b""):
    headers = b"Location: " + path + b"\r\nContent-Length: " + str(len(data)).encode()
    return message(headers, data, b"302 Found")


@dataclass(frozen=True)
class Case:
    name: str
    flags: tuple
    replies: tuple
    expected: bytes = b""
    code: int = 0
    sink: str = "stdout"


def cases():
    one = b"/one"
    two = b"/two"
    cap = ("--max-filesize", "3")
    zero = ("--max-filesize", "0")
    fixed = message(b"Content-Length: 3", b"abc")
    empty = message(b"Content-Length: 0")
    chunk = b"Transfer-Encoding: chunked"
    pieces = b"1\r\na\r\n2\r\nbc\r\n"
    large = b"x" * 65537
    for name, flags, wire, result, code in [
        ("empty", zero, empty, b"", 0),
        ("zero", zero, message(b"Content-Length: 1", b"a"), b"", 63),
        ("exact", cap, fixed, b"abc", 0),
        ("large-cap", ("--max-filesize", str(MAX)), fixed, b"abc", 0),
        ("over", cap, message(b"Content-Length: 4", b"abcd"), b"", 63),
        ("declared-max", cap, message(b"Content-Length: 9223372036854775807"), b"", 63),
        ("declared-overflow", cap, message(b"Content-Length: 9223372036854775808"), b"", 8),
        ("close", cap, message(b"Connection: close", b"abc"), b"abc", 0),
        ("close-zero", zero, message(b"Connection: close", b"a"), b"", 63),
        ("chunked", cap, message(chunk, pieces + b"0\r\n\r\n"), b"abc", 0),
        ("chunked-over", cap, message(chunk, pieces + b"1\r\nd\r\n0\r\n\r\n"), b"abc", 63),
        ("chunked-short", cap, message(chunk, b"3\r\nab"), b"ab", 18),
        ("chunked-overflow", cap, message(chunk, b"8000000000000000\r\n"), b"", 8),
        ("chunked-split", ("--max-filesize", "65537"),
         message(chunk, b"10001\r\n" + large + b"\r\n0\r\n\r\n"), large, 0),
        ("identity", cap, message(b"Content-Encoding: identity\r\nContent-Length: 3", b"abc"), b"abc", 0),
        ("no-decompression", cap, message(b"Content-Encoding: gzip\r\nContent-Length: 3", b"abc"), b"", 8),
    ]:
        yield Case(name, flags, ((one, wire),), result, code)
    for sink in ("file", "atomic"):
        yield Case(sink, cap, ((one, fixed),), b"abc", 0, sink)
        yield Case(sink + "-partial", cap, ((one, fixed),), b"ab" if sink == "file" else b"old", 23, sink)
        yield Case(sink + "-over", cap, ((one, message(chunk, pieces + b"1\r\nd\r\n0\r\n\r\n")),),
                   b"abc" if sink == "file" else b"old", 63, sink)
    redirect = ("-L", "--max-redirs")
    yield Case("disabled", (), ((one, move(two, b"old")),), b"old")
    yield Case("no-grant", (*redirect, "0"), ((one, move(two)),), code=66)
    yield Case("drain", (*redirect, "1", *cap), ((one, move(two, b"old")), (two, fixed)), b"abc")
    yield Case("drain-over", (*redirect, "1", *cap), ((one, move(two, b"four")),), code=63)
    yield Case("chain-exact", (*redirect, "2"), ((one, move(two)), (two, move(b"/end")),
               (b"/end", fixed)), b"abc")
    yield Case("chain-over", (*redirect, "2"), ((one, move(two)), (two, move(b"/end")),
               (b"/end", move(one))), code=66)
    yield Case("cycle", (*redirect, "3"), ((one, move(two)), (two, move(one))) * 2, code=66)
    yield Case("self-default", ("-L",), ((one, move(one)),) * 11, code=66)
    yield Case("self-max", (*redirect, "100"), ((one, move(one)),) * 101, code=66)


def observe(work, runner, binary, case):
    folder = work / case.name
    folder.mkdir()
    flags = list(case.flags)
    if case.sink != "stdout":
        (folder / "out").write_bytes(b"old")
        flags.extend(["-o", "out"])
    if case.sink == "atomic":
        flags.append("--atomic-output")
    command = [*runner, binary, *flags]
    if case.name.endswith("-partial"):
        command = ["prlimit", "--fsize=2:2", "--", *command]

    observed, errors = [], []
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen(4)
        listener.settimeout(4)
        authority = f"127.0.0.1:{listener.getsockname()[1]}"
        command.append(f"http://{authority}/one")

        def server():
            try:
                for path, reply in case.replies:
                    peer, _ = listener.accept()
                    with peer:
                        peer.settimeout(4)
                        header = b""
                        while not header.endswith(b"\r\n\r\n"):
                            part = peer.recv(4096)
                            need(part and len(header) + len(part) <= 65536, header[:128])
                            header += part
                        fields = header.split(b"\r\n")
                        need(fields[0] == b"GET " + path + b" HTTP/1.1", fields[0])
                        need(b"Accept-Encoding: identity" in fields, fields)
                        need(b"Connection: close" in fields, fields)
                        need(b"Host: " + authority.encode() in fields, fields)
                        observed.append(dict(request=header.decode("ascii"), reply=digest(reply)))
                        peer.sendall(reply)
            except Exception as error:
                errors.append(str(error))

        worker = threading.Thread(target=server, daemon=True)
        worker.start()
        try:
            result = subprocess.run(command, cwd=folder, stdin=subprocess.DEVNULL, timeout=12,
                                    capture_output=True)
        finally:
            worker.join(5)
        need(not errors and not worker.is_alive(), (case.name, errors))
        need(len(observed) == len(case.replies), (case.name, len(observed)))
        listener.setblocking(False)
        try:
            peer, _ = listener.accept()
        except BlockingIOError:
            pass
        else:
            peer.close()
            raise AssertionError((case.name, "unexpected connection"))
    (folder / "stdout").write_bytes(result.stdout)
    (folder / "stderr").write_bytes(result.stderr)
    need(result.returncode == case.code, (case.name, result.returncode, result.stderr[:200]))
    actual = result.stdout
    if case.sink != "stdout":
        need(not result.stdout, case.name)
        need({f.name for f in folder.iterdir()} == {"out", "stdout", "stderr"}, case.name)
        actual = (folder / "out").read_bytes()
    need(actual == case.expected, (case.name, actual[:128], case.expected[:128]))
    return dict(case=case.name, flags=flags, status=result.returncode, sink=case.sink,
                expected=dict(status=case.code, bytes=len(case.expected), content=digest(case.expected),
                              requests=len(case.replies)),
                bytes=len(actual), content=digest(actual), observed=observed,
                size_limit=2 if case.name.endswith("-partial") else None)


def execute(work, spec, arm):
    sections = contract(spec)
    source = SOURCE.read_bytes()
    need(digest(source) == REVIEWED, "lfetch changed. Recheck control flow against Transfer.md")
    src = source.decode("ascii")
    lean = Path(shutil.which("lean")).resolve()
    checker = lean.with_name("leanchecker")
    targets = ["x86_64"] + (["aarch64"] if arm else [])
    inputs = [SOURCE, MODEL, Path(__file__).resolve(), MODEL.with_suffix(".md"), ROOT / "src/crc.inc"]
    inputs.extend(ROOT / f"native/net/{part}-{target}.s" for target in targets
                  for part in ("host", "transport", "output"))
    solver = ROOT / ".venv/bin/z3"
    tools = [KERN, lean, checker, solver if solver.exists() else Path("/usr/bin/z3")]
    tools.extend(Path(shutil.which(s)) for s in ("as", "ld", "prlimit"))
    if arm:
        tools.append(CROSS)
        tools.extend(Path(shutil.which(s)) for s in ("clang", "ld.lld", "qemu-aarch64-static"))
    tool_ids = {str(f): digest(f.read_bytes()) for f in tools}
    subjects = {str(f.relative_to(ROOT)): digest(f.read_bytes()) for f in inputs}
    (work / "build").mkdir()
    (work / "src").mkdir()
    shutil.copyfile(ROOT / "src/crc.inc", work / "src/crc.inc")
    (work / "lfetch.kn").write_bytes(source)
    (work / "helpers.kn").write_text(src.split("task net {")[0] +
        "fn main(k,a,b) = if k==0 { charge(a,b) } else { next_hop(a,b) }\n")
    run(KERN, "check", work / "lfetch.kn", "--io", "--net")
    fixtures = work / "replies"
    fixtures.mkdir()
    for case in cases():
        for _, reply in case.replies:
            (fixtures / digest(reply)).write_bytes(reply)
    proofs = replay(work, src, lean, checker)
    print(len(proofs["theorems"]), "Lean theorems,", len(proofs["sites"]), "source equations,",
          proofs["rejected"], "rejected controls")
    results = {}
    for target in targets:
        runner, binary, helper, dependencies = build(work, target, arm)
        traces = work / target
        traces.mkdir()
        checks = boundaries(runner, helper)
        observed = [observe(traces, runner, binary, case) for case in cases()]
        results[target] = dict(runner=runner or ["native"], checks=checks, loopback=observed,
                               subject_artifact_digest=digest(binary.read_bytes()),
                               libraries=dependencies, options=["--io", "--net"])
        print(target, "emulated" if runner else "native", len(checks), "helper executions,",
              len(observed), "loopback cases,", sum(len(t["observed"]) for t in observed), "requests")
    for path in inputs:
        need(digest(path.read_bytes()) == subjects[str(path.relative_to(ROOT))], path)
    for path in tools:
        need(digest(path.read_bytes()) == tool_ids[str(path)], path)
    proofs["certificate_digests"] = {m: digest((work / m).read_bytes())
                                      for m in ("Transfer.olean", "Source.olean")}
    proofs["statements"] = "Source.log"
    proofs["checker"] = str(checker)
    report = dict(purpose="public development controls", scoring=False, spec_digest=CONTRACT,
                  laws=sections, hash="SHA-256", inputs=subjects, tools=tool_ids,
                  files={str(f.relative_to(work)): digest(f.read_bytes())
                         for f in sorted(work.rglob("*")) if f.is_file()},
                  proofs=proofs, clients=results, assumptions="proofs/Transfer.md")
    (work / "evidence.json").write_text(json.dumps(report, indent=2) + "\n")
    print("Public controls only. No acceptance or performance scoring.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--contract", type=Path,
                        default=ROOT / ".research/contracts/language_goal_v0_1/formal_laws.md")
    parser.add_argument("--arm-root", type=Path, help="also run the AArch64 build with QEMU and this sysroot")
    parser.add_argument("--out", type=Path, help="preserve logs in a new directory")
    args = parser.parse_args()
    arm = args.arm_root.resolve() if args.arm_root else None
    if args.out:
        args.out.mkdir(parents=True)
        execute(args.out.resolve(), args.contract, arm)
    else:
        with tempfile.TemporaryDirectory() as directory:
            execute(Path(directory), args.contract, arm)


if __name__ == "__main__":
    main()
