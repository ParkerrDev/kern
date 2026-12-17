"""Independently check KPM1 word functions against a separate Metal specification."""
import argparse
import hashlib
import json
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

if __package__:
    from . import arithmetic_replay, desktop_bridge
    from .module_replay import (LIMIT, MASK, MAX_BYTES, MAX_DEPTH, MAX_LINUX_BYTES, CPUS, OPS, X86,
                                Operands, Reader, envelope, linux_frame, require, signed)
    from .lean_replay import replay
else:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from tools import desktop_bridge
    import arithmetic_replay
    from module_replay import (LIMIT, MASK, MAX_BYTES, MAX_DEPTH, MAX_LINUX_BYTES, CPUS, OPS, X86,
                               Operands, Reader, envelope, linux_frame, require, signed)
    from lean_replay import replay


@dataclass(frozen=True)
class Term:
    op: str
    args: tuple
    depth: int = 1

    def contains(self, ops):
        return self.op in ops or (self.op not in ("arg", "lit") and
                                  any(t.contains(ops) for t in self.args))

    def lean(self, *, fields=False):
        if self.op in ("arg", "lit"):
            return f"(.{self.op} {self.args[0]})"
        prefix = "bin ." if fields and len(self.args) == 2 else ""
        return f"(.{prefix}{self.op} " + " ".join(t.lean(fields=fields) for t in self.args) + ")"

    def eval(self, values):
        if self.op == "arg":
            return values[self.args[0]]
        if self.op == "lit":
            return self.args[0]
        a = self.args[0].eval(values)
        if self.op == "bnot":
            return a ^ MASK
        b = self.args[1].eval(values)
        if self.op == "add":
            require(not (a & b), "field addition could carry")
            return (a + b) & MASK
        if self.op == "sub":
            require(not (~a & b), "field subtraction could borrow")
            return (a - b) & MASK
        return {"band": a & b, "bor": a | b, "bxor": a ^ b}[self.op]


def node(op, *args):
    depth = 1 + max(t.depth for t in args)
    require(depth <= MAX_DEPTH, "word expression too deep")
    return Term(op, args, depth)


class Specification(Reader):
    def __init__(self, source):
        super().__init__(source)
        self.take(b"out")
        self.take(b"==")
        self.rule = self.expression(1)
        require(self.pos == len(self.source), "extra specification input")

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


class Body(Operands):
    """Reconstruct an expression from register loads and the LIFO evaluation stack."""

    def operand(self):
        if self.layout is X86:
            if self.eat(bytes.fromhex("488b85")):
                return Term("arg", (self.load(self.number(4)),))
            return Term("lit", (self.x86_literal(),))
        inst = self.number(4)
        if inst & 0xffe0001f == 0xd2800002:
            require(self.eat(bytes.fromhex("a20f028b400040f9")), "expected a frame load")
            return Term("arg", (self.load(((inst >> 5) & 65535) * 8),))
        return Term("lit", (self.arm_literal(inst),))

    def decode(self):
        cpu = self.layout
        if cpu is X86 and self.arity == 1 and self.data == bytes.fromhex("488b442408c3"):
            return Term("arg", (0,))
        require(self.eat(cpu.enter), "unsupported function frame")
        table = arithmetic_replay.X86 if cpu is X86 else arithmetic_replay.ARM
        operations = {**cpu.operations,
                      **{k: v[1:] for k, v in table.items() if v in (".add", ".sub")}}
        stack = []
        term = None
        while self.pos < len(self.data):
            if term is None:
                term = self.operand()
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
                op = next((v for k, v in operations.items() if self.eat(k)), None)
                require(op and (swap == (op != "bnot")) and (not swap or stack),
                        f"unsupported word instruction sequence near byte {self.pos}")
                term = node(op, stack.pop(), term) if swap else node(op, term)
        raise ValueError("missing function return")


def decode(data, names):
    cpu, budget = envelope(data, names)
    body = Body(data[32:-8], cpu, len(names))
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


