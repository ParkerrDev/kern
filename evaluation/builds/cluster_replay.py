"""Compare the exact Rune cluster obligations and the exported programs."""
import argparse
from hashlib import sha256
from pathlib import Path
import subprocess
import tempfile

from evaluation.builds.call_ranges import QUERY
from evaluation.builds.cluster_check import SOURCE
from rune.field.test_field import MAINS

COUNT = b"(assert (not (=> true (<= 0 156))))"
INDEX = b"(and (<= 0 v_i) (< v_i 156)))))"


def compare(previous, fold, current):
    # Each stage must leave the entire surrounding transcript untouched.
    queries = [m.group() for m in QUERY.finditer(previous)]
    if len(queries) != 9 or previous.count(b"(check-sat)") != 9:
        raise ValueError("unexpected baseline")
    for i in (0, 2, 3):
        query = queries[i]
        if not query.splitlines()[1].endswith(COUNT if i == 0 else INDEX):
            raise ValueError("unexpected loop obligation")
        previous = previous.replace(query, b"", 1)
    if previous != fold:
        raise ValueError("changed fold transcript")
    for query in queries[6:]:
        if b" (fits (+ " not in query or b"(bvor " not in query:
            raise ValueError("unexpected word obligation")
        fold = fold.replace(query, b"", 1)
    if fold != current:
        raise ValueError("changed word transcript")


def images(previous, current):
    with tempfile.TemporaryDirectory(dir="build") as tmp:
        program = Path(tmp) / "cluster.kn"
        program.write_text(Path(SOURCE).read_text() + "\n" + MAINS["cluster"][1] + "\n")
        result = {}
        for target in ("x86_64", "aarch64", "wasm32"):
            pair = []
            for compiler in (previous, current):
                output = Path(tmp) / "out"
                output.unlink(missing_ok=True)
                subprocess.run([compiler, "build", program, "--target", target, "-o", output],
                               check=True, timeout=60)
                pair.append(output.read_bytes())
            if pair[0] != pair[1]:
                raise ValueError(target)
            result[target] = sha256(pair[0]).hexdigest()
        return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous_cross", type=Path)
    parser.add_argument("fold", type=Path)
    args = parser.parse_args()
    before = args.previous_cross.resolve()
    compare(*(subprocess.check_output([tool, "smt", SOURCE], timeout=30)
              for tool in (before, args.fold.resolve(), "./kern-cross")))
    print(images(before, "./kern-cross"))
