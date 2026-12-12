"""Replay public framing and header-routing controls on loopback. No scoring."""
import argparse
from contextlib import ExitStack
from dataclasses import dataclass
import json
from pathlib import Path
import re
import shutil
import socket
import ssl
import subprocess
import tempfile
import threading

from transfer import CONTRACT, CROSS, KERN, ROOT, SOURCE, build, digest, need, run

MODEL = ROOT / "proofs/Framing.lean"
REVIEWED = "4807abe1c48f8ca0940458b612e07b17d280128cccf70a7be74e1fb8a42b65c5"
SITES = [
    ("response_body", "if method==@ || status==@ || status==@ { return 0; }"),
    ("response_body", "if status==@ {\n      if length>0 { return 8; }"),
    ("chunks", "if status==@ { return 8; }"),
    ("redirect", "if method==@ {\n      if status==@ || status==@ || status==@ {\n        method=@;"),
    ("authority", "port=@;\n    if tls!=0 { port=@; }"),
    ("resolve", "if !same { fields=@; }"),
    ("header", 'if is(key,key_n,"proxy-authorization") { return @; }'),
    ("build_request", 'if method==@ { pos=put(request,0,"GET "); }\n'
                      '    if method==@ { pos=put(request,0,"HEAD "); }\n'
                      '    if method==@ { pos=put(request,0,"POST "); }'),
]
LAW_REGIONS = {
    "LAW-015": ["scalar", "field", "receive", "read_line", "response_field", "field_section",
                "response_head", "consume", "extensions", "chunk_end", "chunks", "response_body",
                "build_request", "redirect", "send_request", "transfer"],
    "LAW-018": ["header", "lower", "address", "dotted", "authority", "resolve", "build_request",
                "redirect", "send_request", "transfer"],
}


def binding(src):
    operands = []
    for proc, fragment in SITES:
        marker = "\n  proc " + proc + "("
        need(src.count(marker) == 1, proc)
        start = src.index(marker)
        end = src.index("\n  }\n", start)
        pattern = re.escape(fragment).replace("@", "([0-9]+)")
        hits = list(re.finditer(pattern, src[start:end]))
        need(len(hits) == 1, proc)
        hit = hits[0]
        for i, token in enumerate(hit.groups(), 1):
            operands.append((int(token), start + hit.start(i), start + hit.end(i)))
    need(len(operands) == 17, "changed rule layout")
    return operands


def subject(path, src):
    data = path.read_bytes()
    need(digest(data) == CONTRACT, "expected formal_laws.md v0.1")
    need(digest(src.encode("ascii")) == REVIEWED, "client changed, review the procedure binding")
    laws = {}
    for key, procedures in LAW_REGIONS.items():
        i = data.index(b"### " + key.encode() + b" ")
        j = data.index(b"\n### LAW-", i)
        symbols = {}
        for name in procedures:
            i0 = src.index("\n  proc " + name + "(") + 1
            i1 = src.index("\n  }\n", i0) + 4
            symbols[name] = dict(span=[i0, i1], digest=digest(src[i0:i1].encode("ascii")))
        laws[key] = dict(law_id=key, status="NOT_RUN", spec_digest=digest(data[i:j]),
                         subject_implementation_digest=REVIEWED, procedures=symbols)
    return laws


@dataclass(frozen=True)
class Example:
    name: str
    body: bytes
    expected: bytes
    status: int = 0
    suffix: bytes = b""
    method: str = "GET"
    redirects: tuple = ()
    sections: tuple = ((200, (3,)),)
    trailers: bytes = b"\r\n"
    fragment: bool = False

    def header(self):
        wire = b""
        for status, declarations in self.sections:
            wire += f"HTTP/1.1 {status} OK\r\n".encode()
            for item in declarations:
                wire += (b"Transfer-Encoding: chunked\r\n" if item == "T" else
                         f"Content-Length: {item}\r\n".encode())
            wire += b"\r\n"
        return wire


