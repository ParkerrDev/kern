"""Independently check KPM1 word functions against a separate Kern specification."""
import argparse
import hashlib
import json
import os
import re
import struct
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIMIT = 1 << 63
MASK = 2 * LIMIT - 1
MAX_BYTES = 4096
MAX_DEPTH = 48
MAX_ARGS = 8
CPUS = {62: "x86_64", 183: "aarch64"}
OPS = {b"bit": "band", b"bor": "bor", b"bxor": "bxor", b"bnot": "bnot"}
RESERVED = set(b"""fn law never def raw req ens let prove if else true false asm bytes
fold in inv len keep watch both enum match out""".split())
IDENT = rb"[a-zA-Z_][a-zA-Z_0-9]*"
TOKEN = re.compile(rb"[ \t\r\n]*(" + IDENT + rb"|[0-9]+|==|[(),=-])")


def require(value, message):
    if not value:
        raise ValueError(message)


def signed(x):
    x &= MASK
    return x if x < LIMIT else x - 2 * LIMIT


@dataclass(frozen=True)
class Term:
    op: str
    args: tuple
    depth: int = 1

    def lean(self):
        if self.op in ("arg", "lit"):
            return f"(.{self.op} {self.args[0]})"
        return f"(.{self.op} " + " ".join(t.lean() for t in self.args) + ")"

    def eval(self, values):
        if self.op == "arg":
            return values[self.args[0]]
        if self.op == "lit":
            return self.args[0]
        a = self.args[0].eval(values)
        if self.op == "bnot":
            return a ^ MASK
        b = self.args[1].eval(values)
        return {"band": a & b, "bor": a | b, "bxor": a ^ b}[self.op]


def node(op, *args):
    depth = 1 + max(t.depth for t in args)
    require(depth <= MAX_DEPTH, "word expression too deep")
    return Term(op, args, depth)


class Specification:
    """Propose an expression. Lean separately checks its spelling against every source byte."""

    def __init__(self, source):
        self.source = source.rstrip(b" \t\r\n")
        self.pos = 0
        self.names = []
        self.take(b"spec")
        self.take(b"(")
        name = self.take()
        while name != b")":
            require(re.fullmatch(IDENT, name) and name not in RESERVED and name not in self.names,
                    "expected a distinct parameter name")
            self.names.append(name)
            require(len(self.names) <= MAX_ARGS, "too many parameters")
            delim = self.take()
            if delim == b")":
                break
            require(delim == b",", "expected a comma")
            name = self.take()
            require(name != b")", "trailing parameter comma")
        for token in (b"=", b"out", b"=="):
            self.take(token)
        self.rule = self.expression(1)
        require(self.pos == len(self.source), "extra specification input")

    def take(self, expected=None):
        match = TOKEN.match(self.source, self.pos)
        require(match and (expected is None or expected == match[1]),
                f"unexpected specification token at byte {self.pos}")
        self.pos = match.end()
        return match[1]

    def expression(self, depth):
        require(depth <= MAX_DEPTH, "specification too deep")
        token = self.take()
        if token in self.names:
            return Term("arg", (self.names.index(token),))
        if token == b"-" or token.isdigit():
            digits = self.take() if token == b"-" else token
            require(digits.isdigit() and len(digits) <= 19, "expected a decimal i64")
            value = int(digits) * (-1 if token == b"-" else 1)
            require(-LIMIT <= value < LIMIT and str(value).encode() == (
                b"-" + digits if token == b"-" else digits), "expected a canonical i64")
            return Term("lit", (value & MASK,))
        require(token in OPS, "expected a parameter, decimal i64 or word operation")
        self.take(b"(")
        args = [self.expression(depth+1)]
        if token != b"bnot":
            self.take(b",")
            args.append(self.expression(depth+1))
        self.take(b")")
        return node(OPS[token], *args)


@dataclass(frozen=True)
class Layout:
    enter: bytes
    leave: bytes
    save: bytes
    swap: bytes
    operations: dict


def layout(enter, leave, save, swap, operations):
    return Layout(*map(bytes.fromhex, (enter, leave, save, swap)),
                  {bytes.fromhex(k): op for k, op in zip(operations, OPS.values(), strict=True)})


