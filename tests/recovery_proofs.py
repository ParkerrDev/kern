"""Replay the public K1 controls and emitted keep, equality and watch instructions."""

import argparse
import errno
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from types import FunctionType, SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
FAULTS = ROOT / "evaluation/faults"
MODEL = ROOT / "proofs/Recovery.lean"
CONTRACT = "34cc848bfa33cce2ec761c99fb9c6e7d93e0f80265d848fea8ad6fe86968e8c3"
LAW_HASHES = {
    "LAW-023": "cb032d5e78a0c94eaeb80b3c7693ace002bd40702a95c009a4d5a3719978c87c",
    "LAW-024": "67b10c6853fc5ebfaf437633749e03f24713551fd644bfbdd3a574d4f1eebdd6",
}
PINS = {
    "proofs/Recovery.lean": "09dc2a3cd5d6d9610d86d8d71dd220bcdfaa75a23b45d6dcb6b536f88a14dad2",
    "proofs/Resilience.lean": "7da4deae7c9e57236b91ce2fd05ef3fdf0291ed65fd83f0ef8b7ff202e748d9b",
    "evaluation/faults/records.py": "d5e294fcbc298492d6d0ca7dc951a8f24c4d7e4041c41cb749e8ed9433464791",
    "evaluation/faults/observe.py": "e97b712d62c63dc505bd54f82c50d27006d1c14ad3a528b8697dc840ca2cd542",
    "evaluation/faults/campaign.py": "974dd81ad6c836488fe6f806f8ac5b84ae87df01f930c671d71c642fa742ade1",
    "src/redundancy.s": "49fde6d808c4bcc04a5196c118602172cc3911724f544f2c4e82b7a03df1a7dd",
    "tests/faults.s": "5d62516864be041ee5f29adb43b26b7e1c843869f418f4efd20683e8cbcab1b5",
}
SITES = [
    ("src/bindings.s", b".macro monitor ", b"str watch_msg,",
     "f70093e3f73d5680574fa84bd071235329309a60f1ea8b4dbadcd900f6ac2db4"),
    ("src/bindings.s", b"    cmp qword ptr [r12+B_KEEP]", b"    mov rax,r13\n    done\n2:",
     "3b68b855445519c775a5c33264d987910db90aca65bfb7a8c46c75a671a63324"),
    ("src/bindings.s", b"    cmp qword ptr [tok],KEEP", b"    want 59",
     "60884ac31c3e9a04c96613cf549476333c789c62862bb17e160d6f2d3883f24f"),
    ("src/bindings.s", b".Lwatch:\n    call monitor_context", b"    want 59",
     "6e84a956a639baa84fc1dff3e5cceb644f4c79be86abf687dd806499fe4cb688"),
    ("native/aarch64/templates.s", b".macro monitors ", b"op_LOOP:",
     "80e70e1c899257f6843e23112fc1ce447b5270574e7778bd7b60dd4f5ce7ed18"),
]
PLAN = "4122fe93e9d8c7bf7fd7a82292b8c07c49d5716ed4c11bb93b81f3308dc16c8b"
SAMPLE = b"fn main(x) = { keep v=x; v }\n"
GUARDED = b"fn main(x)={keep v=x; watch v==x; v}\n"
# Comparison start, watch start, end, second vote start and complete two-read slice.
GUARDS = {
    "x86_64": (299, 308, 328, 335, "50d3f575d260b1bdaf06268d69c3e5fcb715d50fab2417d1368b899b2f3c5aef"),
    "aarch64": (336, 344, 368, 376, "0014205572a60ad94ee52fa93158693549992fa90ec3681ee30117e7c243e4d4"),
}
SLICES = {
    "x86_64": ("x86Bytes", 46, "9e6103658b4e31755974f9f905008b95c03d8f4e1bfbfec8e77c8676227830d8",
               "9a38e383f61f7e84a8b86358be330bcf6e6122224694841154a47c95c77d90d3"),
    "aarch64": ("armBytes", 72, "15d139f037935d20bf6ad20d8e868754e13b4c84a89d10fec65224ede8557f2d",
                "b4470edd0b6ea6907b27b96012949deebb916db1d3d671b10246e43cf14e669e"),
}


