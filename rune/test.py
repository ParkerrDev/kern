"""Run the checked libraries one at a time, including the integrated scene."""
from pathlib import Path
import os
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    for file in sorted((ROOT / "rune").glob("*/test_*.py")):
        print(file.relative_to(ROOT), flush=True)
        subprocess.run([sys.executable, "-B", file], cwd=ROOT, check=True,
                       env=dict(os.environ, PYTHONPATH=str(ROOT)))
    subprocess.run([sys.executable, "-B", "rune/inventory.py", "--check"], cwd=ROOT, check=True)


if __name__ == "__main__":
    main()