def examples():
    for method in ("GET", "HEAD", "POST"):
        skip = method == "HEAD"
        yield Example("paired-" + method, b"abcTail", b"" if skip else b"abc",
                      suffix=b"abcTail" if skip else b"Tail", method=method)
        yield Example("truncated-" + method, b"", b"", 0 if skip else 18, method=method)
    for code in (301, 302, 303, 307, 308):
        yield Example("rewrite-" + str(code), b"abc", b"abc", method="POST", redirects=(code,))
    yield Example("head-303", b"", b"", method="HEAD", redirects=(303,))
    yield Example("interim", b"abc", b"abc", sections=((100, ()), (103, ()), (200, (3,))), fragment=True)
    yield Example("interim-only", b"", b"", 18, sections=((103, ()),))
    yield Example("bad-interim", b"", b"", 8, sections=((103, (0,)), (200, (0,))))
    yield Example("switch", b"", b"", 8, sections=((101, ()),))
    yield Example("no-content", b"tail", b"", suffix=b"tail", sections=((204, ()),))
    yield Example("no-content-length", b"", b"", 8, sections=((204, (0,)),))
    yield Example("not-modified", b"tail", b"", suffix=b"tail", sections=((304, (7,)),))
    yield Example("close-binary", b"\x00\r\n\xff", b"\x00\r\n\xff", sections=((200, ()),))
    yield Example("reset-close", b"", b"", sections=((205, ()),))
    yield Example("reset-long", b"x", b"", 8, sections=((205, ()),))
    yield Example("reset-empty", b"", b"", sections=((205, (0,)),))
    yield Example("reset-fixed", b"x", b"", 8, sections=((205, (1,)),))
    for n, decl in enumerate(((3, 3), (3, 4), (3, "T"), ("T", 3), ("T", "T"))):
        yield Example(f"conflict-{n}", b"abc", b"", 8, sections=((200, decl),))
    chunked = ((200, ("T",)),)
    yield Example("reset-zero-chunk", b"0\r\n\r\n", b"", sections=((205, ("T",)),))
    yield Example("reset-nonzero-chunk", b"1\r\nx\r\n0\r\n\r\n", b"", 8, sections=((205, ("T",)),))
    yield Example("chunk-payload", b'1;z="a"\r\nA\r\n2\r\n\x00B\r\n0\r\nX-End: y\r\n\r\ntail',
                  b"A\x00B", suffix=b"tail", sections=chunked, trailers=b"X-End: y\r\n\r\n", fragment=True)
    yield Example("chunk-short", b"3\r\nab", b"ab", 18, sections=chunked)
    yield Example("chunk-separator", b"1\r\naX\n", b"a", 8, sections=chunked)
    yield Example("chunk-trailer-short", b"1\r\na\r\n0\r\n", b"a", 18, sections=chunked)
    yield Example("chunk-bad-size", b"z\r\n", b"", 8, sections=chunked)


def raw_cases():
    for name, wire, expected, status in [
        ("overflow", b"Content-Length: 9223372036854775808", b"", 8),
        ("plus", b"Content-Length: +1", b"", 8),
        ("comma", b"Content-Length: 1,1", b"", 8),
        ("unsupported", b"Transfer-Encoding: gzip", b"", 8),
        ("obs-fold", b"Content-Length: 1\r\n X", b"", 8),
    ]:
        yield name, b"HTTP/1.1 200 OK\r\n" + wire + b"\r\n\r\nx", expected, status
    yield "lf", b"HTTP/1.1 200 OK\n\n", b"", 8
    yield "old-chunk", b"HTTP/1.0 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n0\r\n\r\n", b"", 8
    head = b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n"
    yield "trailer-conflict", head + b"0\r\nContent-Length: 0\r\n\r\n", b"", 8
    yield "chunk-overflow", head + b"8000000000000000\r\n", b"", 8
    yield "quote", head + b'1;a="bad\r\n', b"", 8
    payload = bytes(range(256)) * 257
    yield "chunk-buffer", head + b"10100\r\n" + payload + b"\r\n0\r\n\r\n", payload, 0