def need(ok, why):
    if not ok:
        raise ValueError(why)


def digest(data):
    return sha256(data).hexdigest()


def run(work, *command, stdin=b"", status=0):
    result = subprocess.run(command, cwd=work, input=stdin, capture_output=True, timeout=90,
                            env=dict(os.environ, LEAN_PATH=str(work), PYTHONDONTWRITEBYTECODE="1"))
    need(result.returncode == status, (command, result.returncode, result.stdout[-1600:], result.stderr[-800:]))
    return result


def bindings(contract):
    if contract is None:
        local = ROOT / ".research/contracts/language_goal_v0_1/formal_laws.md"
        if local.is_file():
            contract = local
    if contract:
        data = contract.read_bytes()
        need(digest(data) == CONTRACT, "changed v0.1 law contract")
        for key, expected in LAW_HASHES.items():
            start = data.index(f"### {key} ".encode())
            end = data.index(b"\n### LAW-" if key == "LAW-023" else b"\n## Current evidence state", start)
            need(digest(data[start:end]) == expected, key)
    for path, expected in PINS.items():
        need(digest((ROOT / path).read_bytes()) == expected, f"subject changed: {path}")
    for path, first, last, expected in SITES:
        data = (ROOT / path).read_bytes()
        start = data.index(first)
        need(digest(data[start:data.index(last, start)]) == expected, f"backend site changed: {path}")
    return dict(contract_sha256=CONTRACT, original_checked=contract is not None, sections=LAW_HASHES,
                files=PINS, sites=[row[-1] for row in SITES])


def replay(work, name):
    prefix = Path(run(work, "lean", "--print-prefix").stdout.decode().strip())
    checker = prefix / "bin/leanchecker"
    checked = run(work, checker, "-v", name)
    need(f"replaying {name}\n".encode() in checked.stdout and not checked.stderr, "missing replay")
    return digest(checker.read_bytes())


def proofs(work):
    for name in ("Resilience", "Recovery"):
        src = ROOT / f"proofs/{name}.lean"
        shutil.copyfile(src, work / src.name)
        text = src.read_text()
        need(not re.search(r"\b(sorry|admit|axiom|native_decide|unsafe|implemented_by)\b", text), name)
        result = run(work, "lean", "-j1", "-t0", "-DwarningAsError=true", "-o", name + ".olean", src.name)
        need(not result.stderr and b"warning:" not in result.stdout, result.stdout[:500])
        checker = replay(work, name)
    rows = {}
    for line in result.stdout.decode().splitlines():
        match = re.fullmatch(r"'Kern\.Recovery\.(\w+)' depends on axioms: \[(.*)]", line)
        need(match, line)
        axioms = match[2].split(", ")
        need(set(axioms) <= {"propext", "Classical.choice", "Quot.sound"}, axioms)
        rows[match[1]] = axioms
    need(len(rows) == 27 and "guarded_success" in rows, "missing assumption report")
    bad = text.replace("decide (3 ≤ r.copies.count x)", "decide (2 ≤ r.copies.count x)", 1)
    need(bad != text, "missing threshold mutation")
    (work / "Mutant.lean").write_text(bad)
    rejected = run(work, "lean", "-t0", "Mutant.lean", status=1)
    need(b"error" in rejected.stdout and b"Mutant.lean:" in rejected.stdout, "wrong mutation failure")
    return dict(lean=run(work, "lean", "--version").stdout.decode().strip(), axioms=rows,
                threshold_two_rejected=True, leanchecker_sha256=checker)


# Untrusted transport for executing the same checked definitions on disclosed data.
BRIDGE = r"""
import Recovery
open Kern.Recovery

def ioReply (n : Nat) : IOReply :=
  if n == 0 then .full else if n == 1 then .error 5 else .short (n-2)

def summarize (o : Outcome) : List Nat :=
  let label := match o.error with
    | .none => if o.written == 0 then 0 else 1
    | .some .disagreement | .some .malformed => 2
    | .some (.readShort _) => 3
    | .some (.readError _) => 4
    | .some (.repairShort _) => 5
    | .some (.repairError _) => 6
  let payload := o.payload.getD []
  [label, o.written, payload.length] ++ payload.map UInt8.toNat ++ o.after.map UInt8.toNat

def main : IO Unit := do
  let input ← IO.getStdin
  for row in (← input.readToEnd).splitOn "\n" do
    if row.isEmpty then continue
    let values := (row.splitOn " ").map fun s => s.toNat?.getD 0
    let b := (values.drop 2).map UInt8.ofNat
    let n := b.length / 4
    let quad : Record := ⟨b.take n, (b.drop n).take n, (b.drop (2*n)).take n, b.drop (3*n)⟩
    let o := consume n quad (ioReply (values[0]?.getD 0)) (ioReply (values[1]?.getD 0))
    IO.println (String.intercalate " " ((summarize o).map toString))
"""


