"""Regenerate the Kern change points and ICU transition matrix offline."""
from hashlib import sha256
from pathlib import Path
import re
import sys

from rune.grapheme.generate import CP, HEADER, lists, source

ICU = "d89e026a3cd18dc571e6eea3fc2bd9940900f19e55b9b4bdaefd6a589a663956"
CATS = ("Any ALetter Hebrew_Letter Numeric Katakana ExtendNumLet Regional_Indicator "
        "WSegSpace CR LF Newline Extend Format ZWJ Single_Quote Double_Quote MidLetter "
        "MidNum MidNumLet").split()


def selection(root, version):
    src = source(root, version)
    out = bytearray(0x110000)
    for table, prefix in (("word", "WC_"), ("emoji", "EC_")):
        body = src.split(f"const {table}_cat_table:",1)[1].split("];",1)[0]
        rows = re.findall(CP+r",\s*"+CP+r",\s*"+prefix+r"(\w+)", body)
        assert len(rows) == body.count(prefix)
        for low, high, name in rows:
            kind = CATS.index(name) if table == "word" else 32*int(name == "Extended_Pictographic")
            for i in range(int(low,16),int(high,16)+1):
                out[i] |= kind
    return out


def changes(data, a, b):
    rows = iter(data.splitlines())
    assert next(rows) == b"56 24 55 21"
    points = {cp: prop + 32*flags + 128*g for cp, prop, flags, g in
              (map(int,row.split()) for row in rows)}
    previous = -1
    current = 0
    for cp, (x,y) in enumerate(zip(a,b,strict=True)):
        current = points.get(cp,current)
        value = x + 64*y + 4096*current
        assert 0 <= value < 16777216
        if value != previous:
            yield cp*16777216+value
            previous = value


def generate(icu, old, new):
    data = icu.read_bytes()
    if sha256(data).hexdigest() != ICU:
        raise ValueError("unknown word transition data")
    classes, states = data.split(b"states\n")
    points = list(changes(classes,selection(old,17),selection(new,18)))
    assert len(states) == 56*56
    packed = [int.from_bytes(states[j:j+7],"little") for j in range(0,len(states),7)]
    text = lists("wd_class",points)+lists("wd_state",packed).removeprefix(HEADER)
    text = text.replace(HEADER,"# ICU4X and unicode-segmentation data. See generate.py and NOTICE.\n")
    tables = text
    text = ""
    for name, values in (("wd_class",points),("wd_state",packed)):
        pages = (len(values)-1)//256
        text += f"\n  proc {name}_at(i) {{\n"
        for j in range(pages):
            text += f"    if i < {256*(j+1)} {{ return {name}{j}[i-{256*j}]; }}\n"
        text += f"    return {name}{pages}[i-{256*pages}];\n  }}\n"
    return tables, text+f"\n  proc wd_count() {{ return {len(points)}; }}\n"


if __name__ == "__main__":
    tables, lookup = generate(*map(Path,sys.argv[1:4]))
    Path(sys.argv[4]).write_text(tables)
    Path(sys.argv[5]).write_text(lookup)
