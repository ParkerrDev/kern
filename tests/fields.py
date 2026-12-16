"""Executable checks for the streaming field utility against independent byte operations."""
import argparse
import collections
from decimal import Decimal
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


def printed(x):
    return (str(int(x)) if x.is_integer() and abs(x) < 2**63 else format(x, ".6g")).encode()


def summaries():
    import statistics
    rng = random.Random(1392)
    rows = [(rng.choice((b"", b"k", b"longer", b"0", b"key-000", b"\x00")),
             rng.randint(-80000, 80000), rng.randint(-3000, 4000)) for _ in range(7793)]
    raw = b"\n".join(b"%s\t%d\t%d" % row for row in rows)
    keys, x, y = zip(*rows, strict=True)
    yield ["sums", "3", "2", "3"], raw, b"%d\t%d\t%d\n" % (sum(y), sum(x), sum(y))
    yield ["sumgt", "3", "2", "10"], raw, b"%d\n" % sum(b for _, a, b in rows if a > 10)
    yield ["-o", ":", "pad", "6", "1", "2", "4"], raw, b"".join(
        b"%6s:%6d:      \n" % (key, a) for key, a, _ in rows)
    yield ["above", "3", "-2.003", "2", "37"], raw, b"".join(
        b"%s\t%d\t%d\n" % row for row in rows if row[2] >= -2 and row[1] > 37)
    yield ["above", "1", "-0.000000001"], b"-1\n-0.000000001\n0\n00.50\n1", b"0\n00.50\n1\n"
    yield ["freq"], b"\t\nA\tB\tA\nB\t\t\nC", b"A\t2\nB\t2\nC\t1\n"
    yield ["mean", "1", "3"], raw, b"".join(
        key + b"\t" + printed(sum(b for k, _, b in rows if k == key)/keys.count(key)) + b"\n"
        for key in dict.fromkeys(keys))
    weighted = sum((a+max(a,b))/2000 for k,a,b in rows if k == b"k")
    yield ["blend", "2", "2", "3", "2000", "1", "k"], raw, printed(weighted) + b"\n"
    lengths = list(map(lambda n: len(str(n)), x))
    head = b"field\tsum\tmin\tmax\tmin_length\tmax_length\tmean\tstddev\n"
    nums = b"x\t%d\t%d\t%d\t%d\t%d\t%s\t%s\n" % (
        sum(x), min(x), max(x), min(lengths), max(lengths), printed(sum(x)/len(x)), printed(statistics.stdev(x)))
    names = b"name\tNA\t\x00-\tlonger\t2\t7\tNA\tNA\n"
    text = b"".join(b"%s\t%d\n" % (k.ljust(2, b"-"), a) for k, a, _ in rows)
    yield ["stats", "2", "1"], b"name\tx\n"+text, head+nums+names
    # Round ties to even, propagate a decimal carry, and exercise both exponent cutoffs.
    for a, b in [(246913, 2), (246915, 2), (1999999, 2), (1, 10000), (1, 10001),
                 (-1, 10**18), (0, 17), (-777777777771, 3), (99999999, 7)]:
        yield ["blend", "1", "2", "2", str(b), "3", "x"], b"%d\t0\tx" % a, printed(a/b)+b"\n"
    yield ["freq"], b"x"*70000+b"\t" + b"x"*70000, b"x"*70000+b"\t2\n"
    yield ["sums", "1", "2"], b"", b"0\t0\n"
    numbers = ["-999999999", "-0.5", "-0.000000001", "-0", "0", "00", "1", "09",
               "-000000000", "000000001.000000001", "999999999", "999999999.999999999"]
    for cutoff in numbers:
        lines = "".join(n+"\n" for n in numbers if Decimal(n) > Decimal(cutoff))
        yield ["above", "1", cutoff], "\n".join(numbers).encode(), lines.encode()
    for bad in [b"-0.", b"+1", b"1-", b"0000000000", b"-0000000000", b"1\x00", b"-.", b".."]:
        yield ["above", "1", "0"], bad+b"\n", None
    for val in [b"--1", b"-", b".5", b"-0.-1", b"4.", b"0.1234567890", b"9999999999", b""]:
        yield ["above", "1", "0"], val + b"\n", None
    for args in (["sums"], ["sumgt", "3"], ["freq", "3"], ["above", "3"], ["blend", "1", "2", "3", "0", "1", "k"],
                 ["mean", "1"], ["pad", "0", "1"], ["pad", "3"], ["above", "1", "1e4"]):
        yield args, b"", None
    yield ["mean", "1", "2"], b"k\t9223372036854775807\nk\t1", None
    yield ["sums", "1", "2"], b"9", None
    yield ["stats", "2", "1"], b"key\tn\na\t1", None
    yield ["stats", "1", "2"], b"n\tk\n1\t" + b"v"*65537 + b"\n0\ta", None


    for a,b in ((1,2), (2,4), (3,5), (2,2), (5,1)):
        data = b"1\t2\t-1\t3\t4\n4\t6\t8\t3\t-1"
        yield ["sums", str(a), str(b)], data, b"%d\t%d\n" % tuple(
            sum(int(row.split(b"\t")[i-1]) for row in data.splitlines()) for i in (a,b))
        yield ["above", str(a), "-2.5", str(b), "1.9"], data, b"".join(
            row+b"\n" for row in data.splitlines() if int(row.split(b"\t")[b-1]) > 1.9)
    yield ["pick", "1", "2", "4"], b"a\tb\tc\td\ne\nf\t\th\t", b"a\tb\td\ne\t\t\nf\t\t\n"
    yield ["pick", "1", "2", "3"], b"a\tb\tc\td", b"a\tb\tc\n"
    yield ["mean", "3", "1"], b"1\tx\ta\n8\tq\ta\n7\tp\tb", b"a\t4.5\nb\t7\n"
    yield ["sumgt", "2", "1", "5"], b"3\tinvalid\n7\t5", b"5\n"
    yield ["sums", "2", "4"], b"1\t2\t3", None
    yield ["above", "2", "1", "4", "3"], b"1\t0", None
    yield ["sums", "1", "2"], b"0\t0\t"+b"x"*65531+b"\n9223372036854775807\t1\n1\t0", None