def literal(data):
    return str(list(data))


def model_case(case):
    lines = [(b"0\r\n", 0), (b"1\r\n", 1), (b'1;z="a"\r\n', 1), (b"2\r\n", 2), (b"3\r\n", 3)]
    sizes = ", ".join(f"({literal(line)}, {n})" for line, n in lines)
    sections = []
    for status, fields in case.sections:
        decls = ", ".join(".chunked" if d == "T" else f".length {d}" for d in fields)
        sections.append(f"⟨{status}, true, [{decls}]⟩")
    lex = f"(exampleLex {literal(case.header())} [{', '.join(sections)}] [{sizes}] {literal(case.trailers)})"
    value = "none" if case.status else f"some ({literal(case.expected)}, {literal(case.suffix)})"
    method = {"GET": 1, "HEAD": 2, "POST": 3}[case.method]
    actual = f"(List.foldl (change audited) {method} {list(case.redirects)})"
    return f"example : decoder audited {lex} true {actual} {literal(case.header()+case.body)} = {value} := by rfl"


def rules(operands):
    return "⟨" + ", ".join(str(n) for n, _, _ in operands) + "⟩"


def replay(work, src, lean, checker):
    def check(name):
        p = run(lean, "-j1", "-t0", "-DwarningAsError=true", "-o", name+".olean", name+".lean", wd=work)
        (work / (name+".log")).write_bytes(p.stdout + p.stderr)
        result = run(checker, "-v", name, wd=work)
        text = result.stdout + result.stderr
        need(b"replaying " + name.encode() in text, name)
        (work / (name+".replay")).write_bytes(text)
        for used in re.findall(rb"depends on axioms: \[([^\]]*)\]", p.stdout):
            need(set(used.split(b", ")) <= {b"propext", b"Quot.sound"}, used)
        return p.stdout.decode()
    shutil.copyfile(MODEL, work / MODEL.name)
    log = check("Framing")
    names = re.findall(r"^theorem (\w+)", MODEL.read_text(), re.M)
    for name in names:
        need(f"'Framing.{name}'" in log, name)
    values = binding(src)
    header = ["import Framing", "open Framing"]
    source = [f"def audited : Rules := {rules(values)}", "theorem source : audited = profile := by rfl"]
    for name in ("law015", "issued_method", "law018", "no_credential_flow", "effective_port", "proxy_refused"):
        declaration = f"theorem {name} (r : Rules) (link : r = profile)"
        binders = MODEL.read_text().split(declaration)[1].split(" := by")[0]
        statement = re.sub(r"\br\b", "audited", binders)
        premise = " old next cross" if "(cross :" in statement else ""
        source.extend([f"theorem bound_{name}{statement} := by apply {name} audited source{premise}",
                       f"#print axioms bound_{name}"])
    source.extend("#check Framing." + name for name in names)
    for i, case in enumerate(examples()):
        source.append(model_case(case).replace("example :", f"theorem wire_{i} :", 1))
        source.append(f"#print axioms wire_{i}")
    (work / "Linked.lean").write_text("\n".join(header + source) + "\n")
    linked = check("Linked")
    for i in range(len(list(examples()))):
        need(f"'wire_{i}'" in linked, i)
    reject = []
    for value, start, end in values:
        variant = src[:start] + str(value + 1) + src[end:]
        reject.append(f"example : ({rules(binding(variant))} : Rules) = profile := by rfl")
    reject.extend([
        "example : cut 3 [0,1] = some ([0,1],[]) := by rfl",
        "example : crlf [13,9] = some [] := by rfl",
        "example : decideFields ⟨200,true,[.length 1,.chunked]⟩ = some .chunked := by rfl",
        "example : select profile 2 ⟨200,.fixed 9⟩ = .fixed 9 := by rfl",
        "example : change profile 3 303 = 3 := by rfl",
        "example : same ⟨true,false,[1],9⟩ ⟨false,false,[1],9⟩ = true := by rfl",
        "example : same ⟨true,false,[1],8⟩ ⟨true,false,[1],9⟩ = true := by rfl",
        "example : equalHost [1] [1,2] = true := by rfl",
    ])
    (work / "Rejected.lean").write_text("\n".join(header+reject) + "\n")
    bad = run(lean, "-j1", "-t0", "Rejected.lean", wd=work, status=1)
    output = bad.stdout + bad.stderr
    (work / "Rejected.log").write_bytes(output)
    diagnostics = {int(i) for i in re.findall(rb"Rejected.lean:(\d+):\d+: error", output)}
    need(diagnostics == set(range(3,3+len(reject))), diagnostics)
    return dict(lean=run(lean, "--version").stdout.decode(), checker=str(checker), theorems=names,
                assumptions=log, rules=values, refutations=len(reject), examples=len(list(examples())),
                certificates={n: digest((work / n).read_bytes()) for n in ("Framing.olean","Linked.olean")})


