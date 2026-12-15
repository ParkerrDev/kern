"""Keep the 128 to 255 byte range out of the lane accumulation loop."""
import argparse
import os

from build import OUT, SRC, run
import field_runs
import short_counts as probes
import short_tail
from counter_memory import identity
from records import body

HERE = OUT / "short-groups"
NAMES = ("Prior", "Quick", "Peel", "Split", "Repeat", "Copy")


def sources():
    return {**short_tail.sources(), "short_groups.py": identity((SRC / "short_groups.py").read_bytes())}


def modules():
    short_tail.modules()
    HERE.mkdir(parents=True, exist_ok=True)
    leaf, quick = [body(run("wasm2wat", short_tail.HERE / (n+".driver.wasm")), 0)
                   for n in ("Prior", "Quick")]
    start = leaf.index("local.get 6\n    i32.const 256\n    i32.ge_u")
    end = leaf.index("local.get 6\n    i32.const 64\n    i32.ge_u")
    tail = quick[quick.index("local.get 6\n    i32.const 64\n    i32.ge_u"):]
    wide = probes.single(leaf, "Wide")
    part = wide[wide.index("local.get 8 local.get 5 v128.load offset=0"):wide.index(
        "end local.get 6 i32.const 64")]
    part += "local.get 6 i32.const 128 i32.sub local.set 6 "
    # Peel tests 128 after the bulk loop. Split skips both on short
    # slices and lowers the re-entry threshold only after a bulk chunk.
    test = "local.get 6 i32.const 128 i32.ge_u "
    peel = leaf[:end] + test + "if " + part + "end " + tail
    prefix, _, rest = leaf[start:end].rpartition("i32.const 256")
    bulk = prefix + "i32.const 128" + rest
    split = leaf[:start] + test + "if " + bulk.rstrip().removesuffix("end") + "else " + part + "end end " + tail
    four = part[:part.index("local.get 5 v128.load offset=64")]
    repeat = leaf[:end] + test + "if loop " + four + """
        i32.add local.set 8 local.get 5 i32.const 64 i32.add local.set 5
        local.get 6 i32.const 64 i32.sub local.tee 6 i32.const 128 i32.ge_u br_if 0 end end """ + tail
    files, specs = {}, {}
    for name, code in zip(NAMES, (leaf, quick, peel, split, repeat, leaf), strict=True):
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
        for mode in short_tail.MODES:
            field_runs.study(args.cpu, HERE, mode, files, specs, fingerprints=sources)