def uses_fields(modules):
    return any(t.contains(("add", "sub")) for _, _, t in modules)


def certificate(source, spec, modules):
    # No path, identifier or fragment of source is inserted as Lean code.
    n = len(spec.names)
    fields = uses_fields(modules)
    lines = [
        "import FieldReplay" if fields else "import WordStack",
        "open Kern.WordReplay Kern.WordProof",
        "set_option maxRecDepth 16384", "set_option maxHeartbeats 4000000",
        f"def source : Bytes := {list(source)}",
        f"def names : List Bytes := {[list(s) for s in spec.names]}",
        f"def rule : Term {n} := {spec.rule.lean()}",
    ]
    for i, (image, cpu, term) in enumerate(modules):
        arch = ".x86" if cpu == "x86_64" else ".arm"
        if fields:
            args = (f"{arch} image{i} source names (Kern.FieldReplay.project body{i}) rule "
                    f"(Kern.FieldReplay.instructions body{i} [])")
            lines += [
                f"def image{i} : Bytes := {list(image)}",
                f"def body{i} : Kern.FieldReplay.Expr {n} := {term.lean(fields=True)}",
                f"theorem checked{i} : CertifiedOps {args} := by",
                "  apply Kern.FieldReplay.certify",
                "  · decide +kernel",
                "  · decide +kernel",
                "  · decide +kernel",
                "  · decide +kernel",
                f"#print axioms checked{i}",
                f"theorem stack{i} : Slop.WordStack.SecuredOps {args} :=",
                f"  Slop.WordStack.certifyOps checked{i} (by decide +kernel) (by decide +kernel)",
                f"#print axioms stack{i}",
            ]
            continue
        lines += [
            f"def image{i} : Bytes := {list(image)}",
            f"def body{i} : Term {n} := {term.lean()}",
            f"theorem checked{i} : Certified {arch} image{i} source names body{i} rule := by",
            "  apply certify",
            "  · decide +kernel",
            "  · decide +kernel",
            "  · decide +kernel",
            f"#print axioms checked{i}",
            f"theorem stack{i} : Slop.WordStack.Secured {arch} image{i} source names body{i} rule :=",
            f"  Slop.WordStack.certifyStack checked{i} (by decide +kernel) (by decide +kernel)",
            f"#print axioms stack{i}",
        ]
    return "\n".join(lines) + "\n"


BITWISE_MODULES = ("WordProof", "WordReplay", "WordStack")
FIELD_MODULES = (*BITWISE_MODULES, "WordArithmetic", "FieldReplay")


def kernel(text, count, deps=BITWISE_MODULES, labels=("checked", "stack")):
    theorems = [f"{name}{i}" for i in range(count) for name in labels]
    replay(text, deps, theorems)


def digest(data):
    return hashlib.sha256(data).hexdigest()


ARITHMETIC_MODULES = (*BITWISE_MODULES, "Monitor", "ArithmeticReplay", "ArithmeticStack")
MAX_LINKED_BYTES = 4 << 20