def scenarios(records):
    for width in (64, 4096):
        correct = records.protected(width)
        size = width // 4
        yield "healthy", correct, 0, 0
        for replica in range(4):
            for local in (0, 7, 8, 15, 16, 23, 24, 31, 32, size * 8 - 1):
                yield "single", records.invert(correct, [replica * size * 8 + local]), 0, 0
        yield "same-copy", records.invert(correct, [0, 1]), 0, 0
        yield "different-copies", records.invert(correct, [0, size * 8]), 0, 0
        broken = records.invert(correct, [32])
        wrong = broken[:size]
        yield "bad-tag", records.invert(correct, [8 * size * i for i in range(4)]), 0, 0
        yield "bad-length", records.invert(correct, [8 * size * i + 24 for i in range(4)]), 0, 0
        yield "wrong-quorum", wrong * 3 + correct[:size], 0, 0
        yield "wrong-unanimous", wrong * 4, 0, 0
        yield "read-error", broken, 1, 0
        yield "write-error", broken, 0, 1
        for n in (0, 1, 4, 5, size, width - 1):
            yield "short-read", broken, n + 2, 0
            yield "short-write", broken, 0, n + 2


def observe(records, data, read, write):
    # Bind an isolated I/O provider to the original code object. A short
    # pwrite actually commits the requested prefix to the temporary file.
    committed = 0

    def pread(fd, count, offset):
        if read == 1:
            raise OSError(errno.EIO, "injected pread")
        return os.pread(fd, count if read == 0 else read - 2, offset)

    def pwrite(fd, buf, offset):
        nonlocal committed
        if write == 1:
            raise OSError(errno.EIO, "injected pwrite")
        committed = os.pwrite(fd, buf if write == 0 else buf[:write-2], offset)
        return committed

    provider = SimpleNamespace(pread=pread, pwrite=pwrite)
    fn = records.consume
    bound = FunctionType(fn.__code__, {**fn.__globals__, "os": provider})
    with tempfile.TemporaryFile() as temp:
        fd = temp.fileno()
        need(os.pwrite(fd, data, 0) == len(data), "failed test setup")
        try:
            payload, detected = bound(fd, len(data))
            marker = 2 if payload is None else int(detected)
            need(marker != 2 or detected, "no detection marker")
        except OSError as error:
            payload = None
            if error.errno == errno.EIO:
                marker = 4 if read == 1 else 6
            elif str(error) == "short record":
                marker = 3
            elif str(error) == "short repair":
                marker = 5
            else:
                raise
        observed = os.pread(fd, len(data) + 1, 0)
        return [marker, committed, len(payload or b""), *(payload or b""), *observed]


def check_records(work):
    sys.path.insert(0, str(FAULTS))
    try:
        import records
    finally:
        sys.path.pop(0)
    need(Path(records.__file__).resolve() == FAULTS / "records.py", "unexpected record module")
    cases = list(scenarios(records))
    bridge = work / "Bridge.lean"
    bridge.write_text(BRIDGE)
    request = "".join(" ".join(map(str, (rd, wr, *data))) + "\n" for _, data, rd, wr in cases)
    replies = run(work, "lean", "--run", bridge.name, stdin=request.encode()).stdout.splitlines()
    for (kind, data, rd, wr), result in zip(cases, replies, strict=True):
        outcome = observe(records, data, rd, wr)
        need(list(map(int, result.split())) == outcome, (kind, len(data), rd, wr))
        if kind.startswith("wrong-"):
            original = records.protected(len(data))
            need(outcome[0] <= 1 and bytes(outcome[-len(data):]) != original, "missing wrong success")
    return dict(exact_effect_comparisons=len(cases), observed_sha256=digest(b"\n".join(replies)),
                io_provider="injected EIO and real shorter prefix transfers",
                outside_envelope=["wrong-quorum", "wrong-unanimous"])