def sparse_columns():
    # Each row gets shorter. A skipped field must never reuse a span
    # from the longer row above, even when the last field was empty.
    rng = random.Random(59843)
    for sep in (b"\t", b"|"):
        rows = [[rng.choice((b"", b"x", b"\x00", b"\xff", b"word", b"9"))
                 for _ in range(width)] for width in range(161, 0, -1)]
        raw = b"".join(sep.join(row) + b"\n" for row in rows)
        for cols in ((159, 1, 65, 65), (32, 33, 15), (9, 9, 9), (1, 3, 7),
                     tuple(range(160, 32, -2)), (160, 2, 4, 159, 5)):
            for op, width in ((["pick"], 0), (["pad", "3"], 3)):
                expected = b"".join(b":".join(
                    (row[k-1] if k <= len(row) else b"").rjust(width)
                    for k in cols) + b"\n" for row in rows)
                yield ["-d", sep, "-o", ":", *op, *map(str, cols)], raw, expected
    far = b"\t".join(str(i).encode() for i in range(1, 4097))
    yield ["sums", "4096", "2", "4096"], far, b"4096\t2\t4096\n"
    yield ["pick", "4096", "1", "4095"], far+b"\nend", b"4096\t1\t4095\n\tend\t\n"
    yield ["pick", "9", "8", "2"], b"x\t"*8+b"\n"+b"y\t"*7, b"\tx\tx\n\t\ty\n"
    yield ["sums", "1", "8", "10"], b"9223372036854775807"+b"\t1"*9+b"\n1"+b"\t0"*9, None
    # A later malformed field is irrelevant only after all fields exist.
    args = ["above", "13", "0", "1", "0", "6", "0"]
    for end, output in ((b"0", b""), (b"1", None)):
        yield args, b"bad"+b"\t1"*11+b"\t"+end, output
    yield ["above", "1", "1", "8", "0", "12", "0"], b"0"+b"\t1"*10, None
    yield ["blend", "1", "9", "10", "2", "16", "x"], b"1"+b"\t3"*14+b"\tx", b"2\n"
    yield ["pick", "4", "1", "10"], b"q"*65535+b"\t2\t3\t4"+b"\t5"*6, b"4\t"+b"q"*65535+b"\t5\n"