def tls_material(directory):
    cert, key = directory / "loopback.crt", directory / "ephemeral.key"
    run("openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
        "-subj", "/CN=loopback", "-addext", "subjectAltName=IP:127.0.0.1",
        "-addext", "basicConstraints=critical,CA:TRUE", "-keyout", key, "-out", cert)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(cert, key)
    key.unlink()
    return ctx, cert


def listen(resources, host, port=0):
    listener = resources.enter_context(socket.socket(socket.AF_INET6 if ":" in host else socket.AF_INET))
    listener.bind((host, port))
    listener.settimeout(4)
    listener.listen(4)
    return listener


def endpoint(listener):
    host, port, *_ = listener.getsockname()
    return f"[{host}]:{port}" if ":" in host else f"{host}:{port}"


def redirect(location, code=302):
    return f"HTTP/1.1 {code} Move\r\nLocation: {location}\r\nContent-Length: 0\r\n\r\n".encode()


@dataclass(frozen=True)
class Hop:
    listener: socket.socket
    reply: bytes
    method: str = "GET"
    marked: bool = False
    tls: bool = False
    fragment: bool = False


# Fixed synthetic markers. No external account, secret, cookie jar or credentials are used.
FIELDS = ("aUtHoRiZaTiOn", "Cookie", "X-Api-Key", "X-Extra", "X-Extra")
MARKERS = [f"fixture-{i}-public".encode() for i in range(len(FIELDS))]


def observe_request(peer, hop):
    header = b""
    while not header.endswith(b"\r\n\r\n"):
        chunk = peer.recv(4096)
        need(chunk and len(header) + len(chunk) <= 65536, "invalid request size")
        header += chunk
    start, *fields = header.split(b"\r\n")
    method, _, version = start.split(b" ")
    need(method.decode("ascii") == hop.method and version == b"HTTP/1.1", "wrong method or version")
    got = [line for line in fields if line.lower().startswith(tuple(k.lower().encode() + b":" for k in FIELDS))]
    if hop.marked:
        need(got == [k.encode() + b": " + v for k,v in zip(FIELDS, MARKERS)], "original fields missing")
    else:
        need(not got and not any(v in header for v in MARKERS), "field escaped its original authority")
    need(b"proxy-authorization:" not in header.lower(), "proxy field reached direct origin")
    if hop.fragment:
        for octet in hop.reply:
            peer.sendall(bytes([octet]))
    else:
        peer.sendall(hop.reply)


