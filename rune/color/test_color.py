"""Replay rune-core color fixtures and compare with independent byte and rational oracles."""
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from random import Random

from rune.harness import programs

HERE = Path(__file__).resolve().parent
LIMITS = (-(1 << 63), (1 << 63) - 1)


def string_args(text):
    data = text.encode("utf-8")
    return len(data), *data[:9].ljust(9, b"!")


def hex_cases():
    for bad in (
        "", "#", "ff0000", "#12", "#1234", "#12345", "#1234567", "#123456789",
        "#ggg", "#+1+2+3", "#+1+2+3+4", "#é1", "#1é", "#€", "#é12", "#🦀",
        "#é1234", "#12é34", "#é123456", "#€€", "XABC", "#fff ", "#00\x00000",
    ):
        yield string_args(bad), -1
    for text, expected in (
        ("#f80", 0xFF8800FF), ("#F80", 0xFF8800FF), ("#ff8800", 0xFF8800FF),
        ("#FF8800", 0xFF8800FF), ("#000", 255), ("#fff", 0xFFFFFFFF),
        ("#ff880080", 0xFF880080), ("#00000000", 0), ("#ffffff00", 0xFFFFFF00),
        ("#80808080", 0x80808080), ("#123456cc", 0x123456CC), ("#3b63FBff", 0x3B63FBFF),
    ):
        yield string_args(text), expected
    for v in range(256):
        yield string_args(f"#{v:02x}{v:02x}{v:02x}"), int.from_bytes(bytes([v, v, v, 255]))
    valid = string_args("#aBcD54f0")
    for i in range(len(valid)):
        for invalid in LIMITS:
            yield (*valid[:i], invalid, *valid[i + 1:]), -1


def nearest(value):
    return int(value + Fraction(1, 2))


def mix(x, a, y, b, t):
    if t <= 0:
        return x, a
    if t >= 1000:
        return y, b
    u = Fraction(t, 1000)
    alpha = a + (b - a) * u
    if alpha <= Fraction(1, 1000):
        return 0, 0
    color = (x * a + (y * b - x * a) * u) / alpha
    return nearest(color), nearest(alpha)


def mix_cases():
    for args, expected in (
        ((1000, 1000, 0, 0, 500), (1000, 500)),
        ((1000, 500, 0, 1000, 500), (333, 750)),
        ((0, 500, 1000, 1000, 500), (667, 750)),
        ((1000, 0, 0, 0, 0), (1000, 0)),
        ((1000, 0, 0, 0, 1), (0, 0)),
        ((0, 0, 1000, 1, 1), (0, 0)),
        ((0, 0, 1000, 1, 2), (1000, 0)),
        ((0, 0, 1000, 1, 500), (1000, 1)),
        ((0, 1, 1, 1, 500), (1, 1)),
        ((0, 0, 999, 0, 1000), (999, 0)),
    ):
        for lane, value in enumerate(expected):
            yield (*args, lane), value
    rng = Random(0x52474241)
    for t in (*LIMITS, 0, 1, 499, 500, 501, 999, 1000):
        for _ in range(6):
            args = tuple(rng.randrange(1001) for _ in range(4)) + (t,)
            for lane, value in enumerate(mix(*args)):
                yield (*args, lane), value
    valid = (250, 300, 1000, 800, 500, 0)
    for i in (0, 1, 2, 3, 5):
        for invalid in (*LIMITS, -1, 2 if i == 5 else 1001):
            yield (*valid[:i], invalid, *valid[i + 1:]), -1


def test_srgb8():
    source = (HERE/"srgb8.kn").read_text().split("{", 1)[1].split("}", 1)[0]
    values = list(map(int, source.split()))
    assert len(values) == 256
    for byte, got in enumerate(values):
        c = Decimal(byte)/255
        linear = c / Decimal("12.92") if byte <= 10 else ((c+Decimal(".055"))/Decimal("1.055"))**Decimal("2.4")
        assert got == round(linear*100_000_000), byte
    print("256 inverse sRGB channels passed")


def test_color():
    for source, main, cases in (
        ("hex", None, list(hex_cases())),
        ("mix", b"fn main(x,a,y,b,t,i) = color_mix_premul(x,a,y,b,t,i)\n", list(mix_cases())),
    ):
        for program in programs(HERE / f"{source}.kn", main=main):
            program.check(source, cases)
            print(f"{program.arch} {source} passed {len(cases)} checks")


if __name__ == "__main__":
    test_srgb8()
    test_color()