X86 = layout("554889e54881ec00000000", "c9c3", "50", "4889c158",
             ("4821c8", "4809c8", "4831c8", "48f7d0"))
ARM = layout("9d7bbfa9 fd031caa 020080d2 9c0f02cb",
             "fc031daa 9d7bc1a8 c0035fd6", "808f1ff8", "e10300aa808740f8",
             ("0000018a", "000001aa", "000001ca", "e00320aa"))


class Body:
    """Reconstruct an expression from register loads and the LIFO evaluation stack."""

    def __init__(self, data, cpu, arity):
        self.data, self.pos, self.arity = data, 0, arity
        self.layout = X86 if cpu == "x86_64" else ARM
        self.saves = 0

    def eat(self, prefix):
        if not self.data.startswith(prefix, self.pos):
            return False
        self.pos += len(prefix)
        return True

    def number(self, size):
        end = self.pos + size
        require(end <= len(self.data), "incomplete operand")
        x = int.from_bytes(self.data[self.pos:end], "little")
        self.pos = end
        return x

    def load(self, offset):
        index = self.arity + 1 - offset // 8
        require(offset % 8 == 0 and 0 <= index < self.arity, "invalid argument displacement")
        return Term("arg", (index,))

    def x86(self):
        if self.eat(bytes.fromhex("488b85")):
            return self.load(self.number(4))
        if self.eat(bytes.fromhex("48c7c0")):
            value = self.number(4)
            return Term("lit", (value if value < 2**31 else value + 2**64 - 2**32,))
        require(self.eat(bytes.fromhex("48b8")), "expected a word load")
        return Term("lit", (self.number(8),))

    def arm(self):
        inst = self.number(4)
        if inst & 0xffe0001f == 0xd2800002:
            require(self.eat(bytes.fromhex("a20f028b400040f9")), "expected a frame load")
            return self.load(((inst >> 5) & 65535) * 8)
        require(inst & 0xffe0001f == 0xd2800000, "expected a wide move")
        value = (inst >> 5) & 65535
        for i in range(1, 4):
            word = int.from_bytes(self.data[self.pos:self.pos+4], "little")
            if word & 0xffe0001f != 0xf2800000 + (i << 21):
                break
            value |= ((self.number(4) >> 5) & 65535) << (16*i)
        return Term("lit", (value,))

    def decode(self):
        cpu = self.layout
        if cpu is X86 and self.arity == 1 and self.data == bytes.fromhex("488b442408c3"):
            return Term("arg", (0,))
        require(self.eat(cpu.enter), "unsupported function frame")
        stack = []
        term = None
        while self.pos < len(self.data):
            if term is None:
                term = self.x86() if cpu is X86 else self.arm()
            elif self.eat(cpu.leave):
                require(not stack and self.pos == len(self.data), "unbalanced frame or trailing bytes")
                return term
            elif self.eat(cpu.save):
                stack.append(term)
                require(len(stack) < MAX_DEPTH, "expression stack too deep")
                self.saves += 1
                term = None
            else:
                swap = self.eat(cpu.swap)
                op = next((v for k, v in cpu.operations.items() if self.eat(k)), None)
                require(op and (swap == (op != "bnot")) and (not swap or stack),
                        f"unsupported word instruction sequence near byte {self.pos}")
                term = node(op, stack.pop(), term) if swap else node(op, term)
        raise ValueError("missing function return")


def crc32c(data):
    state = 0xffffffff
    for b in data:
        state ^= b
        for _ in range(8):
            state = (state >> 1) ^ (0x82f63b78 if state & 1 else 0)
    return state ^ 0xffffffff


def decode(data, names):
    require(40 <= len(data) <= MAX_BYTES, "expected a complete KPM1 word module")
    magic, machine, arity, entry, length, budget = struct.unpack_from("<4sIIIQQ", data)
    require(magic == b"KPM1" and data[-8:-4] == b"KRN1" and length == len(data),
            "invalid KPM1 envelope")
    require(crc32c(data[:-4]) == int.from_bytes(data[-4:], "little"), "checksum mismatch")
    require(machine in CPUS and arity == len(names) and entry == 32, "unexpected CPU, arity or entry")
    cpu = CPUS[machine]
    body = Body(data[32:-8], cpu, arity)
    term = body.decode()
    require(budget == 336 + 8 * body.saves, "unexpected stack budget")
    return cpu, term