def exchange(command, tls, name, server, path, flags, hops, status, body):
    ctx, cert = tls
    actual, failures = [], []

    def worker():
        try:
            for hop in hops:
                peer, _ = hop.listener.accept()
                with peer:
                    peer.settimeout(4)
                    if hop.tls:
                        with ctx.wrap_socket(peer, server_side=True) as wrapped:
                            observe_request(wrapped, hop)
                    else:
                        observe_request(peer, hop)
                actual.append(dict(method=hop.method, tls=hop.tls, custom_fields=len(FIELDS) if hop.marked else 0,
                                   reply_digest=digest(hop.reply), fragmented_writes=hop.fragment))
        except Exception as error:
            failures.append(type(error).__name__)

    thread = threading.Thread(target=worker, daemon=True)
    thread.start()
    url = ("https" if hops and hops[0].tls else "http") + "://" + endpoint(server) + path
    try:
        result = subprocess.run([*command, "--cacert", cert, *flags, url], stdin=subprocess.DEVNULL,
                                capture_output=True, timeout=8)
    finally:
        thread.join(5)
    need(not failures and not thread.is_alive() and len(actual) == len(hops), (name, failures))
    for listener in {server, *(h.listener for h in hops)}:
        listener.setblocking(False)
        try:
            peer, _ = listener.accept()
        except BlockingIOError:
            continue
        else:
            peer.close()
            raise AssertionError((name, "unexpected extra connection"))
        finally:
            listener.settimeout(4)
    need(result.returncode == status and result.stdout == body,
         (name, "expected", status, len(body), "received", result.returncode, len(result.stdout)))
    return dict(name=name, observed=actual, status=result.returncode, output_digest=digest(result.stdout),
                expected=dict(status=status, output_digest=digest(body), requests=len(hops)))


def framing_cases(command, tls, server):
    for case in examples():
        hops = []
        method = case.method
        for code in case.redirects:
            hops.append(Hop(server, redirect("/next", code), method))
            if method == "POST" and code in (301, 302, 303):
                method = "GET"
        hops.append(Hop(server, case.header()+case.body, method, fragment=case.fragment))
        yield exchange(command, tls, case.name, server, "/", ["-L", "-X", case.method], hops,
                       case.status, case.expected)
    for name, wire, expected, status in raw_cases():
        yield exchange(command, tls, name, server, "/", [], [Hop(server, wire)], status, expected)


def routing_cases(command, tls, resources, a):
    b = listen(resources, "127.0.0.1")
    c = listen(resources, "127.0.0.2", a.getsockname()[1])
    ipv6 = listen(resources, "::1")
    flags = ["-L"]
    for key, value in zip(FIELDS, MARKERS):
        flags.extend(["-H", key + ": " + value.decode()])
    final = b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\nok"
    same = Hop(a, final, marked=True)
    for name, replies, status in [
        ("relative", [Hop(a, redirect("../again"), marked=True), same], 0),
        ("equivalent-port", [Hop(a, redirect(f"HTTP://127.0.0.1:0{a.getsockname()[1]}/next"), marked=True),
                             same], 0),
        ("port", [Hop(a, redirect(f"http://{endpoint(b)}/"), marked=True), Hop(b, final)], 0),
        ("host", [Hop(a, redirect(f"//{endpoint(c)}/"), marked=True), Hop(c, final)], 0),
        ("scheme", [Hop(a, redirect(f"https://{endpoint(a)}/"), marked=True), Hop(a, final, tls=True)], 0),
        ("downgrade", [Hop(a, redirect(f"http://{endpoint(a)}/"), marked=True, tls=True)], 66),
        ("return", [Hop(a, redirect(f"//{endpoint(b)}/"), marked=True),
                    Hop(b, redirect(f"//{endpoint(a)}/")), Hop(a, final)], 0),
        ("userinfo", [Hop(a, redirect(f"http://invalid@{endpoint(b)}/"), marked=True)], 66),
        ("ipv6", [Hop(ipv6, redirect(f"http://[0:0:0:0:0:0:0:1]:{ipv6.getsockname()[1]}/"), marked=True),
                  Hop(ipv6, final, marked=True)], 0),
    ]:
        yield exchange(command, tls, name, replies[0].listener, "/base/a", flags, replies,
                       status, b"ok" if not status else b"")
    for status, method in ((303, "GET"), (307, "POST")):
        first = Hop(a, redirect(f"//{endpoint(b)}/", status), "POST", True)
        yield exchange(command, tls, f"cross-post-{status}", a, "/", [*flags, "-X", "POST"],
                       [first, Hop(b, final, method)], 0, b"ok")
    yield exchange(command, tls, "proxy", a, "/", ["-H", "PrOxY-AuThOrIzAtIoN: fixture-public"], [], 2, b"")
    yield exchange(command, tls, "proxy-option", a, "/", ["--proxy", "invalid"], [], 2, b"")