def threshold_cases():
    # Adjacent thresholds may fold in either order. Nonadjacent tests
    # can observe an intervening malformed value.
    rng = random.Random(810625)
    values = ["-99", "-0.8", "-0.000000001", "-0", "00", "0.000000001",
              "0.9", "1", "10", "123", "234.678", "999999999.999999999"]
    rows = [[rng.choice(values) for _ in range(5)] for _ in range(731)]
    for prefix, sep in (([], "\t"), (["-d", "|"], "|"), (["-w"], " \t ")):
        lines = [sep.join(row).encode() for row in rows]
        for cols in ((1,), (5,), (4, 4), (3, 1), (1, 5), (3, 3, 3, 3),
                     (1, 1, 5, 5), (3, 3, 1, 1, 4), (5, 2, 5), (2, 1, 1, 2)):
            for sign in (1, -1):
                tests = [(k, values[5+i*sign]) for i, k in enumerate(cols)]
                args = [*prefix, "above", *(str(x) for test in tests for x in test)]
                want = b"".join(line+b"\n" for row, line in zip(rows, lines, strict=True)
                                if all(Decimal(row[k-1]) > Decimal(v) for k, v in tests))
                yield args, b"\n".join(lines), want
        for raw, expected in (("1", None), ("0", b"")):
            row = (raw+sep+"bad").encode()
            yield [*prefix, "above", "1", "0", "2", "0", "1", "2"], row, expected
        yield [*prefix, "above", "1", "2", "1", "3", "4", "0"], b"0", None
        yield [*prefix, "above", "1", "2", "1", "3", "2", "0"], ("3"+sep+"bad").encode(), b""
        yield [*prefix, "above", "1", "3", "1", "2", "2", "0"], ("4"+sep+"bad").encode(), None

    # Enforce the argument limit before combining repeated comparisons.
    yield ["above", *(["1", "-1"]*64)], b"0", b"0\n"
    yield ["above", *(["1", "-1"]*65)], b"0", None
    yield ["above", "1", "1", "1", "-.5"], b"", None
    yield ["above", "1", "0", "2", "0"], b"0\t\n1\t2", b"1\t2\n"
    yield ["above", "1", "0", "2", "0"], b"1\t", None
    yield ["above", "1", "0", "4096", "1"], b"-1"+b"\t"*4094, None
    yield ["above", "1", "0", "4096", "1"], b"-1"+b"\t"*4095, b""
    line = b"x"*65531 + b"\t-99\t0.000000001"
    yield ["above", "2", "-100", "3", "0"], line, line+b"\n"
    for bad in (b"-1.", b"-.1", b"-\x001", b"--1", b"-1a"):
        yield ["above", "1", "-100"], bad, None