def witness(spec, term):
    for row in range(1 << len(spec.names)):
        values = [MASK if row >> i & 1 else 0 for i in range(len(spec.names))]
        got, expected = term.eval(values), spec.rule.eval(values)
        if got != expected:
            return {"inputs": dict(zip((n.decode() for n in spec.names), map(signed, values))),
                    "expected": signed(expected), "decoded": signed(got)}
    return None


class Mismatch(ValueError):
    def __init__(self, index, cpu, model):
        super().__init__(f"module {index} ({cpu}) contradicts the specification")
        self.model = model


def certificate(source, spec, modules):
    # No path, identifier or fragment of source is inserted as Lean code.
    n = len(spec.names)
    lines = [
        "import WordReplay", "open Kern.WordReplay Kern.WordProof",
        "set_option maxRecDepth 16384", "set_option maxHeartbeats 4000000",
        f"def source : Bytes := {list(source)}",
        f"def names : List Bytes := {[list(s) for s in spec.names]}",
        f"def rule : Term {n} := {spec.rule.lean()}",
    ]
    for i, (image, cpu, term) in enumerate(modules):
        arch = ".x86" if cpu == "x86_64" else ".arm"
        lines += [
            f"def image{i} : Bytes := {list(image)}",
            f"def body{i} : Term {n} := {term.lean()}",
            f"theorem checked{i} : Certified {arch} image{i} source names body{i} rule := by",
            "  apply certify",
            "  · decide +kernel",
            "  · decide +kernel",
            "  · decide +kernel",
            f"#print axioms checked{i}",
        ]
    return "\n".join(lines) + "\n"


def kernel(text, count):
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        for name in ("WordProof", "WordReplay"):
            (work / f"{name}.lean").write_bytes((ROOT / f"proofs/{name}.lean").read_bytes())
        (work / "Certificate.lean").write_text(text)
        for name in ("WordProof", "WordReplay", "Certificate"):
            cmd = ["lean", "-j1", "-t0", "-M2048", "-DwarningAsError=true", f"{name}.lean"]
            if name != "Certificate":
                cmd.extend(["-o", f"{name}.olean"])
            result = subprocess.run(cmd, cwd=work, env=dict(os.environ, LEAN_PATH=tmp),
                                    capture_output=True, text=True, timeout=60)
            require(result.returncode == 0, f"Lean rejected {name}: " +
                    (result.stderr + result.stdout)[:500])
        for i in range(count):
            line = f"'checked{i}' depends on axioms: [propext, Classical.choice, Quot.sound]"
            require(line in result.stdout.splitlines(), "missing kernel proof or unexpected axioms")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def verify(source, images, target=None, output=None):
    require(len(source) <= MAX_BYTES and 1 <= len(images) <= 8, "invalid input size or module count")
    spec = Specification(source)
    modules = []
    for i, image in enumerate(images):
        cpu, term = decode(image, spec.names)
        require(target is None or cpu == target, "wrong target CPU")
        model = witness(spec, term)
        if model is not None:
            raise Mismatch(i, cpu, model)
        modules.append((image, cpu, term))
    text = certificate(source, spec, modules)
    kernel(text, len(modules))
    if output is not None:
        with output.open("x", encoding="utf-8") as stream:
            stream.write(text)
    return {"verified": True, "scope": "KPM1 word function", "spec_sha256": digest(source),
            "modules": [{"cpu": cpu, "sha256": digest(image)} for image, cpu, _ in modules]}


def read(path):
    with path.open("rb") as stream:
        return stream.read(MAX_BYTES + 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("modules", type=Path, nargs="+")
    parser.add_argument("--spec", type=Path, required=True)
    parser.add_argument("--target", choices=CPUS.values())
    parser.add_argument("--certificate", type=Path, help="write a new Lean proof file after checking")
    args = parser.parse_args()
    try:
        require(len(args.modules) <= 8, "expected at most eight modules")
        report = verify(read(args.spec), [read(path) for path in args.modules],
                        args.target, args.certificate)
    except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
        report = {"verified": False, "error": str(exc)}
        if isinstance(exc, Mismatch):
            report["model"] = exc.model
        print(json.dumps(report), file=sys.stderr)
        return 1
    print(json.dumps(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
