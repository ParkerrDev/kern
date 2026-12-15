"""Executable checks for the streaming field utility against independent byte operations."""
import argparse
import collections
from pathlib import Path
import random
import subprocess

LIMIT = 16 * 1024 * 1024


def cases():
    rng = random.Random(9716)
    choices = [b"", b"0", b"00", b"A", b"\r", b"\x00", b"\xff", b"word here", b"xy", b"503",
               b"404", b"5000", b"5bc", b"5#5", b"9" * 63, b'""']
    rows = [[rng.choice(choices) for _ in range(rng.randrange(1, 10))] for _ in range(9200)]
    rows.append([b"last"])

    def lines(values):
        return b"".join(x + b"\n" for x in values)

    def field(row, i):
        return row[i - 1] if i <= len(row) else b""

    for sep in (b"\t", b",", b"|"):
        args = [] if sep == b"\t" else [b"-d", sep]
        payload = lines(sep.join(r) for r in rows)[:-1]
        for columns in ([1], [2], [1, 3], [4, 1, 4, 3, 4096], [4096], list(range(1, 65))):
            expected = lines(b":".join(field(r, i) for i in columns) for r in rows)
            yield [*args, "-o", ":", "pick", *map(str, columns)], payload, expected
        for k in [1, 2, 5]:
            counts = collections.Counter(field(row, k) for row in rows)
            expected = lines(key + sep + str(n).encode() for key, n in counts.items())
            yield [*args, "count", str(k)], payload, expected
        for k, word in ((1, b""), (2, b"404"), (4, b"\xff"), (2, b"\r")):
            expected = lines(sep.join(r) for r in rows if field(r, k) == word)
            yield [*args, "eq", str(k), word], payload, expected
        for pattern in [b"5##", b"?", b"?0#", b"word here", b""]:
            def match(word):
                return len(word) == len(pattern) and all(
                    (48 <= b <= 57 if p == 35 else p == 63 or p == b) for p, b in zip(pattern, word))
            expected = lines(sep.join(r) for r in rows if match(field(r, 2)))
            yield [*args, "like", "2", pattern], payload, expected
        for old, new in [(b"00", b"000"), (b"9", b""), (b"A", b"abc"), (b"xy", b"\xff")]:
            yield [*args, "sub", old, new], payload, payload.replace(old, new) + b"\n"

    # Include runs with the same key in different surroundings. Zero
    # bytes and collisions cannot merge keys or split the same key.
    keys = [b"key" + b"x" * n for n in range(128)] + [b"", b"\0", b"\0" * 8]
    fixtures = [key + b"\t" + bytes([65 + i]) for i in range(5) for key in keys]
    yield ["count", "1"], lines(fixtures), lines(key + b"\t5" for key in keys)
    names = [b"key" + str(i).encode() for i in range(16384)]
    yield ["count", "1"], lines(names + names[::-1]), lines(k + b"\t2" for k in names)
    yield ["count", "1"], b"foo\t0\n" + b"x" * 150000 + b"\t1\n", b"foo\t1\n" + b"x" * 150000 + b"\t1\n"
    for size in [0, 1, 65534, 65535, 65536, 65537, 131071, 131072, 131073, 350017]:
        a = b"x" * size
        raw = a + b"\t-20\n\t7\ny\t003"
        yield ["sum", "2"], raw, b"-10\n"
        yield ["pick", "2", "1"], raw, b"-20\t" + a + b"\n7\t\n003\ty\n"
        yield ["eq", "2", "-20"], raw, a + b"\t-20\n"
        yield ["sub", "x\t", "01234"], raw, raw.replace(b"x\t", b"01234") + b"\n"
    # A substring in a different column or row is only a candidate.
    yield ["eq", "2", "OK"], b"OK\tOK?\nOK\tOK\nOK\t\nno\tOK", b"OK\tOK\nno\tOK\n"
    yield ["eq", "1", "x\ty"], b"x\ty\n", b""
    yield ["eq", "2", "OK"], b"x" * 65533 + b"\tOK\n", b"x" * 65533 + b"\tOK\n"
    yield ["sub", "ab", "ba"], b"ababa\nbaba", b"babaa\nbbaa\n"
    yield ["sub", "XY", "YX"], b"Z" * 65535 + b"XY", b"Z" * 65535 + b"YX\n"
    yield ["sub", "aaaa", "X"], b"aa\naa\naaaaa", b"aa\naa\nXa\n"
    yield ["sub", "x", "X"], b"\n\n", b"\n\n"
    yield ["pick", "2", "1"], b"\na\t\n", b"\t\n\ta\n"
    yield ["pick", "4096"], b"\t" * 4095 + b"a", b"a\n"
    yield ["pick", "1"], b"", b""
    yield ["count", "1"], b"", b""
    yield ["sum", "1"], b"", b"0\n"
    yield ["sum", "1"], b"-9223372036854775808\n9223372036854775807", b"-1\n"
    for raw in (b"+1", b"-", b"2\r\n", b"1 ", b"\n", b"9223372036854775808", b"9223372036854775807\n1"):
        yield ["sum", "1"], raw, None
    yield ["sum", "3"], b"2\t3", None
    for args in ([], ["bad"], ["pick"], ["pick", "0"], ["pick", "4097"], ["pick", "x"],
                 ["pick", "-1"], ["pick", *(["1"] * 65)], ["-d", "", "count", "1"],
                 ["-d", "\n", "sum", "1"], ["-o", "xx", "pick", "1"], ["sum", "1", "2"],
                 ["eq", "1"], ["like", "1", "x\n"], ["sub", "", ""], ["sub", "a", "\n"]):
        yield args, b"", None


def large():
    raw = b"x" * LIMIT
    yield ["pick", "1"], raw, raw + b"\n"
    yield ["eq", "1", "q"], raw + b"\nq", b"q\n"
    yield ["eq", "1", "q"], raw + b"z\n", None
    yield ["sub", "y", "q"], raw + b"z", None
    yield ["sum", "2"], (b"x" * 4094 + b"\t1\n") * 9000, b"9000\n"
    yield ["count", "1"], b"".join(f"k{i}\n".encode() for i in range(16385)), None
    yield ["count", "1"], b"k" * (8 * 1024 * 1024 + 1), None


def check(command, samples):
    count = 0
    for args, raw, expected in samples:
        child = subprocess.run([*command, *args], input=raw, capture_output=True, timeout=24)
        if expected is None:
            ok = child.returncode == 2 and not child.stdout and child.stderr
        else:
            ok = child.returncode == 0 and not child.stderr and child.stdout == expected
        if not ok:
            raise AssertionError((args, len(raw), child.returncode, child.stderr[:160], child.stdout[:80],
                                  None if expected is None else expected[:80]))
        count += 1
    return count


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("binary", type=Path)
    cli.add_argument("--emulate", action="store_true")
    cli.add_argument("--large", action="store_true")
    args = cli.parse_args()
    command = (["qemu-aarch64-static"] if args.emulate else []) + [args.binary.resolve()]
    count = check(command, cases())
    if args.large:
        count += check(command, large())
    print(command[0], count, "streaming field checks passed")