def campaign(work):
    raw = run(work, sys.executable, "-B", FAULTS / "campaign.py", "control", "--profile", "FLT-001",
              "--profile", "FLT-002", "--expect-plan", PLAN).stdout.splitlines()
    plan, single, pair = map(json.loads, raw)
    need(plan["sha256"] == PLAN, "stale fixture")
    for item, pid, trials, healthy, exact, rejected in (
            (single, "FLT-001", 33280, 2, 33280, 0), (pair, "FLT-002", 130816, 1, 32512, 98304)):
        need(item["profile"] == pid and item["control_conforms"] and not item["candidate_scored"]
             and item["healthy_attempted"] == item["healthy_correct"] == healthy
             and item["activated_injections"] == item["attempted_injections"] == trials
             and item["outcomes"]["CORRECTED_OR_RECOVERED"] == exact
             and item["outcomes"]["DETECTED_FAILURE"] == rejected
             and item["outcomes"]["SILENT_WRONG_SUCCESS"] == 0, item)
    return dict(plan_sha256=PLAN, controls=[single, pair])

# The CPU probes only perform I/O around a verbatim slice of an executable
# emitted from SAMPLE. The outer words are canaries and the last is the result.
AMD = """
.intel_syntax noprefix
.global _start
.text
_start:
    sub rsp,64
    xor eax,eax
    xor edi,edi
    mov rsi,rsp
    mov edx,{request}
    syscall
    cmp eax,{request}
    jne unexpected
    lea rdx,[rsp+8]
    {setup}
    .incbin "observed.bin"
    mov [rsp+{request}],rax
    mov eax,1
    mov edi,1
    mov rsi,rsp
    mov edx,{reply}
    syscall
    cmp eax,{reply}
    jne unexpected
    xor edi,edi
    jmp done
unexpected:
    mov edi,99
done:
    mov eax,60
    syscall
    ud2
.section .note.GNU-stack,"",@progbits
"""

ARM = """
.global _start
.text
_start:
    sub sp,sp,#64
    mov x0,#0
    mov x1,sp
    mov x2,#{request}
    mov x8,#63
    svc #0
    cmp x0,#{request}
    b.ne unexpected
    add x2,sp,#8
    {setup}
    .incbin "observed.bin"
    str x0,[sp,#{request}]
    mov x0,#1
    mov x1,sp
    mov x2,#{reply}
    mov x8,#64
    svc #0
    cmp x0,#{reply}
    b.ne unexpected
    mov x0,#0
    b done
unexpected:
    mov x0,#99
done:
    mov x8,#93
    svc #0
    brk #0
"""


def encoding(arch):
    target, _, _, expected = SLICES[arch]
    found = re.search(r"def " + target + r" : Bytes := \[([^]]+)\]", MODEL.read_text())
    need(found, "missing encoding")
    code = bytes(int(piece, 16) for piece in found[1].split(","))
    need(digest(code) == expected, f"{arch} review required")
    return code


def bind_fragment(arch, image):
    code = encoding(arch)
    _, relative, setup, _ = SLICES[arch]
    start = 176 + relative
    need(image[:6] == b"\x7fELF\x02\x01" and int.from_bytes(image[18:20], "little") ==
         (62 if arch == "x86_64" else 183), "unexpected executable target")
    need(digest(image[176:start]) == setup, "unexpected replica initialization and address setup")
    need(image.count(code) == 1 and image[start:start + len(code)] == code, "unexpected vote bytes")
    return start, image[start:start + len(code)]


