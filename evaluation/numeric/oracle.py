"""Exact integer and binary floating reference. No candidate executable is called here."""

from fractions import Fraction


def integer(width, signed, op, a, b=0):
    """Checked arithmetic. Operations and responses are defined in README.md."""
    domain = 1 << width
    lo = -domain // 2 if signed else 0
    if not (lo <= a < lo + domain and lo <= b < lo + domain):
        raise ValueError("input outside declared domain")
    if op == 1:
        result = a + b
    elif op == 2:
        result = a - b
    elif op == 3:
        result = a * b
    elif op == 4:
        if b == 0:
            return "zero"
        magnitude = abs(a) // abs(b)
        result = -magnitude if (a < 0) != (b < 0) else magnitude
    elif op in (5, 6):
        if not 0 <= b < width:
            return "shift"
        result = a << b if op == 5 else a >> b
    elif op == 7:
        target_lo = 0 if signed else -domain // 2
        return a if target_lo <= a < target_lo + domain else "cast"
    else:
        raise ValueError("unknown integer operation")
    return result if lo <= result < lo + domain else "overflow"


def clock(old_wall, wall, start, now, timeout):
    if min(start, now, timeout) < 0 or now < start:
        return "clock"
    return 2 * (wall < old_wall) + (now >= start + timeout)


def sensor(a, b, c, x):
    if any(not -(1 << 31) <= n < (1 << 31) for n in (a, b, c, x)):
        return -1
    center = sorted((a, b, c))[1]
    deviation = sorted(abs(n - center) for n in (a, b, c))[1]
    return int(abs(x - center) > 3 * deviation)


def power(e):
    return Fraction(1 << e, 1) if e >= 0 else Fraction(1, 1 << -e)


class Binary:
    """An exact rational operation followed by one round to nearest, ties to even."""

    def __init__(self, bits):
        self.bits = bits
        self.p, self.bias = {32: (23, 127), 64: (52, 1023)}[bits]
        self.sign = 1 << (bits - 1)
        self.unit = 1 << self.p
        self.inf = (2 * self.bias + 1) * self.unit
        self.nan = self.inf + self.unit // 2

    def finite(self, bits):
        magnitude = bits & (self.sign - 1)
        if not 0 <= bits < 2 * self.sign or magnitude >= self.inf:
            raise ValueError("expected finite encoding")
        exponent, fraction = divmod(magnitude, self.unit)
        coefficient = fraction + (self.unit if exponent else 0)
        value = coefficient * power(max(exponent, 1) - self.bias - self.p)
        return -value if bits & self.sign else value

    def encode(self, exact, negative_zero=False):
        if exact == 0:
            return self.sign if negative_zero else 0
        sign = self.sign if exact < 0 else 0
        value = abs(Fraction(exact))
        e = value.numerator.bit_length() - value.denominator.bit_length()
        if value < power(e):
            e -= 1
        e = max(e, 1 - self.bias)
        scaled = value / power(e - self.p)
        q, r = divmod(scaled.numerator, scaled.denominator)
        if 2 * r > scaled.denominator or (2 * r == scaled.denominator and q % 2):
            q += 1
        if q == 2 * self.unit:
            q //= 2
            e += 1
        if e > self.bias:
            return sign | self.inf
        if q < self.unit:
            return sign | q
        return sign | ((e + self.bias) * self.unit + q - self.unit)

    def operation(self, op, a, b):
        if op not in ("add", "mul", "div"):
            raise ValueError("unknown floating operation")
        if any(not 0 <= n < 2 * self.sign for n in (a, b)):
            raise ValueError("encoding outside format")
        x, y = a & (self.sign - 1), b & (self.sign - 1)
        sign = (a ^ b) & self.sign
        if max(x, y) > self.inf:
            return self.nan
        if op == "add":
            if x == self.inf and y == self.inf and sign:
                return self.nan
            if max(x, y) == self.inf:
                return a if x == self.inf else b
            return self.encode(self.finite(a) + self.finite(b), a == b == self.sign)
        if op == "mul":
            if max(x, y) == self.inf:
                return self.nan if min(x, y) == 0 else sign | self.inf
            return self.encode(self.finite(a) * self.finite(b), bool(sign))
        if x == y and x in (0, self.inf):
            return self.nan
        if x == self.inf or y == 0:
            return sign | self.inf
        if y == self.inf:
            return sign
        return self.encode(self.finite(a) / self.finite(b), bool(sign))

    def evaluate(self, op, *args):
        if op == "seq":
            a, b, c = args
            return self.operation("add", self.operation("add", a, b), c)
        return self.operation(op, *args)
