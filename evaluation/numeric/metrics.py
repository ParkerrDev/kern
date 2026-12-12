"""Raw floating diagnostics for supplied external replies only."""

import re

from .oracle import Binary


def exact_final(binary, op, args):
    """Unrounded final value when both final operands and the result are finite."""
    if op == "seq":
        a, b, c = args
        return exact_final(binary, "add", [binary.operation("add", a, b), c])
    try:
        x, y = (binary.finite(n) for n in args)
    except ValueError:
        return None
    if op == "add":
        return x + y
    if op == "mul":
        return x * y
    if op == "div":
        return x / y if y else None
    raise ValueError(op)


def rank(binary, n):
    # Collapse the signed zeros for distance, never for bitwise equality.
    return binary.sign - n if n & binary.sign else n


def floating(fixture, response):
    raw = []
    special = dict(matched=0, total=0)
    requests = fixture.request.splitlines()
    replies = response.splitlines()
    if len(replies) != len(requests):
        return dict(unavailable="wrong floating reply count")
    for row, nominal, actual in zip(requests, fixture.expected.splitlines(), replies, strict=True):
        size, op, *inputs = row.split()
        binary = Binary(int(size))
        if len(actual) != binary.bits // 4 or not re.fullmatch(b"[0-9a-f]+", actual):
            return dict(unavailable="malformed floating reply")
        args = [int(s, 16) for s in inputs]
        want, got = int(nominal, 16), int(actual, 16)
        if any(not binary.unit <= (n & (binary.sign - 1)) < binary.inf for n in (*args, want)):
            special["total"] += 1
            special["matched"] += int(got == want)
        exact = exact_final(binary, op.decode(), args)
        absolute = relative = ulp = None
        if (got & (binary.sign - 1)) < binary.inf:
            if exact is not None:
                absolute = abs(binary.finite(got) - exact)
                relative = str(absolute / abs(exact)) if exact else None
                absolute = str(absolute)
            if (want & (binary.sign - 1)) < binary.inf:
                ulp = abs(rank(binary, want) - rank(binary, got))
        raw.append(dict(absolute=absolute, relative=relative, ulp=ulp, same_bits=got == want))
    return dict(rows=raw, special=special)