def execute(work, path, arm):
    src = SOURCE.read_bytes().decode("ascii")
    laws = subject(path, src)
    (work / "lfetch.kn").write_text(src)
    (work / "src").mkdir()
    (work / "build").mkdir()
    shutil.copyfile(ROOT / "src/crc.inc", work / "src/crc.inc")
    # The shared builder compiles a separate helper image alongside the client.
    (work / "helpers.kn").write_text(src.split("task net {")[0] +
        "fn main(k,a,b) = if k==0 { charge(a,b) } else { next_hop(a,b) }\n")
    lean = Path(shutil.which("lean")).resolve()
    checker = lean.with_name("leanchecker")
    targets = ["x86_64"] + (["aarch64"] if arm else [])
    solver = ROOT / ".venv/bin/z3"
    tools = [KERN, lean, checker, solver if solver.exists() else Path("/usr/bin/z3")]
    tools.extend(Path(shutil.which(f)) for f in ("as", "ld", "openssl", "python3"))
    if arm:
        tools.append(CROSS)
        tools.extend(Path(shutil.which(f)) for f in ("clang", "ld.lld", "qemu-aarch64-static"))
    inputs = [SOURCE, MODEL, MODEL.with_suffix(".md"), Path(__file__).resolve(),
              ROOT / "tests/transfer.py", ROOT / "src/crc.inc"]
    inputs.extend(ROOT / f"native/net/{part}-{cpu}.s" for cpu in targets
                  for part in ("host", "transport", "output"))
    hashes = {str(f.relative_to(ROOT)): digest(f.read_bytes()) for f in inputs}
    tool_ids = {str(f): digest(f.read_bytes()) for f in tools}
    proofs = replay(work, src, lean, checker)
    print(len(proofs["theorems"]), "Lean theorems,", proofs["examples"], "byte fixtures,",
          proofs["refutations"], "negative checks")
    clients = {}
    with tempfile.TemporaryDirectory() as directory:
        tls = tls_material(Path(directory))
        for target in targets:
            runner, binary, _, deps = build(work, target, arm)
            command = [*runner, binary]
            with ExitStack() as resources:
                server = listen(resources, "127.0.0.1")
                framing = list(framing_cases(command, tls, server))
                routing = list(routing_cases(command, tls, resources, server))
            clients[target] = dict(runner=runner or ["native"], libraries=deps, options=["--io", "--net"],
                                   subject_artifact_digest=digest(binary.read_bytes()),
                                   framing=framing, routing=routing)
            print(target, "emulated" if runner else "native", len(framing), "framing cases,",
                  len(routing), "origin controls")
    for f in inputs:
        need(digest(f.read_bytes()) == hashes[str(f.relative_to(ROOT))], f)
    for f in tools:
        need(digest(f.read_bytes()) == tool_ids[str(f)], f)
    report = dict(purpose="public controls", hash="SHA-256", scoring=False, spec_digest=CONTRACT,
                  inputs=hashes, tools=tool_ids, proofs=proofs, clients=clients,
                  laws=laws, assumptions="proofs/Framing.md",
                  files={str(f.relative_to(work)): digest(f.read_bytes())
                         for f in sorted(work.rglob("*")) if f.is_file()})
    (work / "evidence.json").write_text(json.dumps(report, indent=2) + "\n")
    print("Public controls only. No acceptance or performance scoring.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--contract", type=Path,
                        default=ROOT / ".research/contracts/language_goal_v0_1/formal_laws.md")
    parser.add_argument("--out", type=Path, help="preserve evidence in a new directory")
    parser.add_argument("--arm-root", type=Path, help="also run on AArch64 with QEMU and this sysroot")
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
