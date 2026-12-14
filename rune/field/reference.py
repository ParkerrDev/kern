"""Regenerate reference.txt from Rune's rune-edit at the pinned revision.

Copy replay.rs to crates/rune-edit/examples/kern_field.rs in a clean Rune
checkout, then run from the Kern root:

    (cd "$RUNE" && cargo +1.99.1 build --locked -p rune-edit --example kern_field)
    python3 -B -m rune.field.reference "$RUNE/target/debug/examples/kern_field"

Records with the same field, platform, selection and key are grouped. The
mask lists the modifier sets (bit n for Rune's raw flags n) that gave each
outcome.
"""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def compact(lines):
    groups = {}
    other = []
    for line in lines:
        f = line.split()
        if f[0] != "key":
            other.append(line)
            continue
        outcomes = groups.setdefault(tuple(f[1:7]), {})
        outcomes[tuple(f[8:])] = outcomes.get(tuple(f[8:]), 0) | 1 << int(f[7])
    keys = [" ".join(("key", *k, str(m), *o)) for k, outs in groups.items() for o, m in outs.items()]
    return other + keys


def main():
    raw = subprocess.check_output([sys.argv[1]], text=True).splitlines()
    (HERE / "reference.txt").write_text("\n".join(compact(raw)) + "\n")


if __name__ == "__main__":
    main()
