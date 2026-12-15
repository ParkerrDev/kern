"""Rebuild the simple fold table in lgrep from the pinned Unicode data.

python3 -B text/fold.py --write
https://www.unicode.org/Public/16.0.0/ucd/CaseFolding.txt
See text/UNICODE-LICENSE.txt for the data license.
"""
import argparse
from collections import Counter
import hashlib
from pathlib import Path

from case import runs, table


HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "utilities/lgrep.kn"
DATA = HERE / "CaseFolding-16.0.0.txt"
EXPECTED = "6f1f9c588eb4a5c718d9e8f93b782685e5c7fec872cf05e8e6878053599e09bb"


def mapping():
    raw = DATA.read_bytes()
    if hashlib.sha256(raw).hexdigest() != EXPECTED:
        raise ValueError("unexpected Unicode case data")
    pairs = {}
    for line in raw.decode().splitlines():
        body = line.partition("#")[0].strip()
        if not body:
            continue
        src, status, dst, _ = (field.strip() for field in body.split(";"))
        if status in ("C", "S"):
            a, b = int(src, 16), int(dst, 16)
            if min(a, b) <= 10 or max(a, b) >= 131072 or a in pairs:
                raise ValueError(line)
            pairs[a] = b
    if pairs.keys() & set(pairs.values()):
        raise ValueError("noncanonical simple fold")
    if max(Counter(pairs.values()).values()) + 1 > 16:
        raise ValueError("spelling class exceeds cursor capacity")
    return pairs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    pairs = mapping()
    rows = runs({a: [b] for a, b in pairs.items()})
    block = table("simple", ("first", "last", "step", "delta"), rows)
    original = SOURCE.read_text()
    prefix, sep, task = original.partition("task {\n")
    if not sep or (prefix and not prefix.startswith("# Unicode 16.0.0 simple case folding.")):
        raise ValueError("missing lgrep task")
    updated = ("# Unicode 16.0.0 simple case folding. See text/fold.py and text/UNICODE-LICENSE.txt.\n"
               + block + "\n\n" + sep + task)
    if args.write:
        SOURCE.write_text(updated)
    elif updated != original:
        raise SystemExit("stale lgrep case table, run python3 -B text/fold.py --write")
    print(f"{len(pairs)} simple mappings in {len(rows)} ranges")


if __name__ == "__main__":
    main()
