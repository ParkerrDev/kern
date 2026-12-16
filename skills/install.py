"""Install a Metal Lang skill together with the upstream improvement workflow."""
import argparse
import os
from pathlib import Path
from shutil import copytree, ignore_patterns

SOURCE = Path(__file__).resolve().parent
SKILLS = ("metal-lang-write", "metal-lang-synthesize", "metal-lang-port", "metal-lang-support-my-hardware", "metal-lang-improve")


def main():
    default = Path(os.environ.get("CODEX_HOME", Path.home()/".codex"))/"skills"
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("skills", nargs="*", help="skill names (default: all)")
    parser.add_argument("--dest", type=Path, default=default)
    args = parser.parse_args()
    # Accept the old selectors when upgrading an existing checkout.
    selected = {"metal-lang-" + name.split("-", 1)[1] if name.startswith(("kern-", "slop-")) else name
                for name in args.skills or SKILLS}
    if not selected.issubset(SKILLS):
        parser.error("choose from " + ", ".join(SKILLS))
    selected.add("metal-lang-improve")
    for name in SKILLS:
        if name in selected:
            target = args.dest/name
            if (SOURCE/name).resolve() != target.resolve():
                copytree(SOURCE/name, target, dirs_exist_ok=True, ignore=ignore_patterns("__pycache__"))
            print(target)


if __name__ == "__main__":
    main()
