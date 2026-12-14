"""Prepare Lights for macOS or cross-link an AppKit bundle with a local SDK."""
import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from native.desktop.build import CPUS, ROOT, module_object
from rune.hello.build import SPEC, compose

from .link import link

HERE = Path(__file__).resolve().parent


def prepare(work, cpu):
    (work / "macos").mkdir(parents=True, exist_ok=True)
    _, arity = module_object(work, compose(work), SPEC, cpu, "macos", fast_crc=True)
    if arity != 7:
        raise ValueError("expected seven arguments to the scene")
    shutil.copyfile(HERE / "host.m", work / "macos/host.m")
    shutil.copyfile(HERE / "link.py", work / "link.py")
    for name in ("scene.h", "selftest.h"):
        shutil.copyfile(HERE.parent / name, work / name)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--prepare", action="store_true", help="stage both Mac targets for native linking")
    cli.add_argument("--target", choices=sorted(CPUS))
    cli.add_argument("-o", type=Path, dest="output")
    args = cli.parse_args()
    if args.prepare:
        if args.target or args.output:
            cli.error("--prepare stages both targets in build/rune-hello-macos")
        for cpu in CPUS:
            work = ROOT / "build/rune-hello-macos" / cpu
            prepare(work, cpu)
            print(work)
        return
    if not (args.target and args.output):
        cli.error("specify --target and -o, or use --prepare")
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        prepare(work, args.target)
        link(work, args.output)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
