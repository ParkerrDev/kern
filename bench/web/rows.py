"""Compare checked in-place batches with the same SDK and input in every case."""
import argparse
import base64
import json
import os
from pathlib import Path
import re
from statistics import median
import sys

from bench import measure
from build import OUT, SRC, run
from counter_memory import identity
from events import COUNT as EVENT_COUNT, ENGINES, KERN, METHODS, ROUNDS, SDK, build as event_build, sdk_url, sources
from footprint import instructions
from signs import PEERS, WIDTHS

HERE = OUT / "rows"
COUNT = 4 * EVENT_COUNT  # Keep short prepared calls above coarse browser clock ticks.
NAMES = ("Kern", *PEERS)
COPIES = (*NAMES, "Kern B")
MODES = ("prepared", "copy")
LABELS = [f"{w} {m} {k}" for w in WIDTHS for m in MODES for k in COPIES] + [w + " scalar" for w in WIDTHS]


def fingerprints():
    inputs = [SRC / f"rows.{ext}" for ext in ("py", "js", "wat.in")]
    inputs += [SRC / name for name in ("footprint.py", "signs.py")]
    return {**sources(True), **{str(p): identity(p.read_bytes())["sha256"] for p in inputs}}


def bodies(text):
    # Compare decoded instructions, since WABT shortens padded linker relocations.
    return [f.rstrip() for f in re.split(r"(?=^  \()", text, flags=re.M) if f.startswith("  (func ")]


def attach(path, text, width, symbols):
    if text.count('(export "memory" (memory 0))') != 1 or not text.endswith(")"):
        raise ValueError("Expected one exported peer memory")
    source = text[:-1].replace('(export "memory" (memory 0))', "")
    for name, symbol in symbols.items():
        source = source.replace(f'(export "{symbol}"', f'(export "{name}"')
    push, = re.findall(r'\(export "push" \(func (\d+)\)\)', source)
    shift = 2 if width == "i32" else 3
    loop = (SRC / "rows.wat.in").read_text().replace("PAGE_SHIFT", str(16 - shift))
    loop = loop.replace("WORD_SHIFT", str(shift)).replace("WORD", width)
    loop = loop.replace("STRIDE", str(1 << shift)).replace("PUSH", push)
    wat = path.with_suffix(".input.wat")
    wat.write_text(source + "\n" + loop + ")\n")
    run("wat2wasm", wat, "-o", path)
    if width == "i32":
        # Mark the three signed Number exports for the common JS binding.
        data = b"\x08kern.i32push\0recent\0reset\0"
        with path.open("ab") as out:
            out.write(bytes([0, len(data)]) + data)
    original, upgraded = bodies(text), bodies(run("wasm2wat", path))
    if len(original) != 3 or upgraded[:-1] != original:
        raise ValueError(f"Changed scalar body in {path}")


def build():
    files, modules, versions = {}, {}, None
    for width, (base, _) in WIDTHS.items():
        directory = HERE / width
        directory.mkdir(exist_ok=True, parents=True)
        scalar, tools, rust = event_build(numbers=width == "i32")
        if versions is not None and versions != tools:
            raise ValueError("Toolchain changed during build")
        versions = tools
        files[width], modules[width] = {}, {}
        for name in NAMES:
            path = directory / (name + ".wasm")
            if name == "Kern":
                suffix = ":i32" if width == "i32" else ""
                flags = [arg for method in METHODS for arg in ("--export", method + suffix)]
                run("./kern", "build", KERN, "--target", "wasm32", "--io", "--batch", *flags, "-o", path)
            else:
                wat = (base / (name + ".wat")).read_text().strip()
                attach(path, wat, width, rust if name == "Rust" else {})
            run("wasm-validate", path)
            wat = run("wasm2wat", path)
            path.with_suffix(".wat").write_text(wat + "\n")
            path.with_suffix(".dis").write_text(run("wasm-objdump", "-d", path) + "\n")
            count = len(bodies(wat))
            data = path.read_bytes()
            modules[width][name] = dict(**identity(data), scalar=scalar[name], functions=count,
                                        optimized=instructions(path, count, True),
                                        no_inlining=instructions(path, count, False))
            files[width][name] = base64.b64encode(data).decode()
    return modules, versions, dict(files=files, library=sdk_url(SDK / "library.mjs"), labels=LABELS,
                                   count=COUNT, rounds=ROUNDS)


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--cpu", type=int)
    cli.add_argument("--reverse", action="store_true")
    cli.add_argument("--build", action="store_true")
    args = cli.parse_args()
    modules, versions, inputs = build()
    if args.build:
        return
    if args.cpu not in os.sched_getaffinity(0):
        cli.error("Supply an available --cpu")
    sys.path.insert(0, str(Path.cwd()))
    from evaluation.observe import Capture
    from evaluation.observe.report import audit
    path = HERE / ("reverse.json" if args.reverse else "forward.json")
    inputs["reverse"] = args.reverse
    log = path.with_suffix(".host.json")
    results = {}
    with Capture(log, exclude=[args.cpu]) as session:
        os.sched_setaffinity(0, [args.cpu])
        with session.trial("web", "rows", int(args.reverse)):
            for name in (ENGINES[::-1] if args.reverse else ENGINES):
                results[name] = measure(name, inputs, "rows.js")
                samples = results[name]["samples"]
                print(name, {k: round(median(v), 3) for k, v in samples.items() if "prepared" in k}, flush=True)
    host = audit(log)
    conditions = {k: host[k] for k in ("samples", "risks", "gaps", "review", "acceptance")}
    conditions.update(observer=host["observer"]["affinity"], profile=host["initial"]["profile"],
                      ac=host["initial"]["ac"])
    data = dict(modules=modules, versions=versions, reverse=args.reverse, affinity=[args.cpu],
                conditions=conditions, sources=fingerprints(), engines=results)
    path.write_text(json.dumps(data, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
