"""KGP1, a reversible encoding of a bounded pure Kern program."""

from dataclasses import dataclass
import re
import struct


MAGIC = b"KGP1"
LIMIT = 1_000_000
MAX_LENGTH = 24
# Index is the on-disk opcode. A literal consumes nine bits without reading a register.
ARITY = (1, 0, 2, 2, 2, 2, 2, 2, 1, 1, 2, 2, 3, 1, 2, 1)
FORMS = (
    "{a}", "{k}", "clamp({a}+{b},-1000000,1000000)", "clamp({a}-{b},-1000000,1000000)",
    "clamp({a}*{b},-1000000,1000000)", "if {b}==0 {{ 0 }} else {{ {a}/{b} }}",
    "min({a},{b})", "max({a},{b})", "max({a},-{a})", "-{a}", "int({a}>{b})",
    "int({a}=={b})", "if {a}!=0 {{ {b} }} else {{ {c} }}",
    "min({a}*{a},1000000)", "if {b}==0 {{ 0 }} else {{ {a}%{b} }}",
    "clamp({a},-1,1)",
)


def fields(token):
    return token >> 12, token >> 9 & 7, token >> 6 & 7, token >> 3 & 7, token & 7


def live_inputs(tokens):
    live = {0}
    for token in reversed(tokens):
        if type(token) is not int or not 0 <= token <= 65535:
            raise ValueError("token outside u16")
        op, dst, *regs = fields(token)
        n = ARITY[op]
        if n and any(regs[n:]):
            raise ValueError("nonzero unused operand")
        if dst not in live:
            raise ValueError("unreachable instruction")
        live.remove(dst)
        live.update(regs[:n])
    return sorted(live)


@dataclass(frozen=True)
class Program:
    inputs: int
    tokens: tuple

    def __post_init__(self):
        if type(self.inputs) is not int or not 1 <= self.inputs <= 8:
            raise ValueError("expected 1 to 8 inputs")
        if len(self.tokens) > MAX_LENGTH:
            raise ValueError("program exceeds 24 instructions")
        live_inputs(self.tokens)

    def binary(self):
        n = len(self.tokens)
        return MAGIC + struct.pack(f"<BB{n}H", self.inputs, n, *self.tokens)

    @classmethod
    def unpack(cls, data):
        if len(data) < 6 or data[:4] != MAGIC:
            raise ValueError("expected KGP1 header")
        width, n = data[4:6]
        if len(data) != 6 + n * 2:
            raise ValueError("wrong KGP1 length")
        return cls(width, struct.unpack_from(f"<{n}H", data, 6))

    def source(self):
        args = [f"x{i}" for i in range(self.inputs)]
        valid = " && ".join(f"-{LIMIT}<={x}<={LIMIT}" for x in args)
        lines = [f"fn main({','.join(args)}) =", f"  if {valid} {{"]
        regs = [f"r{i}" for i in range(8)]
        for i in live_inputs(self.tokens):
            lines.append(f"    let r{i} = {args[i % self.inputs]};")
        for i, token in enumerate(self.tokens):
            op, dst, a, b, c = fields(token)
            expr = FORMS[op].format(a=regs[a], b=regs[b], c=regs[c], k=(token & 511)-256)
            regs[dst] = f"r{dst}_{i}"
            lines.append(f"    let {regs[dst]} = {expr};")
        return "\n".join([*lines, f"    {regs[0]}", "  } else { 0 }", ""])

    @classmethod
    def parse(cls, text):
        """Infer opcode and operands, then check the entire source including data flow."""
        match = re.match(r"fn main\(([^()\n]+)\) =", text)
        if not match:
            raise ValueError("expected canonical KGP1 Kern source")
        tokens = []
        for dst, expr in re.findall(r"    let r([0-7])_\d+ = ([^;\n]+);", text):
            tokens.append(parse_expression(int(dst), expr))
        result = cls(len(match[1].split(",")), tuple(tokens))
        if text != result.source():
            raise ValueError("source differs from canonical KGP1 form")
        return result


def parse_expression(dst, expr):
    if re.fullmatch(r"-?[0-9]+", expr):
        k = int(expr)
        if not -256 <= k <= 255:
            raise ValueError("literal outside KGP1 range")
        return 4096 + 512*dst + k + 256
    # Infer repeated references as well as distinct ones. Division tests b first.
    refs = re.findall(r"r[0-7](?:_\d+)?", expr)
    for op, form in enumerate(FORMS):
        n = ARITY[op]
        if not n or len(refs) < n:
            continue
        names = refs[:n] + ["r0"] * (3-n)
        if op in (5, 14):
            names[0], names[1] = names[1], names[0]
        if expr == form.format(a=names[0], b=names[1], c=names[2]):
            a, b, c = (int(name[1]) for name in names)
            return op*4096 + dst*512 + a*64 + b*8 + c
    raise ValueError("unrecognized KGP1 expression")
