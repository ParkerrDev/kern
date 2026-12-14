"""Independent paragraph levels, grapheme starts and measured visual walks."""
from hashlib import sha256
from itertools import product
from pathlib import Path
from random import Random
from struct import pack
from subprocess import run

HERE = Path(__file__).resolve().parent
FROZEN = {
    17: "76d8bbd2bb5eba51c6d541a4e789924e6c8c6ac495c0b92f08a5fab5705ae57d",
    18: "9670ee8537aaa689de88d599ee05bbf46e9e7d86bc33643b0a744770c54b720f",
}
# Width 65536 requests analyzer output alone, 0 means no soft wrapping.
ONLY = 65536
MEASURED = (
    "abc", "אבג", "مرحبا", "abc אבג 123", "אב12a", "123 אב!? xyz",
    "a +1,200.50% ب", "ب 123,456.7 ج ٣٤٥", "12 / 34 € אב", "١٢ + ٣٤",
    "אב [abc (12)] ג", "X (אב) Y", "א(abc)ב", "سَلام", "a\u0301 אבְ",
    "A\u2067אב 12\u2069 b", "א\u2066xy\u2069ב", "\u2068א\u2069 Z",
    "a\u2067b\u2066X\u2069ج\u2069 12", "אב\u200e 09\u200f",
    "abc\u202b456\u202c", "abc\u202e123\u202c xyz", "a\u202bאב  \u202c  ",
    "אב\nabc", "abc\nאב", "אב\r\nxyz", "a\u2029אב\u2028def", "ا\n\nZ\n",
    "abc אבג xyz 123.40 가나다", "123 אב 456 ب (a) ז", "אב  ג   ab 12   ",
    "א\tb  c", "אב 📎 text", "Z 東京 س.ص ٤", "abc \u2067אב\u2069",
)

SPECIAL = (
    "", " ", "0", "?!", "\n", "\r\n", "א\r\n\n", "\u2029א", "ا\t\u2028x",
    "\u200b", "\u200d\u00ad", "👩🏽\u200d💻אב", "ج\u200dح", "א🇨🇦b", "שָׁלוֹם",
    "क्\u200dषא", "\u0600a", "ابا\u034f123", "X\u05c8Y", "א\u2e62a\u2e63א",
    "א〈X〉א", "a \u2068\u2067א\u2069 b\u2069 c", "ب (12)ُa", "\u2069א",
    "a\u2067اب", "א\u202aא\u202c", "\u2067\u2068x\u2069\u2069", "\u202e123",
    "\u2068א\nx\u2069", "א\u202dאב\u202cב", "\u202c\u202b\u202a", "a\t\tא",
    "a"+"("*64+"א"+")"*64, "\u2067"*60+"1"+"\u2069"*60,
)
ALPHABET = "aאس1٣ +.,%()[]\u0301\t\u00ad\u2066\u2067\u2068\u2069\u202a\u202b\u202c\u202d\u202e"


def cases():
    for text, mode, width in product(MEASURED, range(3), (0, 44, 80)):
        yield text, mode, width
    for text, mode in product(SPECIAL, range(3)):
        yield text, mode, ONLY
    for parts in product("aאس1٣ +,%()\u0301", repeat=3):
        for mode in range(3):
            yield "".join(parts), mode, ONLY
    rng = Random(83721)
    for i in range(2000):
        yield "".join(rng.choices(ALPHABET, k=rng.randrange(2, 55))), i % 3, ONLY


def separators():
    rng = Random(382)
    alphabet = ALPHABET + "\r\n\u2029\u2028\u200d\u2069\u2069\u2069\u202c"
    for i in range(20000):
        yield "".join(rng.choices(alphabet, k=rng.randrange(1, 76))), i % 3, ONLY


def capture(exe, rows):
    req = bytearray(pack("<i", len(rows)))
    for text, mode, width in rows:
        raw = text.encode()
        req.extend(pack("<3i", len(raw), mode, width) + raw)
    result = run([exe], input=req, check=True, capture_output=True, timeout=60)
    assert not result.stderr, result.stderr[:300]
    return result.stdout


def parse(record):
    return [list(map(int, fields.split())) for fields in record.split(b" /")]


def fixture(fresh):
    lines = []
    for i, record in enumerate(fresh.splitlines()):
        _, _, *rows = parse(record)
        if rows:
            stops = " ".join(str(row[0]) for row in rows)
            lines.append(f"list wrap{i} {{ {stops} }}")
    return "\n".join([*lines, ""])


def verify_rust(exe, version, rows):
    fresh = capture(exe, rows)
    assert fixture(fresh) == (HERE/"wraps.kn").read_text()
    assert sha256(fresh).hexdigest() == FROZEN[version]
    return fresh.splitlines()