def paired_columns():
    # Exercise both orders, equal operands and nonadjacent interior columns.
    rows = [[(i*71+j*19) % 103 - 51 for j in range(9)] for i in range(3207)]
    for sep in (b"|", b"\t"):
        args = ["-d", sep, "-o", ":"]
        lines = [sep.join(str(v).encode() for v in row) for row in rows]
        data = b"\n".join(lines)
        for a, b in ((0, 1), (1, 0), (4, 2), (3, 7), (6, 6), (8, 0), (0, 8)):
            first, second = str(a+1), str(b+1)
            expected = sum(row[a] for row in rows if row[b] > -7)
            yield [*args, "sumgt", first, second, "-7"], data, b"%d\n" % expected
            yield [*args, "sums", first, second], data, b"%d:%d\n" % (
                sum(row[a] for row in rows), sum(row[b] for row in rows))
            keep = b"".join(line+b"\n" for row, line in zip(rows, lines, strict=True)
                            if row[a] > 3 and row[b] > -10)
            yield [*args, "above", first, "3.5", second, "-10"], data, keep
            yield [*args, "mean", first, second], data, b"".join(
                b"%d:%s\n" % (key, printed(sum(r[b] for r in rows if r[a]==key) /
                                          sum(r[a]==key for r in rows)))
                for key in dict.fromkeys(row[a] for row in rows))

    # A false condition skips conversion, never the presence check.
    yield ["sumgt", "2", "4", "0"], b"x\tbad\t\t0\nx\t-7\t\t1", b"-7\n"
    yield ["sumgt", "2", "4", "0"], b"x\tbad\t\t1", None
    yield ["sumgt", "2", "4", "0"], b"x\t1\t\tbad", None
    yield ["sumgt", "4", "2", "0"], b"x\t0\t", None
    yield ["sumgt", "4", "2", "0"], b"x\t0\t\t", b"0\n"
    yield ["sumgt", "1", "4096", "0"], b"-3"+b"\t"*4095+b"1", b"-3\n"
    yield ["sumgt", "4096", "4096", "0"], b"\t"*4095+b"9", b"9\n"
    yield ["above", "3", "0", "1", "0"], b"bad\t\t0\n3\t\t2", b"3\t\t2\n"
    yield ["above", "3", "0", "1", "0"], b"bad\t\t1", None
    yield ["mean", "1", "2"], b"\t3\n01\t4\n1\t6\n\t7", b"\t5\n01\t4\n1\t6\n"
    for a, b in ((1, 2), (2, 1), (2, 2)):
        records = []
        for value in (2**63-1, 1, -1):
            row = [1, 1]
            row[a-1] = value
            records.append(b"%d\t%d" % tuple(row))
        yield ["sumgt", str(a), str(b), "-2"], b"\n".join(records), None
        yield ["sums", str(a), str(b)], b"\n".join(records), None
    # Split a selected field and its condition across input reads.
    yield ["sumgt", "2", "4", "1"], b"x"*65533+b"\t-234\ty\t9\na\tbad\tb\t1", b"-234\n"


