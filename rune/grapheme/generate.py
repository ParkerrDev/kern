"""Derive Unicode 17 and 18 Kern data from the two local unicode-segmentation releases."""
from hashlib import sha256
from pathlib import Path
import re
import sys

# See NOTICE for sources and licenses. Bits 0..3 give the grapheme property.
CATEGORIES = ("Any", "CR", "LF", "Control", "L", "V", "T", "LV", "LVT", "Extend",
              "ZWJ", "SpacingMark", "Prepend", "InCB_Consonant", "Extended_Pictographic",
              "Regional_Indicator")
HASHES = {
    17: ("089c221918a60e8672ed8eda73d27f195dcc404f91b9e71b57c0b5e348e7aeef",
         "52b9609d96660413c21f51e8f9d15667213f628c05b7c228e54585865bd4c373"),
    18: ("a27dfe678b927a1112c8ab12e282dbc411d1f6559f17d43f8eab39cec698834f",
         "e5a2ef1e7cafe7ed05f6d9329f8fca3a8d3204f90b1ee0f9624bd193fd99a748"),
}
CP = r"'\\u\{([a-fA-F0-9]+)\}'"
HEADER = "# Derived from unicode-segmentation by generate.py. See NOTICE.\n"


def source(root, version, tests=False):
    file = root / ("tests/testdata/mod.rs" if tests else "src/tables.rs")
    contents = file.read_bytes()
    if sha256(contents).hexdigest() != HASHES[version][tests]:
        raise ValueError(f"unexpected Unicode {version} data in {file}")
    return contents.decode()


def properties(root, version):
    src = source(root, version)
    section = src.split("const grapheme_cat_table:", 1)[1].split("];", 1)[0]
    props = bytearray(0x110000)
    entries = re.findall(CP+r",\s*"+CP+r",\s*GC_(\w+)", section)
    assert len(entries) == section.count("GC_")
    for low, high, name in entries:
        lo, hi = int(low, 16), int(high, 16)
        if name in ("LV", "LVT"):
            assert 0xac00 <= lo <= hi <= 0xd7a3
            continue  # Alternating Hangul syllables use arithmetic.
        props[lo:hi+1] = bytes([CATEGORIES.index(name)])*(hi-lo+1)
    section = src.split("pub fn is_incb_linker", 1)[1].split("pub mod grapheme", 1)[0]
    for low, high in re.findall(CP+r"(?:\.\.="+CP+r")?", section):
        for cp in range(int(low, 16), int(high or low, 16)+1):
            props[cp] |= 16
    if version == 17:
        section = src.split("const InCB_Extend_table:", 1)[1].split("];", 1)[0]
        for low, high in re.findall(CP+r",\s*"+CP, section):
            for cp in range(int(low, 16), int(high, 16)+1):
                props[cp] |= 32
    else:
        for cp, code in enumerate(props):
            if code in (9, 10) and cp != 0x200c:
                props[cp] |= 32
    return props


def changes(a, b):
    previous = -1
    for cp, (x, y) in enumerate(zip(a, b, strict=True)):
        code = 64*x+y
        if code != previous:
            yield cp*4096+code
            previous = code


def vectors(root, version):
    src = source(root, version, tests=True)
    body = src.split("pub const TEST_SAME:", 1)[1].split("pub const TEST_WORD:", 1)[0]
    rows = re.findall(r'\("([^"]+)",\s*&\[(.*?)\]', body, re.S)
    assert len(rows) == body.count('("')
    for text, groups in rows:
        def scalars(s):
            return [int(hexcode, 16) for hexcode in re.findall(r"\\u\{([a-f0-9]+)\}", s)]
        chars = scalars(text)
        parts = [scalars(s) for s in re.findall(r'"([^"]+)"', groups)]
        assert chars and chars == sum(parts, []) and len(chars) < 62
        mask = 1
        i = 0
        for part in parts:
            i += len(part)
            mask |= 1 << i
        yield len(chars), mask, *chars


def lists(name, words):
    result = HEADER
    for i in range(0, len(words), 256):
        page = words[i:i+256]
        result += f"list {name}{i//256} {{\n"
        for j in range(0, len(page), 12):
            result += "  " + " ".join(map(str, page[j:j+12])) + "\n"
        result += "}\n"
    return result


def generate(roots, out):
    a, b = (properties(root, version) for version, root in roots.items())
    points = list(changes(a, b))
    (out / "properties.kn").write_text(lists("gb_data", points))
    for version, root in roots.items():
        cases = list(vectors(root, version))
        data = [v for row in cases for v in row]
        (out / f"breaks{version}.kn").write_text(lists(f"gb_test{version}_", data))
        print(version, len(cases), "conformance rows")
    print(len(points), "property changes")
    for version, props in ((17, a), (18, b)):
        print(version, "linkers", sum(bool(p & 16) for p in props),
              "pictographs", sum(p % 16 == 14 for p in props))


if __name__ == "__main__":
    first, second, output = map(Path, sys.argv[1:])
    generate({17: first, 18: second}, output)
