"""Replay return-bound checks on six affected programs and a contract control."""
import argparse
from hashlib import sha256
from pathlib import Path
import re
import subprocess
import tempfile


# Source, Wasm export, previous queries, removed overflow checks, removed index checks.
CASES = (
    ("docs/web/colors.kn", "rgba", 27, 17, 0),
    ("examples/synthesis/design/packing.kn", "cost", 10, 3, 1),
    ("examples/synthesis/design/panel.kn", "cost", 12, 3, 0),
    ("examples/synthesis/profile.kn", "sample", 7, 0, 2),
    ("evaluation/selfhost/evidence/specialization/objective.kn", "cost", 6, 0, 5),
    ("evaluation/selfhost/evidence/tuning/training.kn", "cost", 3, 0, 2),
    ("examples/clamp.kn", "main", 3, 0, 0),
)
QUERY = re.compile(rb"\(push\)\n\(assert \(not \(=> [^\n]+\n\(check-sat\)\n\(pop\)\n")
INDEX = re.compile(rb" \(and \(<= 0 v_i\) \(< v_i [0-9]+\)\)\)\)\)\n")


def compare(old, new):
    """Delete only complete overflow or index queries. Match all remaining bytes."""
    pos = 0
    remaining = new
    overflow = indices = 0
    for match in QUERY.finditer(old):
        prefix = old[pos:match.start()]
        if not remaining.startswith(prefix):
            raise ValueError("changed solver context")
        remaining = remaining[len(prefix):]
        query = match.group()
        if remaining.startswith(query):
            remaining = remaining[len(query):]
        elif b" (fits (" in query:
            overflow += 1
        elif INDEX.search(query):
            indices += 1
        else:
            raise ValueError(query)
        pos = match.end()
    if remaining != old[pos:]:
        raise ValueError("changed solver suffix")
    return old.count(b"(check-sat)"), overflow, indices


def replay(tool, source, name, output):
    text = subprocess.check_output([tool, "smt", source], timeout=30)
    subprocess.run([tool, "check", source], capture_output=True, check=True, timeout=30)
    output.unlink(missing_ok=True)
    flags = [] if name == "main" else ["--export", name]
    if name == "rgba":
        flags.extend(["--export", "luma", "--export", "mix"])
    subprocess.run([tool, "build", source, "--target", "wasm32", *flags, "-o", output],
                   check=True, timeout=30)
    return text, output.read_bytes()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous", type=Path)
    args = parser.parse_args()
    print("source previous current overflow index old_bytes new_bytes wasm_sha256")
    with tempfile.TemporaryDirectory(dir="build") as tmp:
        a, b = Path(tmp)/"previous.wasm", Path(tmp)/"current.wasm"
        for source, name, count, overflow, indices in CASES:
            old, before = replay(args.previous.resolve(), source, name, a)
            new, after = replay("./kern", source, name, b)
            actual = compare(old, new)
            if name == "rgba":
                script = Path(__file__).with_name("call_colors.mjs")
                subprocess.run(["node", script, a, b], timeout=15, check=True)
            elif before != after:
                raise ValueError(f"unexpected image change for {source}")
            if actual != (count, overflow, indices):
                raise ValueError((source, before == after, actual))
            print(source, count, new.count(b"(check-sat)"), overflow, indices,
                  len(before), len(after), sha256(after).hexdigest())


if __name__ == "__main__":
    main()