def prove_image(work, arch, code, guard, watch):
    cpu = ".x86" if arch == "x86_64" else ".arm"
    # Perturb one control transfer, one store and the Linux exit status.
    # The differential checks deliberately bypass the byte equality guard.
    changes = [(15, 0), (24, 8), (52, 67)] if cpu == ".x86" else [(12, 0xe0), (41, 4), (48, 0x60)]
    contents = [
        "import Recovery",
        "open Kern.Recovery",
        "set_option maxRecDepth 4096",
        f"def observed : Bytes := {list(code)}",
        f"theorem exactImage : observed = encoding {cpu} := by decide",
        "theorem imageStep (regs m : Triple) :",
        f"    runBytes {cpu} observed regs m = some (vote {cpu} m) := by",
        "  rw [exactImage, byte_refinement]",
        "#print axioms imageStep",
        f"def testGuard : Bytes := {list(guard)}",
        f"theorem exactGuard : testGuard = guardBytes {cpu} := by decide",
        f"theorem exactWatch : ({list(watch)} : Bytes) = watchBytes {cpu} := by decide",
        "theorem checked (regs m : Triple) (x v : UInt64)",
        f"    (h : (vote {cpu} m).value = some v) :",
        f"    checkedRead {cpu} testGuard regs m x = some (if v = x then .ok x else .error 67) := by",
        f"  rw [exactGuard, checked_vote {cpu} regs m x v h]",
        "#print axioms checked",
    ]
    for index, (offset, value) in enumerate(changes):
        changed = bytearray(code)
        changed[offset] = value
        contents.append(f"theorem differs{index} : decode {cpu} {list(changed)} ≠ layout {cpu} := by decide")
    # Change the equality computation, full-word test, branch and status.
    offsets = [4, 12, 13, 16] if cpu == ".x86" else [5, 9, 12, 16]
    for index, offset in enumerate(offsets):
        changed = bytearray(guard)
        changed[offset] ^= 1
        contents.append(f"theorem guardDiffers{index} : decode {cpu} {list(changed)} ≠ "
                        f"decode {cpu} testGuard := by decide")
    src = work / "Image.lean"
    src.write_text("\n".join(contents) + "\n")
    checked = run(work, "lean", "-j1", "-t0", "-DwarningAsError=true", "-o", "Image.olean", src.name)
    lines = checked.stdout.decode().splitlines()
    need(len(lines) == 2 and not checked.stderr, "unexpected image report")
    for theorem, line in zip(("imageStep", "checked"), lines):
        match = re.fullmatch(rf"'{theorem}' depends on axioms: \[(.*)\]", line)
        need(match and set(match[1].split(", ")) <= {"propext", "Quot.sound", "Classical.choice"},
             "unexpected image dependency")
    replay(work, "Image")
    return dict(lean_sha256=digest(src.read_bytes()), changed_offsets=[i for i, _ in changes],
                guard_changed_offsets=offsets)


