"""Replay checked body refinements against a previous cross compiler."""
import argparse
from hashlib import sha256
from pathlib import Path
import subprocess
import tempfile

from evaluation.builds.call_ranges import QUERY, compare


# Source, old queries, removed overflow checks, native entry for libraries.
CASES = (
    ("examples/anomaly.kn", 8, 2, ""),
    ("rune/anchor/anchor.kn", 62, 5, "anchor_place(a,b,c,d,e,f,g,h,i,j,k,l,m,n,o,p)"),
    ("rune/layout/layout.kn", 21, 2, "centered(max(a,0),max(b,0))"),
    ("rune/paint/triangle.kn", 17, 13, "triangle(a,b,c,d,e,f,g,h)"),
    ("rune/scale/scale.kn", 14, 6, "display_translation(a,b,c,d)"),
    ("rune/todo/view.kn", 35, 11, ""),
)


def transcript(tool, source):
    subprocess.run([tool, "check", source], check=True, capture_output=True, timeout=30)
    return subprocess.check_output([tool, "smt", source], timeout=30)


def image(tool, source, target, output):
    output.unlink(missing_ok=True)
    subprocess.run([tool, "build", source, "--target", target, "-o", output],
                   check=True, timeout=30)
    return output.read_bytes()


def replay(previous, current, folder, source, count, overflow, entry):
    old, new = (transcript(tool, source) for tool in (previous, current))
    clamp = int(source == "rune/todo/view.kn")
    if clamp:
        # Only this call to clamp drops its lower <= upper obligation.
        query, = (m.group() for m in QUERY.finditer(old)
                  if m.group().endswith(b" (<= 0 (Fv_limit v_after)))))\n(check-sat)\n(pop)\n"))
        old = old.replace(query, b"", 1)
    if compare(old, new) != (count - clamp, overflow, 0):
        raise ValueError(source)
    program = Path(source)
    if entry:
        program = folder / "library.kn"
        args = "a,b" if "centered" in entry else entry[entry.index("(")+1:-1]
        program.write_text(Path(source).read_text() + f"\nfn main({args})={entry}\n")
    for target in ("x86_64", "aarch64"):
        before, after = (image(tool, program, target, folder / "out")
                         for tool in (previous, current))
        if before != after:
            raise ValueError((source, target))
        print(source, count, new.count(b"(check-sat)"), target, sha256(after).hexdigest())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(dir="build") as folder:
        for case in CASES:
            replay(args.previous.resolve(), "./kern-cross", Path(folder), *case)


if __name__ == "__main__":
    main()
