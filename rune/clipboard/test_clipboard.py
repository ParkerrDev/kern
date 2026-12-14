"""Exercise plain Rune clipboard plans against UTF-8 text and editor fixtures."""

import sys
from itertools import pairwise
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from rune.harness import programs

MAX = 2**63 - 1


def builds(name, args):
    source = "copy" if name == "copy" else "paste"
    wrapper = f"\nfn main({args}) = clip_{name}({args})\n"
    return programs(HERE / f"{source}.kn", laws=HERE / f"{name}.laws.kn", main=wrapper.encode())


def select(program, text, selections, cut):
    data = bytearray(text.encode())
    copied = bytearray()
    removed = []
    for a, b in sorted(selections, key=min):
        args = (cut, 0, 0, len(copied), a, b)
        end, start, width = (program.value(*args, field) for field in range(3))
        if start == len(copied) + 1:
            copied.append(10)
        if start != len(copied):
            raise AssertionError((program.arch, args, start))
        left, right = sorted((a, b))
        copied.extend(data[left:right])
        if end != len(copied) or width < 0:
            raise AssertionError((program.arch, args, end, width))
        removed.append((left, left + width))
    for start, stop in reversed(removed):
        del data[start:stop]
    return copied.decode(), data.decode()


def check_copy(program):
    fixtures = (
        ("foo bar foo baz foo", [(0, 3), (8, 11), (16, 19)], "foo\nfoo\nfoo", " bar  baz "),
        ("one! bar two! baz three!", [(0, 3), (9, 12)], "one\ntwo", "! bar ! baz three!"),
        ("a🙂béc", [(8, 6), (5, 1)], "🙂\né", "abc"),
        ("a b c d e", [(8, 8), (2, 3), (4, 4), (6, 7), (0, 0)], "b\nd", "a  c  e"),
        ("abc", [(1, 1)], "", "abc"),
    )
    for text, ranges, joined, remaining in fixtures:
        for cut in (0, 1):
            actual = select(program, text, ranges, cut)
            if actual != (joined, remaining if cut else text):
                raise AssertionError((program.arch, text, cut, actual))
    for field in range(3):
        program.check("clip_copy", [
            ((0, 1, 0, 0, 0, 1, field), (1, 0, 0)[field]),
            ((1, 1, 0, 0, 0, 1, field), -1),
            ((0, 0, 1, 0, 0, 1, field), -1),
            ((1, 0, 1, 0, 0, 1, field), -1),
            ((1, 0, 0, 0, MAX, 0, field), (MAX, 0, MAX)[field]),
            ((1, 0, 0, MAX, 0, 0, field), (MAX, MAX, 0)[field]),
            ((1, 0, 0, MAX - 1, 0, 1, field), -2),
            ((1, 0, 0, MAX - 2, 0, 1, field), (MAX, MAX - 1, 1)[field]),
        ])


def paste(clean, route, text, single, secure, carets):
    scalars = [*map(ord, text), -1]
    normalized = []
    for ch, following in pairwise(scalars):
        result = clean.value(single, secure, ch, following)
        if result != -1:
            normalized.append(chr(result))
    breaks = normalized.count("\n")
    line = 0
    outputs = [""] * carets
    for ch in normalized:
        target = route.value(ord(ch), breaks, line, carets, secure)
        if target == -1:
            outputs = [output + ch for output in outputs]
        elif 0 <= target < carets:
            outputs[target] += ch
        elif target != -3:
            raise AssertionError((route.arch, ch, target))
        line += int(ch == "\n")
    return outputs


def check_paste(clean, route):
    fixtures = (
        ("one\ntwo\nthree", 0, 0, ["one", "two", "three"]),
        ("!", 0, 0, ["!", "!", "!"]),
        ("a\nb\nc", 0, 0, ["a\nb\nc", "a\nb\nc"]),
        ("a\tb\r\nc\u2028d", 1, 0, ["a\tbcd"]),
        ("a\tb\r\nc\u2028d", 1, 1, ["a\tbcd"]),
        ("a\tb\r\nc\u2028d", 0, 0, ["a\tb\nc\u2028d"]),
        ("\r\n🙂\n", 0, 0, ["", "🙂", ""]),
        ("a\r\r\n\r", 0, 1, ["a\n\n\n"]),
        ("a\r\r\n\r", 0, 0, ["a\r", "\r"]),
        ("\u2029é\r\n", 1, 0, ["é", "é"]),
        ("\0\n\U0010ffff", 0, 0, ["\0", "\U0010ffff"]),
        ("", 0, 0, ["", ""]),
    )
    for text, single, secure, expected in fixtures:
        actual = paste(clean, route, text, single, secure, len(expected))
        if actual != expected:
            raise AssertionError((route.arch, text, single, secure, expected, actual))
    for ch in (-2, 0xD800, 0xDFFF, 0x110000, MAX):
        clean.check("clip_clean", [((0, 0, ch, -1), -2), ((0, 1, 13, ch), -2)])
    route.check("clip_route", [
        ((97, 1, 0, 2, 1), -2),
        ((97, 0, 1, 2, 0), -2),
        ((10, 1, 1, 2, 0), -2),
        ((97, 1, 1, 0, 0), -2),
        ((97, MAX - 1, MAX - 1, MAX, 0), MAX - 1),
        ((97, MAX, MAX, MAX, 0), -1),
    ])


def test_clipboard():
    for program in builds("copy", "x,r,s,n,a,b,k"):
        check_copy(program)
        print(f"{program.arch} passed clipboard copy and cut checks")
    for clean, route in zip(builds("clean", "s,p,c,n"), builds("route", "c,b,i,n,s"), strict=True):
        check_paste(clean, route)
        print(f"{route.arch} passed clipboard paste checks")


if __name__ == "__main__":
    test_clipboard()
