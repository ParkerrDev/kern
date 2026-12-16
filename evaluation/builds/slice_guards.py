"""Compare exact solver contexts and emitted images for guarded additions."""
import argparse
from pathlib import Path
import subprocess
import tempfile

from evaluation.builds.call_ranges import compare


def run(tool, *args):
    return subprocess.check_output([tool, *args], timeout=30)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous", type=Path, help="previous kern-cross binary")
    old = parser.parse_args().previous.resolve()
    new = "./kern-cross"
    source = Path("examples/slice_bounds.kn")
    cases = {
        "slice": source.read_text(),
        "upper": "fn main(x,y)=if x>=0 && y>=0 && y<=9223372036854775807-x {x+y} else {0}",
        "lower": "fn main(x,y)=if x<=0 && y<=0 && y>=-9223372036854775808-x {y+x} else {0}",
    }
    for tool in (old, new):
        run(tool, "check", source, "--strict", "--laws", source.with_suffix(".laws.kn"))
    with tempfile.TemporaryDirectory(dir="build") as folder:
        for name, text in cases.items():
            path = Path(folder) / (name + ".kn")
            path.write_text(text)
            before, after = (run(tool, "smt", path) for tool in (old, new))
            count = 2 if name == "slice" else 1
            if compare(before, after) != (count, 1, 0):
                raise ValueError(name)
            flags = [] if name == "slice" else ["--no-solver"]
            for target in ("x86_64", "aarch64", "wasm32"):
                a, b = Path(folder)/"old", Path(folder)/"new"
                args = ["build", path, "--target", target]
                run(old, *args, "-o", a)
                run(new, *args, *flags, "-o", b)
                if a.read_bytes() != b.read_bytes():
                    raise ValueError((name, target))
                print(name, target, count, count-1, a.stat().st_size)


if __name__ == "__main__":
    main()
