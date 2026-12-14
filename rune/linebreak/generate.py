"""Extract the locked ICU4X strict line data. See NOTICE."""
from hashlib import sha256
from pathlib import Path
from subprocess import run
import sys

DIGEST = "4d962475486fc43a9d61d87c646db1d5a8973e1763e403600749790ae2006e12"


def pages(name, values):
    for i in range(0, len(values), 256):
        yield f"list {name}{i//256} {{"
        for j in range(i, min(i+256, len(values)), 8):
            yield "  " + " ".join(map(str, values[j:j+8]))
        yield "}"


def generate(exe):
    data = run([exe, "--data"], capture_output=True, check=True, timeout=30).stdout
    if sha256(data).hexdigest() != DIGEST:
        raise ValueError("review the line data and the scanner before regenerating")
    classes, states = data.split(b"states\n")
    header, *rows = classes.splitlines()
    assert header == b"68 54 67 46" and len(states) == 68*68
    points = []
    for row in rows:
        cp, prop, hard = map(int, row.split())
        assert 0 <= prop <= 54 and hard == int(prop in (10, 16, 32, 33))
        if 44032 <= cp <= 55203:
            assert prop == (21 if (cp-44032)%28 == 0 else 22)
            continue
        points.append(cp*64+prop)
    packed = [int.from_bytes(states[i:i+7], "little") for i in range(0, len(states), 7)]
    assert len(points) == 2784 and len(packed) == 661
    return "\n".join(["# Derived from ICU4X by generate.py. See NOTICE.",
                      *pages("lb_class", points), *pages("lb_state", packed), ""])


if __name__ == "__main__":
    exe, dest = sys.argv[1:]
    Path(dest).write_text(generate(exe))
