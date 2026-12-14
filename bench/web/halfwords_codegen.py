"""Capture optimized code separately from the paired measurements."""
import argparse
import json
import os
import platform
import re
import subprocess
import sys

from build import run
from footprint import instructions
from rows import bodies


def baseline(binary, count):
    script = 'new WebAssembly.Module(require("node:fs").readFileSync(process.argv[1]))'
    text = run("node", "--liftoff-only", "--no-wasm-lazy-compilation",
               "--wasm-num-compilation-tasks=1", "--print-wasm-code", "-e", script, binary)
    binary.with_suffix(".liftoff.asm").write_text(text+"\n")
    entries = re.findall(r"index: (\d+)\nkind: wasm function\ncompiler: Liftoff\n"
                         r"[^\n]*\nInstructions \(size = (\d+)\)", text)
    if sorted(int(idx) for idx, _ in entries) != list(range(count)):
        raise ValueError(f"Unexpected baseline functions in {binary}")
    return sum(int(size) for _,size in entries)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    group = cli.add_mutually_exclusive_group()
    group.add_argument("--swizzle", action="store_true", help="compare portable and relaxed loops")
    group.add_argument("--q15", action="store_true", help="compare multiply and shift loops")
    group.add_argument("--hoist", action="store_true", help="inspect invariant vector operands")
    group.add_argument("--stack", action="store_true", help="compare local and stack renderers at both V8 tiers")
    group.add_argument("--palette", action="store_true", help="inspect the two-dot renderer and its controls")
    group.add_argument("--six", action="store_true", help="inspect matched SIMD loops from six languages")
    group.add_argument("--suffix", action="store_true", help="inspect the compiled suffix loop and controls")
    group.add_argument("--radii", action="store_true", help="compare signed distances with table lookups")
    group.add_argument("--groups", action="store_true", help="inspect partial and full groups of cached columns")
    group.add_argument("--repeated", action="store_true", help="inspect matched row reuse across six compilers")
    group.add_argument("--tiles", action="store_true", help="inspect row expressions and copy limits")
    group.add_argument("--broadcast", action="store_true", help="compare scalar and vector row calculations")
    args = cli.parse_args()
    both_tiers = args.stack or args.palette or args.six or args.suffix or args.radii or args.groups or args.repeated or args.tiles or args.broadcast
    if args.broadcast:
        from broadcast import HERE, NAMES, PEERS, SRC, modules
    elif args.tiles:
        from tiles import HERE, NAMES, PEERS, SRC, modules
    elif args.repeated:
        from repeated import HERE, NAMES, PEERS, SRC, modules
    elif args.groups:
        from groups import HERE, NAMES, PEERS, SRC, modules
    elif args.radii:
        from radii import HERE, NAMES, PEERS, SRC, modules
    elif args.suffix:
        from six import HOSTED as PEERS
        from suffix import HERE, NAMES, SRC, modules
    elif args.six:
        from six import HERE, NAMES, HOSTED as PEERS, SRC, modules
    elif args.palette:
        from palette import HERE, NAMES, PEERS, SRC, modules
    elif args.stack:
        from stack_frames import HERE, NAMES, PEERS, SRC, modules
    elif args.hoist:
        from hoist import HERE, NAMES, PEERS, SRC, modules
    elif args.q15:
        from q15_probe import HERE, NAMES, PEERS, SRC, modules
    elif args.swizzle:
        from swizzle import HERE, NAMES, PEERS, SRC, modules
    else:
        from halfwords import HERE, NAMES, PEERS, SRC, modules
    if args.six or args.suffix or args.radii or args.repeated or args.broadcast:
        files, hashes, entries = modules()
    else:
        files, hashes = modules()
        entries = {}
    captures = {}
    env = dict(os.environ, DEBUG="pw:browser", JSC_dumpOMGDisassembly="true", JSC_useConcurrentJIT="false")
    for name in (NAMES[:-2] if both_tiers else NAMES[:4]):
        path = HERE / (name + ".wasm")
        count = len(bodies(path.with_suffix(".wat").read_text()))
        size = instructions(path, count, True)
        inputs = dict(files={name: files[name]}, labels=[name], peers=PEERS, rust=entries,
                      width=2400, height=160, passes=24, rounds=1, reverse=False)
        target = path.with_suffix(".webkit.asm")
        with target.open("w") as output:
            subprocess.run([sys.executable, SRC / "columns_webkit.py", "--single"], input=json.dumps(inputs),
                           text=True, check=True, env=env, stdout=output, stderr=output, timeout=90)
        if "Generated OMG " not in target.read_text():
            raise ValueError(f"Missing WebKit disassembly for {name}")
        length = path.stat().st_size
        if both_tiers:
            first = baseline(path, count)
            captures[name] = dict(sha256=hashes[name], bytes=length, liftoff=first, turbofan=size)
            print(name, length, first, size, hashes[name], flush=True)
        else:
            print(name, length, size, hashes[name], flush=True)
    if both_tiers:
        record = dict(machine=platform.machine(), node=run("node", "--version"),
                      v8=run("node", "-p", "process.versions.v8"), modules=captures)
        (HERE / "tiers.json").write_text(json.dumps(record, indent=2)+"\n")