def verify(source, images, target=None, output=None, *, linux_images=None, linked_images=None, system=None):
    require(len(source) <= MAX_BYTES and 1 <= len(images) <= 8, "invalid input size or module count")
    require((linked_images is None) == (system is None), "linked images require a desktop system")
    if linked_images is not None:
        require(linux_images is None and system in ("windows", "macos"), "invalid linked target")
        require(len(linked_images) == len(images), "expected one desktop image per module")
        require(all(len(image) <= MAX_LINKED_BYTES for image in linked_images), "oversized linked image")
    # Choose one model for the entire batch before attempting a proof.
    # A failed equivalence or failed kernel check never retries another model.
    try:
        spec = Specification(source)
        modules = [(data, *decode(data, spec.names)) for data in images]
        # Keep ordinary signed programs with no bitwise instructions on
        # the integer checker, even when their result is a single variable.
        if uses_fields(modules) and not spec.rule.contains(OPS.values()):
            require(any(t.contains(OPS.values()) for _, _, t in modules),
                    "use signed replay for plain arithmetic")
    except ValueError:
        spec = arithmetic_replay.Specification(source)
        modules = [(data, *arithmetic_replay.decode(data, spec.names)) for data in images]
    require(target is None or all(cpu == target for _, cpu, _ in modules), "wrong target CPU")
    frames = None
    if linux_images is not None:
        require(len(linux_images) == len(modules), "expected one Linux image per module")
        frames = [linux_frame(image, data, cpu) for image, (data, cpu, _) in
                  zip(linux_images, modules, strict=True)]
        if isinstance(spec, Specification) or not any(p.monitored for _, _, p in modules):
            require(all(frame == data[32:-8] for frame, (data, _, _) in
                        zip(frames, modules, strict=True)), "Linux frame differs from the checked module")
            frames = None
    labels = ("checked", "stack")
    if isinstance(spec, Specification):
        for i, (_, cpu, term) in enumerate(modules):
            model = witness(spec, term)
            if model is not None:
                raise Mismatch(i, cpu, model)
        text = certificate(source, spec, modules)
        deps = FIELD_MODULES if uses_fields(modules) else BITWISE_MODULES
    else:
        text = arithmetic_replay.certificate(source, spec, modules, frames)
        deps = ARITHMETIC_MODULES
        if frames is not None:
            labels += ("linux", "linuxStack")
    records = [{"cpu": cpu, "sha256": digest(image)} for image, cpu, _ in modules]
    if linked_images is not None:
        deps += ("DesktopBridge",)
        labels += ("linked",)
        text = "import DesktopBridge\n" + text
        for i, (image, (module, cpu, _)) in enumerate(zip(linked_images, modules, strict=True)):
            region = desktop_bridge.check(image, module, cpu, system)
            text += desktop_bridge.theorem(image, region, cpu, system, f"image{i}", "names.length", i)
            records[i].update(system=system, executable_sha256=digest(image), bridge_start=region.start,
                              bridge_end=region.end, module_start=region.payload)
    kernel(text, len(modules), deps, labels)
    if output is not None:
        with output.open("x", encoding="utf-8") as stream:
            stream.write(text)
    if linux_images is not None:
        for record, image in zip(records, linux_images, strict=True):
            record["linux_sha256"] = digest(image)
    return {"verified": True, "scope": "KPM1 word function", "spec_sha256": digest(source),
            "modules": records}


def read(path, limit=MAX_BYTES):
    with path.open("rb") as stream:
        return stream.read(limit + 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("modules", type=Path, nargs="+")
    parser.add_argument("--spec", type=Path, required=True)
    parser.add_argument("--target", choices=CPUS.values())
    hosts = parser.add_mutually_exclusive_group()
    hosts.add_argument("--linux-image", type=Path, action="append",
                       help="also check one direct Linux function per module, in module order")
    for system in ("macos", "windows"):
        hosts.add_argument(f"--{system}-image", type=Path, action="append",
                           help="also check one linked executable per module, in module order")
    parser.add_argument("--certificate", type=Path, help="write a new Lean proof file after checking")
    args = parser.parse_args()
    try:
        require(len(args.modules) <= 8, "expected at most eight modules")
        if args.linux_image:
            require(len(args.linux_image) == len(args.modules), "expected one Linux image per module")
        linked = args.macos_image or args.windows_image
        system = None
        if linked:
            require(len(linked) == len(args.modules), "expected one desktop image per module")
            system = "macos" if args.macos_image else "windows"
        report = verify(read(args.spec), [read(path) for path in args.modules],
                        args.target, args.certificate,
                        system=system, linked_images=[read(p, MAX_LINKED_BYTES) for p in linked] if linked else None,
                        linux_images=([read(p, MAX_LINUX_BYTES) for p in args.linux_image]
                                      if args.linux_image else None))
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
