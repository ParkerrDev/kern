"""Public, offline recheck controls. No cached verdict can satisfy a new run."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
LEAN = ROOT / "proofs/Recheck.lean"
LOCK = Path("packaging/kern.lock")
MANIFEST = Path("packaging/manifest")
SPEC = "34cc848bfa33cce2ec761c99fb9c6e7d93e0f80265d848fea8ad6fe86968e8c3"
SUBJECT = b"fn part(x) req x>=0 ens out==x = x\nfn main(x) = if x>=0 {part(x)} else {0}\n"
LAWS = b"law nonnegative(x) = main(x)>=0\nlaw identity(x) req x>=0 = main(x)==x\n"
IDENTITY = b"fn main(x)=x\nlaw identity(x)=main(x)==x\n"
SCRIPT = "43ec2581bad2b216b690b121df23b221426efeb636ca82c451cab7c5105ef66e"
STRICT = ["--strict", "--laws", "statement.kn"]
GOALS = ["consistency", "refute", "refute", "refute", "refute",
         "challenge", "consistency", "refute", "refute", "challenge"]
REVIEW = [
    ("src/expr.s", "", "", "ba54a496eb6a0ce1866ea11a333adc8e9e0b36e2679305dfb5d554a797590367"),
    ("src/arm.s", "", "", "1b9208d5ec9506344ee5d9968f6bdfb9bbda60d7399f642245d9e99c5d30e5b5"),
    ("src/native.s", "", "", "7e92036fa5db9c42b92e9dc1082daa47f71bd24bc8fcd56d3713a36a3637f075"),
    ("src/bindings.s", "", "", "bd4450d517f585b29d574b9df78dbaa202f1ad7e97d0fa3ec8c36a71cf75897f"),
    ("src/lex.s", "", "", "43e88d25d3d38a5b2e5150ae411810daf673fd9582d0aaf96b86529576f1ae0b"),
    ("src/task.s", "", "", "da38d1b47e878aee4051af355a1df9707596b3b97b15e095b76ce9992502e235"),
    ("src/order.s", "", "", "f541060b828a6c5d1b0573064496ade5b0969199cc7c4b93cdda5cc2737fd7c1"),
    ("src/verify.s", "", "", "da1e89a09286731431d1b3c3266f9a7ee53ea21d5bf07970bea9c73325dd1f24"),
    ("src/driver.s", "    # SMT inspection", "io_error:\n",
     "8d21510135947048268bfcebefb5d8d3539fb112ffdb2a0713bd73eb053255ac"),
    ("src/driver.s", "compile_file:\n", "# Compare the open source",
     "df78b62c5836b388fb945ffb92617abed0aeba011af6bf8252fce49cef48932f"),
    ("src/function.s", ".Llaw:\n", ".Lcertified:\n",
     "1379a54cfdf96449722a72ec493b55d869044db32af4d14c6eb7f3a085531620"),
    ("src/layout.s", "", "", "c74eeb9b1331834f7d8ff5140835d829511eeca8599f0ea70399abd2e00b4945"),
    ("src/match.s", "", "", "7314fdde751bc4741a13e7909afe6fe6705b4b5cd97ea34a94b2053dd98c730a"),
    ("src/session.s", "", "", "3abca243f4ad0694d12c6deb49daa531d9b2e8687b41e035aa6808fa019a1f8e"),
    ("src/assumptions.s", "", "", "48b6cc5543976d6b0d42e7da318fca89bd036b51e256736867efd3184db8f7da"),
    ("src/function.s", "", "", "ea0c14a0d67620ab0620bf4e128ce9de9cb0d7558be56992797cc6e8e7ffe969"),
    ("src/driver.s", "", "", "6528a87ca2bc90e6fa2dc27f6db9df255c8390712b7fc94b27ed9a871d5ff50c"),
    ("src/naturals.s", "", "", "e3a44f08f6facc6194fa71a547bb14ae596fcbd6f78140cbe346f8ff964bf115"),
    ("src/induction.s", "", "", "3feb466e01bd434a49109b2c2527c35b83dd6bee85dd442fc38c440afcc843e8"),
    ("src/sequences.s", "", "", "ca186238a95b4531f2fb535ac0f8797b95a7d58296c92d6764786b9ee7715d1d"),
    ("src/symbols.s", "", "", "86123df641509c6d9452f689fd615948b2ee5b29a925675082dc281023bb17ab"),
    ("src/kern.s", "", "", "47fb6f67385767da4242aefe796686337b4d7673fd0c42259cc8718e8aa02870"),
    ("src/challenge.s", "", "", "e4679b0f342e5d21d5acf07a6a068512b109b5099b83f894dd1974dfd6b685c6"),
    ("packaging/package.sh", "check_lock() {", "check_tools() {",
     "ec6bb0607c1c1b842c0ea4cbe244d101ef83831d8bdfa85b6a79df556bec8277"),
]


def digest(b):
    return sha256(b).hexdigest()


def need(ok, message):
    if not ok:
        raise AssertionError(message)


def run(wd, *args, status=0):
    env = dict(PATH=os.environ["PATH"], HOME=str(wd), LC_ALL="C", LEAN_PATH=str(wd))
    p = subprocess.run(args, cwd=wd, env=env, capture_output=True, timeout=90)
    need(p.returncode == status, (args, p.returncode, p.stdout[-800:], p.stderr[-800:]))
    return p


def sections(spec):
    data = spec.read_bytes()
    need(digest(data) == SPEC, "expected the original v0.1 formal_laws.md")
    result = {}
    for key in ("LAW-019", "LAW-020"):
        begin = data.index(b"### " + key.encode() + b" ")
        end = data.index(b"\n### LAW-" if key == "LAW-019" else b"\n## Secret output", begin)
        result[key] = dict(law_id=key, status="NOT_RUN", spec_digest=digest(data[begin:end]),
                           byte_span=[begin, end])
    return result


def reviewed(tree):
    receipts = []
    for name, left, right, expected in REVIEW:
        data = (tree / name).read_bytes()
        i = data.index(left.encode()) if left else 0
        j = data.index(right.encode(), i) if right else len(data)
        need(digest(data[i:j]) == expected, ("review changed verifier code", name))
        receipts.append(dict(source=name, span=[i, j], digest=expected))
    return receipts


def snapshot(tree, pin, solver):
    lock = (ROOT / LOCK).read_bytes()
    need(digest(lock) == pin, "unapproved package lock")
    names = []
    for line in lock.decode().splitlines()[:-1]:
        h, name = line.split("  ")
        need(re.fullmatch("[a-f0-9]{64}", h) and not Path(name).is_absolute()
             and ".." not in Path(name).parts and name not in names, name)
        data = (ROOT / name).read_bytes()
        need(digest(data) == h and not (ROOT / name).is_symlink(), ("lock mismatch", name))
        names.append(name)
        (tree / name).parent.mkdir(parents=True, exist_ok=True)
        (tree / name).write_bytes(data)
    (tree / LOCK).write_bytes(lock)
    shutil.copyfile(ROOT / "packaging/kern.lock.sha256", tree / "packaging/kern.lock.sha256")
    member, = [s.split() for s in (tree / MANIFEST).read_text().splitlines() if s.startswith("member ")]
    need(digest(solver.read_bytes()) == member[2], "provider differs from the locked member")
    return member[2]


def install(tree, private, work, pin, solver):
    provider_hash = snapshot(tree, pin, solver)
    review = reviewed(tree)
    run(ROOT, "make", "-f", "packaging/Makefile", "verify", "LOCK_SHA256=" + pin)
    prefix = private / "install"
    make = ["make", "-f", "packaging/Makefile", "LOCK_SHA256=" + pin]
    run(tree, *make, "install", "PREFIX=" + str(prefix))
    run(prefix, "sha256sum", "--check", "--strict", "--status", "share/kern/artifacts.sha256")
    for name in ("kern.lock", "kern.lock.sha256", "manifest", "artifacts.sha256", "tools"):
        shutil.copyfile(prefix / "share/kern" / name, work / name)
    real, recorder, probe = [private / kind for kind in ("real", "recorder", "probe")]
    for stage in (real, recorder, probe):
        (stage / ".venv/bin").mkdir(parents=True)
        for program in ("kern", "kern-cross"):
            shutil.copy(prefix / "bin" / program, stage / program)
    provider = real / ".venv/bin/z3"
    shutil.copyfile(solver, provider)
    provider.chmod(0o700)
    need(digest(provider.read_bytes()) == provider_hash, "provider snapshot changed")
    (work / "provider.sha256").write_text(f"{provider_hash}  .venv/bin/z3\n")
    run(real, "sha256sum", "-c", "--strict", "--status", work / "provider.sha256")
    monitor = recorder / ".venv/bin/z3"
    monitor.with_suffix(".locked").symlink_to(provider)
    monitor.write_text("#!/bin/sh\nset -eu\n"
                       "n=1\nif test -e request.1; then n=2; fi\n"
                       "test ! -e request.$n\n/bin/cat > request.$n\n"
                       '"$0.locked" "$@" < request.$n > reply.$n\n'
                       "/bin/cat reply.$n\n")
    monitor.chmod(0o700)
    injected = probe / ".venv/bin/z3"
    injected.write_text('#!/bin/sh\n/bin/cat response\nexit "$(/bin/cat code)"\n')
    injected.chmod(0o700)
    for program in ("kern", "kern-cross"):
        shutil.copyfile(real / program, work / program)
    failures = {}
    for name in ("src/expr.s", "src/native.s", "src/bindings.s", "src/lex.s", "src/task.s",
                 "src/verify.s", "src/order.s", "src/driver.s", "src/layout.s", "src/match.s", "src/session.s", "src/assumptions.s", "src/function.s",
                 "src/induction.s", "src/naturals.s", "src/sequences.s", "src/symbols.s", "src/kern.s", "src/challenge.s", "src/fold.s", "src/arm.s",
                 "native/aarch64/templates.s", "native/task/runtime.s", str(MANIFEST)):
        path = tree / name
        original = path.read_bytes()
        modified = original + b"\n" if name != str(MANIFEST) else original.replace(b"0.1.0", b"0.1.1", 1)
        try:
            path.write_bytes(modified)
            result = run(tree, *make, "verify", status=2)
            need(b"source digest mismatch" in result.stderr, name)
            failures[name] = dict(changed=digest(modified), diagnostic=result.stderr.decode())
        finally:
            path.write_bytes(original)
    changed = (tree / LOCK).read_bytes() + b"\n"
    (tree / LOCK).write_bytes(changed)
    (tree / "packaging/kern.lock.sha256").write_text(f"{digest(changed)}  {LOCK}\n")
    result = run(tree, *make, "verify", status=2)
    need(b"external lockfile digest mismatch" in result.stderr, "substituted lock")
    failures[str(LOCK)] = dict(changed=digest(changed), diagnostic=result.stderr.decode())
    for program in ("kern", "kern-cross"):
        path = prefix / "bin" / program
        original = path.read_bytes()
        path.write_bytes(original + b"\0")
        run(prefix, "sha256sum", "--check", "--strict", "--status", "share/kern/artifacts.sha256",
            status=1)
        path.write_bytes(original)
        failures[program] = dict(changed=digest(original+b"\0"), diagnostic="package receipt mismatch")
    # Pin checking is an external harness step. The shipped compiler trusts the provider.
    need(digest(injected.read_bytes()) != provider_hash, "test provider must fail the identity check")
    gated = run(probe, "sha256sum", "-c", "--strict", "--status", work / "provider.sha256", status=1)
    failures["provider"] = dict(changed=digest(injected.read_bytes()), diagnostic="pinned member mismatch",
                                exit=gated.returncode)
    return real, recorder, probe, dict(lock=pin, reviewed=review, package_rejections=failures,
        provider=provider_hash, provider_version=run(private, provider, "-version").stdout.decode(),
        observer=digest(monitor.read_bytes()), fault_provider=digest(injected.read_bytes()))


def load_region(file, keys, width):
    symbols = {}
    for line in run(file.parent, "nm", file).stdout.decode().splitlines():
        parts = line.split()
        if len(parts) == 3:
            symbols[parts[2]] = int(parts[0], 16)
    addresses = [symbols[k] for k in keys]
    raw = file.read_bytes()
    need(raw[:6] == b"\x7fELF\x02\x01" and struct.unpack_from("<HH", raw, 16) == (2, 62),
         "expected static x86-64 ELF")
    ph = struct.unpack_from("<Q", raw, 32)[0]
    size, count = struct.unpack_from("<HH", raw, 54)
    hits = []
    for i in range(count):
        kind, flags, offset, va, _, length = struct.unpack_from("<IIQQQQ", raw, ph + size*i)
        if kind == 1 and flags & 1 and va <= addresses[0] and addresses[0]+width <= va+length:
            hits.append(offset + addresses[0] - va)
    start, = hits
    region = raw[start:start+width]
    need(len(region) == width, "truncated executable region")
    return dict(subject_artifact_digest=digest(raw), digest=digest(region),
                file_span=[start,start+width], symbols=dict(zip(keys,addresses))), region


def image_region(file):
    keys = ("verify", "solve", "solver_error", "nqueries", "queries", "answer", "answer_end")
    return load_region(file, keys, 147)


def assembly_profile():
    text = (ROOT / "src/verify.s").read_text()
    def extract(pattern):
        values = re.findall(pattern, text, re.MULTILINE)
        need(len(values) == 1, (pattern, values))
        return int(values[0], 0)
    def operand(fragment, width):
        return list(extract(fragment).to_bytes(width, "little"))
    sat = operand(r"cmp dword ptr \[r12\],(0x[0-9a-f]+)\n    jne 1f", 4)
    unsat = operand(r"cmp dword ptr \[r12\],(0x[0-9a-f]+)\n    jne .Lunknown", 4)
    unsat += operand(r"cmp word ptr \[r12\+4\],(0x[0-9a-f]+)", 2)
    widths = [int(x) for x in re.findall(r"add r12,(\d+)", text)]
    offset = extract(r"cmp rax,\[r13\+(\d+)\]")
    stride = extract(r"add r13,(\d+)")
    maximum = extract(r"cmp r8,(\d+)")
    capacity = extract(r"mov edx,offset answer\+(\d+)")
    return [sat, unsat, *widths, offset, stride, maximum, capacity]


def row(seq):
    return "⟨" + ", ".join(map(str, seq)) + "⟩"


def provider_tests(probe, work):
    folder = work / "reply-controls"
    folder.mkdir()
    (folder / "verified.kn").write_bytes(IDENTITY)
    exact = b"unsat\nunsat\n"
    replies = [
        ("exact", exact, 0, None),
        ("empty", b"", 0, "E40"),
        ("partial", exact[:-1], 0, "E38"),
        ("missing", exact[:6], 0, "E38"),
        ("unknown", b"unknown\n", 0, "E38"),
        ("extra", exact + b"extra", 0, "E40"),
        ("omitted", exact[:1], 0, "E38"),
        ("additional", exact + b"sat\n", 0, "E40"),
        ("nul", exact + b"\0", 0, "E40"),
        ("nul-tail", exact + b"\0extra", 0, "E40"),
        ("interior", exact[:4] + b"\0" + exact[4:], 0, "E40"),
        ("status", exact, 1, "E40"),
        ("oversized", exact + b"x" * (1048576-len(exact)), 0, "E40"),
        ("forged-json", b'{"success":true}\n', 0, "E38"),
    ]
    receipts = []
    for name, reply, code, error in replies:
        (folder / "response").write_bytes(reply)
        (folder / "code").write_text(str(code))
        for compiler in ("kern", "kern-cross"):
            p = run(folder, probe / compiler, "check", "verified.kn", status=int(bool(error)))
            need(error.encode() in p.stderr if error else p.stderr == b"checked\n", (name,p.stderr))
            receipts.append(dict(name=name, compiler=compiler, response=digest(reply), length=len(reply),
                                 provider_exit=code, expected=error, exit=p.returncode, stderr=p.stderr.decode()))
    return receipts


def cases():
    yield "original", SUBJECT, LAWS, STRICT, None
    yield "identical", SUBJECT, LAWS, STRICT, None
    yield "comment", SUBJECT + b"# no semantic change\n", LAWS, STRICT, None
    yield "subject", SUBJECT.replace(b"{0}", b"{-1}"), LAWS, STRICT, "E34"
    yield "stronger", SUBJECT, LAWS.replace(b">=0\n", b">0\n"), STRICT, "E34"
    yield "assumption", SUBJECT, LAWS.replace(b"req x>=0", b"req x<0"), STRICT, "E34"
    yield "callee-pre", SUBJECT.replace(b"req x>=0", b"req x>0"), LAWS, STRICT, "E32"
    yield "callee-post", SUBJECT.replace(b"out==x", b"out==0"), LAWS, STRICT, "E33"
    yield "inconsistent", SUBJECT, LAWS.replace(b"req x>=0", b"req x<x"), STRICT, "E37"
    yield "weaker-valid", SUBJECT, LAWS.splitlines(keepends=True)[0], STRICT, None
    tautology = b"law weak(x) = main(x)==main(x)\n"
    yield "ordinary", SUBJECT, tautology, STRICT[1:], None
    yield "strict", SUBJECT, tautology, STRICT, "E52"
    yield "unsupported-policy", SUBJECT, LAWS, STRICT + ["--raw"], "E51"
    yield "disabled", SUBJECT, LAWS, STRICT + ["--no-solver"], "E47"
    yield "changed-implementation", SUBJECT.replace(b"{0}", b"{1}"), LAWS, STRICT, None
    yield "after-deletion", SUBJECT, LAWS, STRICT, None
    yield "arm", SUBJECT, LAWS, STRICT + ["--target", "aarch64"], None
    yield "host", SUBJECT, LAWS, STRICT + ["--target", "x86_64"], None


def trial(real, recorder, work):
    active = work / "live"
    active.mkdir()
    binary = active / "program"
    (active / ".cache").mkdir()
    observed = active / "observed"
    records = {}
    for name, subject, laws, flags, error in cases():
        folder = work / name
        folder.mkdir()
        for file, content in (("subject.kn",subject),("statement.kn",laws)):
            (active / file).write_bytes(content)
            (folder / file).write_bytes(content)
        if name == "identical":
            # A changed old output cannot become the next accepted executable.
            binary.write_bytes(binary.read_bytes() + b"damaged")
        if name == "after-deletion":
            binary.unlink()
        before = digest(binary.read_bytes()) if binary.exists() else None
        (active / "verdict.json").write_text('{"success":true,"statement":"stale"}\n')
        (active / ".cache/certificate").write_bytes(b"checked\n")
        (active / "statement.kn.smt2").write_bytes(b"(assert false)\n(check-sat)\n")
        (active / "kern.lock").write_bytes(b"unrelated local manifest\n")
        for child in ("request.1", "request.2", "reply.1", "reply.2"):
            (active / child).unlink(missing_ok=True)
        arguments = ["build","subject.kn",*flags,"-o"]
        for program, output in ((real / "kern-cross", binary), (recorder / "kern-cross", observed)):
            p = run(active, program, *arguments, output.name, status=int(bool(error)))
            if error:
                need(error.encode() in p.stderr and b"checked\n" not in p.stderr, (name,p.stderr))
            else:
                need(not p.stderr, (name,p.stderr))
            (folder / (program.parent.name + ".stderr")).write_bytes(p.stderr)
        after = digest(binary.read_bytes()) if binary.exists() else None
        if error:
            need(before == after, ("failed build replaced prior file", name))
        else:
            need(binary.read_bytes() == observed.read_bytes(), ("instrumentation changed image", name))
            machine = struct.unpack_from("<H", binary.read_bytes(), 18)[0]
            need(machine == (183 if name == "arm" else 62), name)
            shutil.copyfile(binary, folder / "program")
            if machine == 62:
                output = run(active, binary, "-1").stdout
                need(output == (b"1\n" if name == "changed-implementation" else b"0\n"), name)
        transcripts = []
        for index in (1, 2):
            req = active / f"request.{index}"
            if not req.exists():
                continue
            text = req.read_bytes()
            reply = (active / f"reply.{index}").read_bytes()
            (folder / f"request.{index}.smt2").write_bytes(text)
            (folder / f"reply.{index}").write_bytes(reply)
            transcripts.append(dict(script=digest(text), reply=digest(reply), queries=text.count(b"(check-sat)")))
        need(bool(transcripts) == (error not in {"E47","E51"}), (name,"fresh dispatch"))
        if name in ("original", "identical", "comment", "arm", "host", "after-deletion"):
            smt = run(active, real / "kern-cross", "smt", "subject.kn", *flags).stdout
            need(len(transcripts) == 1 and transcripts[0]["script"] == digest(smt) == SCRIPT, name)
            need(transcripts[0]["queries"] == len(GOALS), name)
            need((folder / "reply.1").read_bytes() == b"".join(
                b"unsat\n" if q=="refute" else b"sat\n" for q in GOALS), name)
        records[name] = dict(subject_implementation_digest=digest(subject), statement_digest=digest(laws),
                             flags=flags, prior_artifact=before, retained_file=after,
                             subject_artifact_digest=after if error is None else None, expected=error,
                             exit=p.returncode, invocations=transcripts)
    original = records["original"]["subject_artifact_digest"]
    for name in ("identical","comment","weaker-valid","after-deletion","host"):
        need(records[name]["subject_artifact_digest"] == original, ("unexpected image change",name))
    for name in ("changed-implementation","arm"):
        need(records[name]["subject_artifact_digest"] != original, ("wrong image",name))
    for unsupported in ("--cache","--certificate","--verdict"):
        failure = run(active,real / "kern","--json","check","subject.kn",*STRICT,unsupported,"verdict.json",status=1)
        need(b"E00" in failure.stderr, unsupported)
    for stale in ("verdict.json", ".cache/certificate", "statement.kn.smt2"):
        result = run(active, real / "kern", "--json", "check", "subject.kn", "--strict",
                     "--laws", stale, status=1)
        need(b'"level":"error"' in result.stderr, stale)
    return records


def replay(work, lean, checker):
    def compile_module(name):
        p = run(work, lean, "-j1", "-t0", "-DwarningAsError=true",
                "-o", name+".olean", name+".lean")
        (work / (name+".log")).write_bytes(p.stdout + p.stderr)
        rechecked = run(work, checker, "-v", name)
        replayed = rechecked.stdout + rechecked.stderr
        need(b"replaying " + name.encode() in replayed, replayed)
        (work / (name+".replay")).write_bytes(replayed)
        for used in re.findall(rb"depends on axioms: \[([^\]]*)\]", p.stdout):
            need(set(used.split(b", ")) <= {b"propext",b"Quot.sound"}, used)
        return p.stdout.decode()

    shutil.copyfile(LEAN, work / LEAN.name)
    log = compile_module("Recheck")
    names = re.findall(r"^theorem (\w+)", LEAN.read_text(), re.M)
    for name in names:
        need(f"'Recheck.{name}'" in log, name)
    header = ["import Recheck", "open Recheck"]
    actual = assembly_profile()
    source = [f"def extracted : Format := {row(actual)}",
              "theorem linked : extracted = profile := by rfl"]
    bad, regions = [], {}
    for i, program in enumerate(("kern","kern-cross")):
        region, data = image_region(work / program)
        regions[program] = region
        addresses = row(region["symbols"].values())
        lhs = f"verifier extracted {addresses}"
        source.append(f"theorem verified_region_{i} : {lhs} = {list(data)} := by rfl")
        for pos in (65, 127, 139):
            altered = bytearray(data)
            altered[pos] ^= 1
            bad.append(f"example : verifier profile {addresses} = {list(altered)} := by rfl")
    source.append("def tasks : List Obligation := [" + ", ".join("."+v for v in GOALS) + "]")
    reply = list((work / "original/reply.1").read_bytes())
    source.append(f"theorem original : parse extracted tasks {reply} = true := by rfl")
    source.append(f"theorem original_exact : {reply} = transcript tasks := "
                  "(exact_reply extracted linked tasks _).mp original")
    for name in ("law019","law020"):
        fields = LEAN.read_text().split(f"theorem {name} (f : Format) (linked : f = profile)")[1]
        statement = re.sub(r"\bf\b","extracted",fields.split(" := by")[0])
        args = "engine c prior r ok" if name == "law019" else "engine c prior old project changed"
        source.extend([f"theorem bound_{name}{statement} := {name} extracted linked {args}",
                       f"#print axioms bound_{name}"])
    source.extend("#check Recheck."+n for n in names)
    (work / "Linked.lean").write_text("\n".join(header+source)+"\n")
    compile_module("Linked")
    for altered in (reply+[0],reply[:-1],reply+[0,97],reply[::-1],list(b"unknown\n")):
        bad.append(f"example : parse profile [{', '.join('.'+v for v in GOALS)}] {altered} = true := by rfl")
    (work / "Rejected.lean").write_text("\n".join(header+bad)+"\n")
    result = run(work, lean, "-j1", "-t0", "Rejected.lean", status=1)
    errors = result.stdout + result.stderr
    (work / "Rejected.log").write_bytes(errors)
    lines = {int(n) for n in re.findall(rb"Rejected.lean:(\d+):\d+: error", errors)}
    need(lines == set(range(3,3+len(bad))), lines)
    return dict(theorems=names, regions=regions, refutations=len(bad), extracted=actual,
                lean=run(work,lean,"--version").stdout.decode(), checker=str(checker),
                statements="Linked.log", axioms=log, certificates={name: digest((work/name).read_bytes())
                for name in ("Recheck.olean","Linked.olean")})


def execute(work, spec, pin, solver):
    laws = sections(spec)
    lock_hash = pin or digest((ROOT / LOCK).read_bytes())
    lean = Path(shutil.which("lean")).resolve()
    checker = lean.with_name("leanchecker")
    tools = [lean, checker, Path("/bin/sh"), Path("/bin/cat"), Path(shutil.which("nm"))]
    inputs = [Path(__file__).resolve(), LEAN, LEAN.with_suffix(".md"), ROOT / LOCK, ROOT / MANIFEST]
    sources = {str(path.relative_to(ROOT)):digest(path.read_bytes()) for path in inputs}
    with tempfile.TemporaryDirectory() as temp:
        private = Path(temp)
        real, recorder, probe, package = install(private / "tree",private,work,lock_hash,solver)
        checks = trial(real,recorder,work)
        replies = provider_tests(probe,work)
        need(digest((real/".venv/bin/z3").read_bytes())==package["provider"], "provider changed")
    proofs = replay(work,lean,checker)
    for path in inputs:
        need(digest(path.read_bytes()) == sources[str(path.relative_to(ROOT))], path)
    report = dict(purpose="public recheck controls",scoring=False,hash="SHA-256",laws=laws,
                  spec_digest=SPEC,inputs=sources,external_pin=bool(pin),package=package,
                  cases=checks,provider_faults=replies,proofs=proofs,assumptions="proofs/Recheck.md",
                  tools={str(f):digest(f.read_bytes()) for f in tools},
                  files={str(f.relative_to(work)):digest(f.read_bytes())
                         for f in sorted(work.rglob("*")) if f.is_file()})
    (work / "evidence.json").write_text(json.dumps(report,indent=2)+"\n")
    print(len(proofs["theorems"]), "Lean theorems, two verifier regions,",
          proofs["refutations"], "rejected proof controls")
    print(len(checks), "build pairs,",len(replies),"protocol controls,",
          len(package["package_rejections"]),"package mutations")
    print("Public development evidence only. No cache, performance or acceptance score.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--contract",type=Path,
                        default=ROOT/".research/contracts/language_goal_v0_1/formal_laws.md")
    parser.add_argument("--lock-sha256",help="independent SHA-256 pin for the current package lock")
    parser.add_argument("--solver",type=Path,default=ROOT/".venv/bin/z3",help="locked Z3 member")
    parser.add_argument("--out",type=Path,help="retain evidence in a new directory")
    args = parser.parse_args()
    if args.out:
        args.out.mkdir(parents=True)
        execute(args.out.resolve(),args.contract,args.lock_sha256,args.solver)
    else:
        with tempfile.TemporaryDirectory() as tmp:
            execute(Path(tmp),args.contract,args.lock_sha256,args.solver)


if __name__ == "__main__":
    main()
