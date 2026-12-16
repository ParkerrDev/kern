"""Count direct product obligations using the finite compiler test oracle."""
import argparse
from pathlib import Path
import subprocess
import tempfile

from tests.compiler import product_cases


def count(compiler, source):
    proved = deferred = traps = 0
    for text, sign, unsafe in product_cases():
        if sign != 1:
            continue
        source.write_text(text)
        result = subprocess.run([compiler, "check", source, "--no-solver"],
                                capture_output=True, timeout=10)
        if result.returncode == 0:
            if unsafe:
                raise ValueError(f"unchecked trap in {text}")
            proved += 1
        elif result.returncode == 1 and b"E47" in result.stderr:
            if unsafe:
                traps += 1
            else:
                deferred += 1
        else:
            raise ValueError((text, result.returncode, result.stderr))
    return proved, deferred, traps


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("compiler", nargs="+")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(dir="build") as folder:
        for compiler in args.compiler:
            proved, deferred, traps = count(compiler, Path(folder) / "product.kn")
            print(f"{compiler} proved={proved} deferred={deferred} traps_deferred={traps}")