def word_cases():
    import re
    # LF alone terminates records. NUL, CR, vertical tab and high bytes are data.
    rng = random.Random(993)
    lines = [b"", b"\t  ", b"a\vb \x00\r\tc", b"\xff", b"  one two \tthree\t"]
    for n in range(257):
        lines.append(bytes(rng.choices((0, 1, 9, 11, 13, 32, 32, 65, 127, 255), k=n)))
    lines.append(b"last")
    rows = [re.findall(rb"[^ \t]+", line) for line in lines]
    raw = b"\n".join(lines)
    yield ["--whitespace", "-o", ",", "pick", "7", "1", "7"], raw, b"".join(
        b",".join(row[k] if len(row)>k else b"" for k in (6, 0, 6))+b"\n" for row in rows)
    yield ["-w", "eq", "2", ""], raw, b"".join(
        line+b"\n" for line, row in zip(lines, rows, strict=True) if len(row)<2)
    yield ["-w", "like", "2", "5##"], b" \tq\t  503  \n5 5a3", b" \tq\t  503  \n"
    yield ["-w", "eq", "2", "yes"], b"yes no\nno   yes\t\n yes  yes", b"no   yes\t\n yes  yes\n"
    yield ["-w", "freq"], b"   \n"+b"x \t"*8193+b"y", b"x 8193\ny 1\n"
    yield ["-w", "count", "1"], b"\n \t \n  x \t\nx", b" 2\nx 2\n"
    yield ["-w", "pick", "4096"], b"a  \t"*4095+b"b", b"b\n"
    yield ["-w", "pick", "2"], b"x"*65535+b" \tz", b"z\n"
    yield ["-w", "pad", "3", "2", "3"], b" x  y", b"  y    \n"
    yield ["-w", "sub", "  ", "X"], b"\t a  b", b"\t aXb\n"
    yield ["-o", "|", "-w", "sums", "1", "2"], b"\t 1\t\t3 \n-1   5", b"0|8\n"
    yield ["-w", "sum", "2"], b" a\t-9\nb \t \t 3  ", b"-6\n"
    yield ["-w", "sumgt", "2", "1", "5"], b"3  bad\n 7\t  5", b"5\n"
    yield ["-w", "above", "1", "1.5"], b" 1.4\t\n\t2   ", b"\t2   \n"
    yield ["-w", "mean", "1", "2"], b" foo 5\n foo\t4", b"foo 4.5\n"
    yield ["-w", "blend", "1", "2", "3", "2", "4", "ok"], b"1\t 3  5  ok", b"3\n"
    yield ["-w", "stats", "1", "2"], b"\tval   id\n1   a\n 1  bb ", (
        b"field sum min max min_length max_length mean stddev\n"
        b"val 2 1 1 1 1 1 0\nid NA a bb 1 2 NA NA\n")
    for args in (["-d", ",", "-w"], ["-w", "-d", " "]):
        yield [*args, "pick", "1"], b"a b", None
    for bad in (b"  ", b"\ta ", b"a 1\r", b"a x", b"a 9223372036854775807\nb 1"):
        yield ["-w", "sum", "2"], bad, None
    yield ["-w", "sumgt", "2", "1", "5"], b"3  ", None


def group_limits():
    # Force distinct eight-byte keys to share the final slot at every size.
    # Their probe chain wraps past zero, including after a rebuild.
    inverse = pow(11400714819323198485, -1, 2**64)
    keys = []
    for tail in range(128):
        word = ((((2**18-1) << 46) + tail) * inverse % 2**64) ^ 8
        name = word.to_bytes(8, "little")
        if b"\t" not in name and b"\n" not in name:
            keys.append(name)
    # A different hash with the same 14-bit tag starts inside the
    # wrapped chain at slot 63. Each growth changes its home slot.
    assert len(keys) > 65
    for tail in range(128):
        word = ((((2**14-1) << 46) + tail) * inverse % 2**64) ^ 8
        name = word.to_bytes(8, "little")
        if b"\t" not in name and b"\n" not in name:
            keys.append(name)
    chain = b"\n".join(keys)
    yield ["count", "1"], chain+b"\n"+chain, b"".join(k+b"\t2\n" for k in keys)
    keys.extend(b"k%d" % i for i in range(131072-len(keys)))
    raw = b"\n".join(keys)
    back = b"\n".join(reversed(keys))
    # Both sides of the previous ceiling, then a repeat at full occupancy.
    first = [b"k%d" % i for i in range(16385)]
    yield ["count", "1"], b"\n".join(first), b"".join(k+b"\t1\n" for k in first)
    yield ["count", "1"], raw+b"\n"+back, b"".join(k+b"\t2\n" for k in keys)
    yield ["count", "1"], raw+b"\nextra", None
    yield ["freq"], raw+b"\t\t"+back, b"".join(k+b"\t2\n" for k in keys)
    yield ["freq"], raw+b"\textra", None
    values = b"".join(k+b"\t-3\n" for k in keys)
    yield ["mean", "1", "2"], values+b"".join(k+b"\t6\n" for k in reversed(keys)), (
        b"".join(k+b"\t1.5\n" for k in keys))
    yield ["mean", "1", "2"], values+b"extra\t3", None
    yield ["mean", "1", "2"], values+keys[0]+b"\t-9223372036854775806", None
    full = b"x" * (8 * 1024 * 1024)
    yield ["count", "1"], full+b"\n\n"+full, full+b"\t2\n\t1\n"
    yield ["count", "1"], full+b"\nx", None
    # At exactly 8 MiB the empty key triggers growth. Its start needs
    # the top offset bit and must still match a later row.
    before = [b"%05d" % i for i in range(511)]
    before.append(full[5*511:])
    payload = b"\n".join(before)+b"\n\n\n00000"
    expected = b"00000\t2\n"+b"".join(k+b"\t1\n" for k in before[1:])+b"\t2\n"
    yield ["count", "1"], payload, expected
    yield ["count", "1"], payload+b"\nx", None


