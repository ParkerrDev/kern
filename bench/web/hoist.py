"""Move the Q15 multiplier and the matched peer's other constants out of the frame loop."""
import argparse
import base64
from hashlib import sha256
import json
import os
from pathlib import Path
import re

from build import OUT, SRC, run
import q15_probe as q15

HERE = OUT / "hoist"
BASE = SRC / "history/q15/scene.json"
NAMES = ("Local", "AS local", "AS all", "AS shift", "Q15", "AS q15", "Relaxed",
         "AS relaxed", "Halfwords", "AS halfwords", "AS copy", "Copy")
PEERS = [n for n in NAMES if n.startswith("AS ")]
COPIES = {"Copy":"Local", "AS copy":"AS all"}
FACTOR = "i32.const 16 i16x8.splat"


def sources():
    return {**q15.sources(), str(SRC/"hoist.py"):sha256(Path(__file__).read_bytes()).hexdigest()}


def move(text, peer, all_constants, multiply):
    # Append locals to keep existing argument, temporary and branch indices.
    header = "  (func (;0;)" if peer else "  (func (;2;)"
    start = text.index(header)
    pos = text.index("    (local ", start)
    end = text.index(")", pos)
    first = len(text[pos:end].split()) - 1 + (6 if peer else 5)
    anchor = "      local.set 12\n      v128.const" if peer else "      local.set 85\n      v128.const"
    init = text.index("\n", text.index(anchor))
    # Limit substitutions to the row loops behind the cache guard.
    begin = text.index("          loop  ;; label = @4", init)
    stop = text.index("v128.store", text.rindex("i8x16.relaxed_swizzle")) + len("v128.store")
    loop = text[begin:stop]
    expressions = [FACTOR] if multiply else []
    if all_constants:
        constants = list(dict.fromkeys(re.findall(r"v128\.const i32x4 [^\n]+", loop)))
        if len(constants) != 5:
            raise ValueError("Expected five invariant vector constants")
        expressions.extend(constants)
    setup = ""
    for index, expr in enumerate(expressions, first):
        if loop.count(expr) != 5:
            raise ValueError(f"Review the five sites for {expr}")
        loop = loop.replace(expr, f"local.get {index}")
        setup += f"\n      {expr} local.set {index}"
    return text[:end] + " v128"*len(expressions) + text[end:init] + setup + text[init:begin] + loop + text[stop:]


def modules():
    HERE.mkdir(parents=True, exist_ok=True)
    files, hashes = q15.modules()
    if hashes != json.loads(BASE.read_text())["sha256"]:
        raise ValueError("Rebuild the Q15 study at a02cebe")
    for name in NAMES[:-2]:
        path = HERE / (name+".wasm")
        if name in NAMES[:4]:
            base = {"Local":"Q15", "AS shift":"AS relaxed"}.get(name, "AS q15")
            text = (q15.HERE / (base+".wat")).read_text()
            text = move(text, name in PEERS, name in ("AS all", "AS shift"), name != "AS shift")
            wat = path.with_suffix(".wat")
            wat.write_text(text)
            run("wat2wasm", wat, "-o", path)
            raw = path.read_bytes()
            hashes[name] = sha256(raw).hexdigest()
            files[name] = base64.b64encode(raw).decode()
        else:
            path.write_bytes(base64.b64decode(files[name]))
        run("wasm-validate", path)
        path.with_suffix(".dis").write_text(run("wasm-objdump", "-d", path)+"\n")
    for copy, source in COPIES.items():
        files[copy], hashes[copy] = files[source], hashes[source]
    return ({name:files[name] for name in NAMES}, {name:hashes[name] for name in NAMES})


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu", type=int)
    cli.add_argument("--output", type=Path, default=HERE)
    args = cli.parse_args()
    files, hashes = modules()
    print(hashes, flush=True)
    if args.cpu is not None:
        if args.cpu not in os.sched_getaffinity(0):
            cli.error("Supply an available CPU")
        args.output.mkdir(exist_ok=True, parents=True)
        for shape in q15.SHAPES:
            q15.study(args.cpu, args.output, shape, files, hashes,
                      names=NAMES, peers=PEERS, fingerprints=sources)
