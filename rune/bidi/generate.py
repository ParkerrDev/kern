"""Pack Parley bidi classes and paired bracket identities. See NOTICE."""
from hashlib import sha256
from pathlib import Path
from subprocess import run
import sys

from rune.linebreak.generate import pages

DIGEST = {
    17: "fe685a5ec30052986d437bc8feb780256855030d9e3172fc7515c5a94068d236",
    18: "7c8feb46b22931eb903a818d0bd1a0476d469c09e73d53b7da433313523b3be0",
}


def data(exe, version):
    raw = run([exe, "--data"], check=True, capture_output=True, timeout=30).stdout
    if sha256(raw).hexdigest() != DIGEST[version]:
        raise ValueError(f"unknown bidi properties for version {version}")
    classes, pairs = {}, []
    for row in raw.splitlines():
        tag, key, value = row.split()
        cp, v = int(key), int(value)
        if tag == b"c":
            classes[cp] = v
        else:
            # Canonically equivalent U+232A and U+3009 share a closing key.
            if v == 0x232a:
                v = 0x3009
            pairs.append(cp*131072 + 2*v + int(tag == b"o"))
    assert len(pairs) <= 256 and pairs == sorted(pairs)
    return classes, pairs


def generate(old, new):
    a, p = data(old, 17)
    b, q = data(new, 18)
    assert a == b and len(a) == 1267
    values = [cp*32+value for cp, value in sorted(a.items())]
    return "\n".join(["# Parley change points and paired brackets. See NOTICE.",
                      *pages("bd_class", values), *pages("bd_old", p), *pages("bd_new", q), ""])


if __name__ == "__main__":
    a, b, dest = sys.argv[1:]
    Path(dest).write_text(generate(a, b))
