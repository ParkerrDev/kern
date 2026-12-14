"""Capture optimized code separately from the paired measurements."""
import argparse
import json
import os
import subprocess
import sys

from footprint import instructions

if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    group = cli.add_mutually_exclusive_group()
    group.add_argument("--swizzle", action="store_true", help="compare portable and relaxed loops")
    group.add_argument("--q15", action="store_true", help="compare multiply and shift loops")
    group.add_argument("--hoist", action="store_true", help="inspect invariant vector operands")
    args = cli.parse_args()
    if args.hoist:
        from hoist import HERE, NAMES, PEERS, SRC, modules
    elif args.q15:
        from q15_probe import HERE, NAMES, PEERS, SRC, modules
    elif args.swizzle:
        from swizzle import HERE, NAMES, PEERS, SRC, modules
    else:
        from halfwords import HERE, NAMES, PEERS, SRC, modules
    files, hashes = modules()
    env = dict(os.environ, DEBUG="pw:browser", JSC_dumpOMGDisassembly="true", JSC_useConcurrentJIT="false")
    for name in NAMES[:4]:
        path = HERE / (name + ".wasm")
        size = instructions(path, 1 if name in PEERS else 3, True)
        inputs = dict(files={name: files[name]}, labels=[name], peers=PEERS, rust="",
                      width=2400, height=160, passes=24, rounds=1, reverse=False)
        target = path.with_suffix(".webkit.asm")
        with target.open("w") as output:
            subprocess.run([sys.executable, SRC / "columns_webkit.py", "--single"], input=json.dumps(inputs),
                           text=True, check=True, env=env, stdout=output, stderr=output, timeout=90)
        if "Generated OMG " not in target.read_text():
            raise ValueError(f"Missing WebKit disassembly for {name}")
        print(name, path.stat().st_size, size, hashes[name])