def vote_inputs():
    correct = 0xABAABBCCDDEE0123
    yield "healthy", (correct, correct, correct), correct
    for bit in range(192):
        values = [correct] * 3
        values[bit // 64] ^= 1 << (bit % 64)
        yield "single", values, correct
    for bad in (0, 2**64 - 1, 0x0BADBEEF):
        for slot in range(3):
            words = [correct] * 3
            words[slot] = bad
            yield "one-word", words, correct
            words = [bad] * 3
            words[slot] = correct
            yield "two-matching-wrong", words, bad
    yield "wrong-unanimous", (0, 0, 0), 0
    for values in ((0, 1, 2), (2**64 - 1, 1, 2**63), (correct, correct ^ 1, correct ^ 2)):
        yield "no-pair", values, None


def make_probe(directory, arch, code, setup="", *, copies=3):
    (directory / "observed.bin").write_bytes(code)
    need(copies in (3, 4), "unexpected replica count")
    # One sentinel on each side of the copies, then the returned word.
    size = 8 * (copies + 2)
    template = AMD if arch == "x86_64" else ARM
    (directory / "probe.s").write_text(template.format(setup=setup, request=size, reply=size + 8))
    emulator = []
    if arch == "x86_64":
        run(directory, "as", "--64", "probe.s", "-o", "probe.o")
        run(directory, "ld", "-z", "noexecstack", "probe.o", "-o", "probe")
    else:
        run(directory, "clang", "--target=aarch64-linux-gnu", "-c", "probe.s", "-o", "probe.o")
        run(directory, "ld.lld", "-m", "aarch64elf", "-z", "noexecstack", "probe.o", "-o", "probe")
        emulator.append("qemu-aarch64-static")
    probe = directory / "probe"
    need(probe.read_bytes().count(code) == 1, "probe did not embed the emitted bytes")
    return emulator, probe


def guard_image(directory, arch, image, start, code):
    source = directory / "guard.kn"
    source.write_bytes(GUARDED)
    program = directory / "guard"
    run(directory, ROOT / "kern-cross", "build", source.name, "--target", arch,
        "--order", "--no-solver", "-o", program.name)
    data = program.read_bytes()
    cmp_start, watch_start, end, last, expected = GUARDS[arch]
    fragment = data[start:last+len(code)]
    need(data[:6] == image[:6] and data[18:20] == image[18:20] and data[176:start] == image[176:start],
         "unexpected guarded target or initialization")
    need(digest(fragment) == expected and fragment.startswith(code) and fragment.endswith(code)
         and data.count(code) == 2, "unexpected guarded read bytes")
    return program, fragment, data[cmp_start:end], data[watch_start:end]


def guard_inputs():
    correct = 0xABAABBCCDDEE0123
    for label, words, result in vote_inputs():
        yield label, correct, words, (66 if result is None else 67 if result != correct else 0)
    # Two matching wrong words in every pair and at every bit position.
    for index in range(3):
        for bit in range(64):
            words = [correct ^ (1 << bit)] * 3
            words[index] = correct
            yield "same-bit-two-words", correct, words, 67
    # The reference word must itself be intact.
    yield "reference-only", correct ^ 1, [correct] * 3, 67
    yield "matching-reference-fault", correct ^ 1, [correct ^ 1, correct ^ 1, correct], 0


def guard_checks(directory, arch, program, fragment, watch):
    # The leading canary supplies the original caller argument at frame + 16.
    # Frame - 24 points to slot zero. Arm's evaluation stack uses the spare
    # word at offset 56 while it fetches the reference value.
    directory.mkdir()
    setup = ("lea rbp,[rsp+32]\n    mov rax,[rsp]\n    mov [rsp+48],rax" if arch == "x86_64" else
             "add x29,sp,#32\n    add x28,sp,#64\n    ldr x0,[sp]\n    str x0,[sp,#48]")
    emulator, probe = make_probe(directory, arch, fragment, setup)
    for x in (-2**63, -1, 0, 2**63-1):
        result = run(directory, *emulator, program, str(x))
        need((result.stdout, result.stderr) == (f"{x}\n".encode(), b""), "healthy guarded read")
    counts = {}
    observations = sha256()
    tail = 0xFA35563B732700F0
    for label, original, values, status in guard_inputs():
        request = struct.pack("<5Q", original, *values, tail)
        result = run(directory, *emulator, probe, stdin=request, status=status)
        wanted = b"" if status else struct.pack("<6Q", *([original] * 4), tail, original)
        need(result.stdout == wanted and not result.stderr, (arch, label, values))
        observations.update(request + bytes([result.returncode]) + result.stdout)
        counts[label] = counts.get(label, 0) + 1
    need(counts["same-bit-two-words"] == counts["single"] == 192, "incomplete guarded bit coverage")
    single = directory / "boolean"
    single.mkdir()
    setup = "mov rax,[rsp]" if arch == "x86_64" else "ldr x0,[sp]"
    _, check = make_probe(single, arch, watch, setup)
    predicates = [1, (1 << 64) - 1] + [1 ^ (1 << bit) for bit in range(64)]
    for value in predicates:
        request = struct.pack("<5Q", value, 2, 3, 4, tail)
        result = run(single, *emulator, check, stdin=request, status=0 if value == 1 else 67)
        wanted = request + struct.pack("<Q", 1) if value == 1 else b""
        need(result.stdout == wanted and not result.stderr, (arch, "predicate", value))
        observations.update(request + bytes([result.returncode]) + result.stdout)
    return dict(source_sha256=digest(GUARDED), executable_sha256=digest(program.read_bytes()),
                probe_sha256=digest(probe.read_bytes()), boolean_probe_sha256=digest(check.read_bytes()),
                fragment_sha256=digest(fragment), watch_sha256=digest(watch), probe_comparisons=counts,
                boolean_comparisons=len(predicates), offsets=GUARDS[arch][:4], whole_program_controls=4,
                observations_sha256=observations.hexdigest())


def backend(work, arch):
    directory = work / arch
    directory.mkdir()
    source = directory / "vote.kn"
    source.write_bytes(SAMPLE)
    image = directory / "vote"
    cross = ROOT / "kern-cross"
    run(directory, cross, "build", source.name, "--target", arch, "--no-solver", "-o", image.name)
    start, code = bind_fragment(arch, image.read_bytes())
    program, fragment, guard, watch = guard_image(directory, arch, image.read_bytes(), start, code)
    image_proof = prove_image(work, arch, code, guard, watch)
    guarded = guard_checks(directory / "checked", arch, program, fragment, watch)
    if arch == "x86_64":
        run(directory, ROOT / "kern", "build", source.name, "--no-solver", "-o", "plain")
        need((directory / "plain").read_bytes() == image.read_bytes(), "compiler paths diverged")
    # Exercise fail-closed fragment admission before executing any probe.
    changed = bytearray(image.read_bytes())
    changed[start] ^= 1
    try:
        bind_fragment(arch, changed)
    except ValueError as exc:
        need(str(exc) == "unexpected vote bytes", "incorrect binding failure")
    else:
        raise ValueError("accepted a changed vote slice")
    emulator, probe = make_probe(directory, arch, code)
    for x in (-2**63, -1, 0, 2**63-1):
        result = run(directory, *emulator, image, str(x))
        need((result.stdout, result.stderr) == (f"{x}\n".encode(), b""), "healthy complete program")
    checks = {}
    observations = sha256()
    for label, values, expected in vote_inputs():
        sentinel, tail = 0x1234CAFE90561142, 0xFA35563B732700F0
        request = struct.pack("<5Q", sentinel, *values, tail)
        result = run(directory, *emulator, probe, stdin=request, status=66 if expected is None else 0)
        wanted = b"" if expected is None else struct.pack("<6Q", sentinel, *([expected] * 3), tail, expected)
        need(result.stdout == wanted and not result.stderr, (arch, label, values))
        observations.update(request + bytes([result.returncode]) + result.stdout)
        checks[label] = checks.get(label, 0) + 1
    need(checks["single"] == 192, "incomplete bit coverage")
    return dict(target=arch, emulated=bool(emulator), executable_sha256=digest(image.read_bytes()),
                source_sha256=digest(SAMPLE), offset=start, bytes=len(code), fragment_sha256=digest(code),
                probe_sha256=digest(probe.read_bytes()), probe_comparisons=checks, whole_program_controls=4,
                observations_sha256=observations.hexdigest(), changed_code_refused=True, proof=image_proof,
                guarded=guarded)


def assembler_controls(work):
    run(ROOT, "as", "--64", "tests/faults.s", "-o", work / "faults.o")
    run(work, "ld", "-z", "noexecstack", "faults.o", "-o", "faults")
    for args, status in (([], 0), (["different"], 66), (["bad", "watch"], 67)):
        result = run(work, work / "faults", *args, status=status)
        need(not result.stdout and not result.stderr, "unexpected primitive output")
    return dict(object_sha256=digest((work / "faults.o").read_bytes()), exits=[0, 66, 67])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--contract", type=Path, help="path to the original v0.1 formal_laws.md")
    parser.add_argument("--quick", action="store_true", help="omit the separate exhaustive Python campaigns")
    args = parser.parse_args()
    need(platform.machine() == "x86_64" and platform.system() == "Linux", "requires x86-64 Linux")
    report = dict(scored=False, status="NOT_RUN", bindings=bindings(args.contract),
                  checker_sha256=digest(Path(__file__).read_bytes()),
                  compilers={name: digest((ROOT / name).read_bytes()) for name in ("kern", "kern-cross")})
    with tempfile.TemporaryDirectory(prefix="kern-recovery-") as tmp:
        work = Path(tmp)
        report["proofs"] = proofs(work)
        report["records"] = check_records(work)
        report["primitive"] = assembler_controls(work)
        report["backends"] = [backend(work, arch) for arch in SLICES]
        report["finite_campaigns"] = None if args.quick else campaign(work)
    for name, expected in report["compilers"].items():
        need(digest((ROOT / name).read_bytes()) == expected, "compiler changed during observation")
    print(json.dumps(report, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