def large():
    raw = b"x" * LIMIT
    yield ["-w", "pick", "1"], raw, raw + b"\n"
    yield ["-w", "pick", "1"], raw + b"x", None
    yield ["pick", "1"], raw, raw + b"\n"
    yield ["eq", "1", "q"], raw + b"\nq", b"q\n"
    yield ["eq", "1", "q"], raw + b"z\n", None
    yield ["sub", "y", "q"], raw + b"z", None
    yield ["sum", "2"], (b"x" * 4094 + b"\t1\n") * 9000, b"9000\n"
    yield from group_limits()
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


def plot(width, height):
    result = bytearray()
    y = -1.2
    for _ in range(height):
        x = -2.1
        for _ in range(width):
            a = b = 0.0
            for step in range(32):
                a, b = a*a-b*b+x, 2*a*b+y
                if a*a+b*b > 4:
                    result.append(b".-+*%#$@"[step//4])
                    break
            else:
                result.append(32)
            x += (0.6+2.1)/width
        result.append(10)
        y += 2.4/height
    return bytes(result)


def numeric(emulate):
    import tempfile
    count = 0
    compiler = Path("slop-cross" if emulate else "slop").resolve()
    opts = ["--target", "aarch64"] if emulate else []
    with tempfile.TemporaryDirectory(dir="build") as work:
        if not emulate:
            from call_registers import replay_model
            replay_model(Path(work), "SparseFields", {
                "propext": "member",
                "propext, Quot.sound": "sorted size planned fresh projection",
            })
            replay_model(Path(work), "FieldIndex", {
                "propext": "insert preserve",
                "propext, Quot.sound": "grow relocate home reaches vacancy scan",
                "propext, Classical.choice, Quot.sound": (
                    "layout occupancy unpack advance slotBytes clearPair packed unpackCut "
                    "addSlot rehash compactRehash"),
            })
        exe = Path(work)/"numeric"
        command = ["qemu-aarch64-static", exe] if emulate else [exe]
        fixtures = {"progression": [([], b"", b"99999990000000\n")],
                    "mandelbrot": [([], b"", plot(600,300)), (["83","59"], b"", plot(83,59)),
                                   (["1","1"], b"", b".\n"), (["0","15"], b"", None),
                                   (["16385","1"], b"", None)]}
        for name, cases in fixtures.items():
            for flags in ([], ["--opt"]):
                subprocess.run([compiler, "build", f"examples/{name}.pig", "--io", "--no-solver",
                                *opts, *flags, "-o", exe], timeout=15, check=True)
                count += check(command, cases)
    return count


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("binary", type=Path)
    cli.add_argument("--emulate", action="store_true")
    cli.add_argument("--large", action="store_true")
    args = cli.parse_args()
    command = (["qemu-aarch64-static"] if args.emulate else []) + [args.binary.resolve()]
    count = check(command, cases()) + check(command, summaries()) + check(command, word_cases())
    count += check(command, paired_columns()) + check(command, threshold_cases())
    count += check(command, sparse_columns())
    if args.large:
        import word_spans
        word_spans.check(args.emulate)
        count += check(command, large()) + numeric(args.emulate)
    print(command[0], count, "streaming field checks passed")
