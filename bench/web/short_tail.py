"""Separate the last short loop from the bulk threshold and early exits."""
import argparse
import os

from build import OUT, SRC, run
import field_runs
import short_counts as probes
from counter_memory import identity
from records import body

HERE = OUT / "short-tail"
NAMES = ("Prior", "Remain", "Quick", "Tree", "Exit", "Copy")
MODES = (*field_runs.PROBES, "middle")


def sources():
    return {**field_runs.sources(), "short_tail.py": identity((SRC / "short_tail.py").read_bytes())}


def modules():
    HERE.mkdir(parents=True, exist_ok=True)
    original = HERE / "Prior.wasm"
    original.write_bytes(probes.prior())
    text = run("wasm2wat", original)
    leaf = body(text, text.count("\n  (func (;")-1)
    tree = probes.single(leaf, "Tree")
    quick = probes.single(leaf, "Exit")
    two = "local.get 6 i32.const 32"
    tail = tree[tree.index(two):]
    remain = leaf[:leaf.index("local.get 6\n    i32.const 16\n    i32.ge_u")] + tail
    quick = quick[:quick.index(two)] + tail
    leaves = (leaf, remain, quick, tree, probes.single(leaf, "Exit"), leaf)
    files, specs = {}, {}
    for name, code in zip(NAMES, leaves, strict=True):
        files[name], specs[name] = probes.driver(HERE, name, [code])
    return files, specs


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu", type=int)
    args = cli.parse_args()
    files, specs = modules()
    print(run("node", SRC / "test_short_counts.mjs", HERE, *files), flush=True)
    if args.cpu is not None:
        if args.cpu not in os.sched_getaffinity(0):
            cli.error("Supply an available CPU")
        print(*files, flush=True)
        for mode in MODES:
            field_runs.study(args.cpu, HERE, mode, files, specs, fingerprints=sources)
