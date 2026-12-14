"""Synthetic measured layouts and key sequences shared by both Rune captures."""
from hashlib import sha256
from pathlib import Path
from struct import pack, unpack_from
from subprocess import run

HERE = Path(__file__).resolve().parent
# UTF-8 text, available pixels, break anywhere.
SAMPLES = (
    ("", 40, 0), ("a", 1, 1), ("wide thin\nx\nwide thin", 120, 0),
    ("alpha beta gamma delta", 54, 0), ("alpha beta gamma delta", 30, 1),
    ("WWW iii ii WW", 41, 0), ("abcdefghijklmno", 24, 1),
    ("A\n\nB\n", 31, 0), ("\n", 30, 0), ("\n\n", 40, 0),
    ("a\r\nb\r\n\r\nend", 32, 0), ("ab\rcd\r", 64, 0),
    ("aa\u2028bb\u2029cc", 33, 0), (" \t  \n xx  \t", 32, 0),
    ("a    b    c   ", 18, 0), ("A\u0308BCD\ne\u0301 e\u0301\nf", 25, 1),
    ("fi fl office\nff fi", 40, 0), ("zéro\ntrès long\nx", 30, 1),
    ("αβγ δεζ\nκλμ", 29, 1), ("два три\nодин", 32, 0),
    ("東京 漢字\n世界", 18, 1), ("ab🙂cd\n🙂", 24, 1),
    ("🇦🇺x👩🏽\u200d💻\n👩🏽\u200d💻!", 30, 1),
    ("a\u200bb\u00a0c\u2060d\nX", 18, 1), ("1 22 333 4444 55555", 43, 0),
    ("ii\nW\niiiii\n\nWW", 80, 0), ("outside\nline\nend\n", 30, 1),
    ("A very loooooong word", 2, 0), ("a b c d e f", 4, 1),
    ("iWiWiWiW\nW\n    iWiW", 45, 1), ("a\u094dक\nab", 17, 1),
)
# Keys are Left, Right, Up, Down, Home and End. Modifier bits match field_key.
SEQUENCES = (
    ((3,0),(3,0),(2,0),(2,0),(3,1),(2,1)),
    ((2,1),(3,1),(3,1),(2,0),(3,0)),
    ((5,0),(4,0),(5,1),(2,1),(3,1),(4,1)),
    ((4,1),(5,1),(0,0),(1,1),(1,0),(2,0)),
    ((3,0),(5,0),(2,0),(4,0),(3,0)),
    ((5,0),(1,0),(0,0),(0,1),(1,1)),
    ((1,2),(0,3),(1,3),(0,2)),
    ((4,10),(5,11),(4,11),(5,10)),
    ((2,2),(3,3),(2,3),(3,2)),
    ((0,0),(1,0),(1,1),(1,1),(0,0)),
    ((3,10),(2,11),(4,2),(5,3)),
)


def traces(text):
    size = len(text.encode())
    for i in range(len(text)+1):
        focus = len(text[:i].encode())
        for affinity in (0,1):
            for seq in SEQUENCES:
                yield focus,focus,affinity,seq
            for anchor in sorted({0,size}-{focus}):
                for key in range(6):
                    yield anchor,focus,affinity,((key,0),(5-key,1))
                    yield anchor,focus,affinity,((key,1),(5-key,0))


def events(text):
    rows = list(traces(text))
    body = bytearray()
    for anchor,focus,side,seq in rows:
        body.extend(pack("<4i",anchor,focus,side,len(seq)))
        for key,mods in seq:
            body.extend(pack("<ii",key,mods))
    return len(rows),bytes(body),sum(len(r[3]) for r in rows)


def capture(exe):
    data = bytearray(pack("<i",len(SAMPLES)))
    sizes = []
    for text,width,anywhere in SAMPLES:
        count,body,steps = events(text)
        raw = text.encode()
        data.extend(pack("<4i",len(raw),width,anywhere,count)+raw+body)
        sizes.append(steps*48)
    raw = run([exe],input=data,capture_output=True,check=True,timeout=90).stdout
    pos = 0
    for n in sizes:
        lines, = unpack_from("<i",raw,pos)
        pos += 4
        rows = list(unpack_from(f"<{2*lines}i",raw,pos))
        pos += 8*lines
        atoms = []
        while unpack_from("<i",raw,pos)[0]:
            atoms.extend(unpack_from("<2i",raw,pos))
            pos += 8
        pos += 4
        yield [lines,len(atoms)//2,*rows,*atoms],raw[pos:pos+n]
        pos += n
    if pos != len(raw):
        raise ValueError("invalid Rune capture length")


def tables(geometries):
    result = ""
    for i, values in enumerate(geometries):
        result += f"list vl_layout{i} {{\n"
        for j in range(0,len(values),12):
            result += "  "+" ".join(map(str,values[j:j+12]))+"\n"
        result += "}\n"
    return result


FROZEN = {
    17: "a81cfedb9d1b05297de884bf99e408f9632db67b192801e96c893e3ff0c80f3b",
    18: "89eaa7091db25a6a237053d622b158caf8dd187df28fe202de70fb136b02cdad",
}


def verify_rust(exe,version):
    rows = list(capture(exe))
    if tables([geometry for geometry,_ in rows]) != (HERE/"reference.kn").read_text():
        raise ValueError("Rune visual geometry changed")
    output = b"".join(data for _,data in rows)
    if sha256(output).hexdigest() != FROZEN[version]:
        raise ValueError(f"Rune {version} navigation changed")
    return output
