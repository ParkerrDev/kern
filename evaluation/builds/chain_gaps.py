"""Compare local solver obligations and output bytes for chained comparisons."""
import argparse
from hashlib import sha256
from pathlib import Path
import subprocess
import tempfile


PREFIX = ("fn main(x,y,z)={let a=clamp(x,-100,100); let b=clamp(y,-100,100); "
          "let c=clamp(z,-100,100); ")
CASES = {
    "strict": ("a<b<c", "-9223372036854775808/(a-c)"),
    "weak": ("a<b && b<=c", "100/(c-a)"),
    "equal": ("a==b && b<c", "100/(c-a)"),
    "reverse": ("c>b>a", "100/(a-c)"),
    "offset": ("b<c && a<b", "100/(c-a-1)"),
}


def build(tool, source, target, solver):
    args = [source, "--target", target]
    smt = subprocess.check_output([tool, "smt", *args], timeout=15)
    image = source.with_suffix(".out")
    image.unlink(missing_ok=True)
    options = [] if solver else ["--no-solver"]
    subprocess.run([tool, "build", *args, "-o", image, *options], check=True, timeout=15)
    return smt.count(b"(check-sat)"), image.read_bytes()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous", type=Path)
    args = parser.parse_args()
    print("case target previous_queries current_queries bytes sha256")
    with tempfile.TemporaryDirectory(dir="build") as tmp:
        source = Path(tmp)/"case.kn"
        for name, (condition, expr) in CASES.items():
            source.write_text(PREFIX + f"if {condition} {{{expr}}} else {{0}}}}\n")
            for target in ("x86_64", "aarch64", "wasm32"):
                before, old = build(args.previous.resolve(), source, target, True)
                after, new = build("./kern-cross", source, target, False)
                if old != new or after:
                    raise ValueError((name, target, old == new, before, after))
                print(name, target, before, after, len(new), sha256(new).hexdigest())


if __name__ == "__main__":
    main()
