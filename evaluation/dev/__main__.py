"""Inspect or replay the proposed BS-TOOL development inventory. Never fetch dependencies."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

from . import HERE, ROOT, checked, inventory, require, select_source
from .verify import verify
from .workflows import run_all


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--inventory", action="store_true", help="show candidate fixture digests from the source tree")
    action.add_argument("--run", action="store_true", help="use three isolated offline build trees")
    action.add_argument("--verify", type=Path, help="check the consistency of a public report")
    parser.add_argument("--source-tree", type=Path, default=ROOT)
    parser.add_argument("--cache", type=Path, default=ROOT / "build/package-cache")
    parser.add_argument("--arm-sysroot", type=Path)
    parser.add_argument("--worker", type=int, help=argparse.SUPPRESS)
    args = parser.parse_args()
    try:
        select_source(args.source_tree)
        if args.inventory:
            print(json.dumps(inventory(), sort_keys=True, indent=2))
            return 0
        data = checked(live=args.run)
        if args.verify:
            print(json.dumps(verify(args.verify.read_bytes(), data), sort_keys=True))
        elif args.run:
            if not args.arm_sysroot:
                parser.error("--run requires a local --arm-sysroot")
            if args.worker is None:
                command = ["unshare", "--user", "--map-current-user", "--net", "--",
                           sys.executable, "-B", "-E", "-s", "-m", "evaluation.dev", "--run",
                           "--source-tree", args.source_tree.resolve(), "--arm-sysroot", args.arm_sysroot.resolve(),
                           "--cache", args.cache.resolve()]
                with open("/proc/self/ns/net", "rb") as original:
                    fd = original.fileno()
                    return subprocess.run([*command, "--worker", str(fd)], cwd=HERE.parents[1],
                                          env={"PATH": os.defpath, "LC_ALL": "C"}, pass_fds=(fd,),
                                          stdin=subprocess.DEVNULL, timeout=900).returncode
            # An open descriptor permits a direct namespace identity comparison
            # even when the child cannot read the parent's /proc namespace.
            parent = os.readlink(f"/proc/self/fd/{args.worker}")
            require(parent.startswith("net:["), "invalid parent namespace")
            os.close(args.worker)
            output = run_all(data, args.cache, args.arm_sysroot.resolve(strict=True), parent)
            raw = json.dumps(output, sort_keys=True, indent=2)
            print(raw)
            verify(raw, data)
        else:
            print(json.dumps([dict(id=c["catalog"]["id"], name=c["catalog"]["name"], gap=c["gap"],
                                   development=c["development"], acceptance=c["acceptance"])
                              for c in data["cells"]], sort_keys=True, indent=2))
        return 0
    except (ValueError, TypeError, KeyError, OSError, subprocess.SubprocessError) as exc:
        print(f"tooling controls: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
